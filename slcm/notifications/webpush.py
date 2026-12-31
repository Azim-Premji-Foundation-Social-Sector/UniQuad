"""Web Push (RFC 8030/8291) with VAPID (RFC 8292), through pywebpush.

The payload is encrypted for the browser, so push services (Google, Mozilla, Microsoft, Apple)
only see ciphertext. Sends run in a few threads; every database write stays on the job's own
thread (a Frappe connection isn't thread-safe).

Outcomes:
	201/202          Sent
	404/410          Expired: the subscription is gone; it is marked Expired and never used again
	429, 5xx, errors Retry, up to MAX_ATTEMPTS with backoff (tasks.retry_push_deliveries)
	other 4xx        Failed (a bad payload or VAPID key won't fix itself)
"""

import base64
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, now_datetime

from slcm.notifications.constants import MAX_ATTEMPTS, PORTAL_LABELS, PUSH_HOST_SUFFIXES

SEND_TIMEOUT = 10
THREADS = 8


# ── Keys ────────────────────────────────────────────────────────────────────


def _b64url(raw: bytes) -> str:
	return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def generate_vapid_keys() -> tuple[str, str]:
	"""(public key for the browser, raw private key), both base64url."""
	from cryptography.hazmat.primitives import serialization
	from cryptography.hazmat.primitives.asymmetric import ec

	key = ec.generate_private_key(ec.SECP256R1())
	private = key.private_numbers().private_value.to_bytes(32, "big")
	public = key.public_key().public_bytes(
		serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
	)
	return _b64url(public), _b64url(private)


def get_vapid() -> dict | None:
	"""{public, private, subject} from site config (slcm_vapid_*) or Portal Notification Settings."""
	conf = frappe.conf
	if conf.get("slcm_vapid_public_key") and conf.get("slcm_vapid_private_key"):
		return {
			"public": conf.get("slcm_vapid_public_key"),
			"private": conf.get("slcm_vapid_private_key"),
			"subject": conf.get("slcm_vapid_subject") or _default_subject(),
		}
	settings = frappe.get_cached_doc("Portal Notification Settings")
	if not settings.vapid_public_key:
		return None
	private = settings.get_password("vapid_private_key", raise_exception=False)
	if not private:
		return None
	return {
		"public": settings.vapid_public_key,
		"private": private,
		"subject": settings.vapid_subject or _default_subject(),
	}


def _default_subject() -> str:
	return "mailto:" + (
		frappe.db.get_single_value("System Settings", "email_footer_address") or "admin@localhost"
	)


def push_enabled() -> bool:
	try:
		return bool(frappe.db.get_single_value("Portal Notification Settings", "enabled")) and bool(
			get_vapid()
		)
	except Exception:
		return False


# ── Subscriptions ───────────────────────────────────────────────────────────


def endpoint_hash(endpoint: str) -> str:
	return hashlib.sha256(endpoint.encode()).hexdigest()


def allowed_push_hosts() -> tuple[str, ...]:
	# Tests and on-prem relays can add hosts in site config (slcm_push_extra_hosts).
	extra = tuple(frappe.conf.get("slcm_push_extra_hosts") or ())
	return PUSH_HOST_SUFFIXES + extra


def validate_endpoint(endpoint: str) -> str:
	endpoint = (endpoint or "").strip()
	try:
		parts = urlsplit(endpoint)
	except ValueError:
		parts = None
	host = (parts.hostname or "").lower() if parts else ""
	extra = tuple(frappe.conf.get("slcm_push_extra_hosts") or ())
	scheme_ok = parts and (parts.scheme == "https" or (parts.scheme == "http" and host in extra))
	host_ok = host and any(host == h or host.endswith("." + h) for h in allowed_push_hosts())
	if not (scheme_ok and host_ok) or len(endpoint) > 1000 or parts.username or parts.password:
		frappe.throw(_("This browser's push service isn't supported."), frappe.ValidationError)
	return endpoint


def _valid_b64url(value: str, min_len: int, max_len: int) -> bool:
	if not isinstance(value, str) or not (min_len <= len(value) <= max_len):
		return False
	try:
		base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
	except (ValueError, TypeError):
		return False
	return all(c.isalnum() or c in "-_=" for c in value)


def validate_keys(p256dh: str, auth: str):
	if not (_valid_b64url(p256dh, 80, 100) and _valid_b64url(auth, 16, 30)):
		frappe.throw(_("The browser sent an invalid push subscription."), frappe.ValidationError)


# ── Sending ─────────────────────────────────────────────────────────────────


def build_payload(log, category: dict | None) -> str:
	"""JSON the service worker shows. `log` needs name, title, description, link, slcm_portal,
	slcm_priority, type, document_name."""
	from slcm.notifications.routes import safe_link, with_notification_id

	portal = next((k for k, v in PORTAL_LABELS.items() if v == log.slcm_portal), "student")
	generic = category and cint(category.get("generic_lock_screen"))
	title = log.title or ""
	body = frappe.utils.strip_html(log.description or "")
	if generic:
		title = _("New {0}").format((log.type or _("notification")).lower())
		body = _("Open the app to see the details.")
	# Same reference + category replaces the older notification instead of stacking
	tag = f"{log.type}:{log.document_name}" if log.document_name else log.name
	icon = f"/assets/slcm/pwa/{portal}/icon-192.png"
	return json.dumps(
		{
			"id": log.name,
			"title": title[:140],
			"body": body[:300],
			"url": with_notification_id(safe_link(portal, log.link), log.name),
			"tag": tag[:120],
			"priority": log.slcm_priority or "Normal",
			"icon": icon,
			"badge": icon,
			"ts": int(frappe.utils.get_datetime(log.creation).timestamp() * 1000)
			if log.get("creation")
			else None,
		},
		separators=(",", ":"),
	)


def _send_one(sub: dict, payload: str, vapid: dict, priority: str) -> tuple[int, str]:
	"""(HTTP status or 0 for a network error, error text). Runs in a worker thread: no frappe.db."""
	from pywebpush import WebPushException, webpush

	ttl = 4 * 3600 if priority == "Normal" else 24 * 3600
	try:
		res = webpush(
			subscription_info={
				"endpoint": sub["endpoint"],
				"keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]},
			},
			data=payload,
			vapid_private_key=vapid["private"],
			vapid_claims={"sub": vapid["subject"]},
			ttl=ttl,
			timeout=SEND_TIMEOUT,
			headers={"Urgency": "high" if priority in ("Important", "Urgent") else "normal"},
		)
		return getattr(res, "status_code", 201), ""
	except WebPushException as e:
		status = getattr(getattr(e, "response", None), "status_code", 0) or 0
		text = ""
		try:
			text = (e.response.text or "")[:300] if e.response is not None else ""
		except Exception:
			pass
		return status, (str(e) + (" " + text if text else ""))[:500]
	except Exception as e:  # timeouts, DNS, TLS
		return 0, f"{type(e).__name__}: {e}"[:500]


def classify(status: int, attempts: int) -> str:
	if 200 <= status < 300:
		return "Sent"
	if status in (404, 410):
		return "Expired"
	if status == 0 or status == 429 or status >= 500:
		return "Retry" if attempts < MAX_ATTEMPTS else "Failed"
	return "Failed"


def send_batch(jobs: list[dict]) -> list[dict]:
	"""jobs: [{sub, payload, priority, attempts, delivery?}] -> the same dicts with status/http/error.
	Records the outcome (Portal Push Delivery Log, subscription health) and returns it."""
	vapid = get_vapid()
	if not vapid or not jobs:
		return []
	with ThreadPoolExecutor(max_workers=min(THREADS, len(jobs))) as pool:
		results = list(pool.map(lambda j: _send_one(j["sub"], j["payload"], vapid, j["priority"]), jobs))
	for job, (status, error) in zip(jobs, results, strict=True):
		job["attempts"] = cint(job.get("attempts")) + 1
		job["http_status"] = status
		job["error"] = error
		job["status"] = classify(status, job["attempts"])
	_record(jobs)
	return jobs


def _record(jobs: list[dict]):
	now = now_datetime()
	new_rows = []
	for j in jobs:
		sub = j["sub"]
		next_retry = (
			add_to_date(now, minutes=5 * (2 ** (j["attempts"] - 1))) if j["status"] == "Retry" else None
		)
		values = {
			"status": j["status"],
			"http_status": j["http_status"],
			"attempts": j["attempts"],
			"next_retry_at": next_retry,
			"error": j["error"] or None,
		}
		if j.get("delivery"):
			frappe.db.set_value("Portal Push Delivery Log", j["delivery"], values, update_modified=True)
		else:
			new_rows.append(
				(
					frappe.generate_hash(length=12),
					now,
					now,
					"Administrator",
					"Administrator",
					j["log"],
					j.get("push_message"),
					sub["name"],
					sub["user"],
					sub["portal"],
					sub.get("device") or "",
					values["status"],
					values["http_status"],
					values["attempts"],
					values["next_retry_at"],
					values["error"],
				)
			)
		# Subscription health
		if j["status"] == "Sent":
			frappe.db.set_value(
				"Portal Push Subscription",
				sub["name"],
				{"last_success_on": now, "failure_count": 0, "last_error": None},
				update_modified=False,
			)
		elif j["status"] == "Expired":
			frappe.db.set_value(
				"Portal Push Subscription",
				sub["name"],
				{"status": "Expired", "last_error": (j["error"] or "")[:140]},
				update_modified=False,
			)
		else:
			frappe.db.set_value(
				"Portal Push Subscription",
				sub["name"],
				{"failure_count": cint(sub.get("failure_count")) + 1, "last_error": (j["error"] or "")[:140]},
				update_modified=False,
			)
	if new_rows:
		frappe.db.bulk_insert(
			"Portal Push Delivery Log",
			fields=[
				"name",
				"creation",
				"modified",
				"owner",
				"modified_by",
				"notification_log",
				"push_message",
				"subscription",
				"user",
				"portal",
				"device",
				"status",
				"http_status",
				"attempts",
				"next_retry_at",
				"error",
			],
			values=new_rows,
		)


def active_subscriptions(users: list[str], portal_label: str) -> dict[str, list[dict]]:
	"""{user: [subscription dicts with decrypted auth]} for the portal."""
	if not users:
		return {}
	rows = frappe.get_all(
		"Portal Push Subscription",
		filters={"user": ["in", users], "portal": portal_label, "status": "Active"},
		fields=["name", "user", "portal", "endpoint", "p256dh", "device_label", "failure_count"],
	)
	out = {}
	for r in rows:
		auth = frappe.utils.password.get_decrypted_password(
			"Portal Push Subscription", r.name, "auth_secret", raise_exception=False
		)
		if not auth:
			continue
		out.setdefault(r.user, []).append(
			{
				"name": r.name,
				"user": r.user,
				"portal": r.portal,
				"endpoint": r.endpoint,
				"p256dh": r.p256dh,
				"auth": auth,
				"device": r.device_label,
				"failure_count": r.failure_count,
			}
		)
	return out


def under_hourly_cap(user: str) -> bool:
	"""Per-user push cap (Portal Notification Settings > Max pushes per user per hour)."""
	cap = cint(frappe.db.get_single_value("Portal Notification Settings", "max_push_per_user_per_hour")) or 30
	key = f"slcm_push_count:{user}:{now_datetime().strftime('%Y%m%d%H')}"
	count = cint(frappe.cache.get_value(key)) + 1
	frappe.cache.set_value(key, count, expires_in_sec=3600)
	return count <= cap


def push_logs(logs: list, categories: dict):
	"""Push freshly created Notification Logs to their users' devices for that portal."""
	if not logs or not push_enabled():
		return
	by_portal = {}
	for log in logs:
		cat = categories.get(log.type) or {}
		if not cint(cat.get("send_push")):
			continue
		by_portal.setdefault(log.slcm_portal, []).append(log)
	jobs = []
	for portal_label, items in by_portal.items():
		subs = active_subscriptions(_users(items), portal_label)
		for log in items:
			user_subs = subs.get(log.for_user) or []
			if not user_subs or not under_hourly_cap(log.for_user):
				continue
			payload = build_payload(log, categories.get(log.type))
			for sub in user_subs:
				jobs.append(
					{
						"sub": sub,
						"payload": payload,
						"priority": log.slcm_priority or "Normal",
						"attempts": 0,
						"log": log.name,
						"push_message": log.get("slcm_push_message"),
					}
				)
	for i in range(0, len(jobs), 200):
		send_batch(jobs[i : i + 200])


def _users(items):
	return list(dict.fromkeys(i.for_user for i in items))


def send_test(sub_name: str) -> str:
	"""Send a test notification to one subscription now. Returns the outcome."""
	sub = frappe.get_doc("Portal Push Subscription", sub_name)
	portal = next((k for k, v in PORTAL_LABELS.items() if v == sub.portal), "student")
	from slcm.notifications.routes import portal_route

	payload = json.dumps(
		{
			"id": "test",
			"title": _("Test notification"),
			"body": _("Notifications are working on {0}.").format(sub.device_label or _("this device")),
			"url": portal_route(portal)
			+ ("/notifications" if portal == "student" else "/notifications/settings"),
			"tag": "slcm-test",
			"priority": "Normal",
			"icon": f"/assets/slcm/pwa/{portal}/icon-192.png",
		}
	)
	job = {
		"sub": {
			"name": sub.name,
			"user": sub.user,
			"portal": sub.portal,
			"endpoint": sub.endpoint,
			"p256dh": sub.p256dh,
			"auth": sub.get_password("auth_secret"),
			"device": sub.device_label,
			"failure_count": sub.failure_count,
		},
		"payload": payload,
		"priority": "Normal",
		"attempts": MAX_ATTEMPTS - 1,  # a test is never retried
		"log": None,
	}
	return send_batch([job])[0]["status"]
