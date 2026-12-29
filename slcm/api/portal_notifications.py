"""Portal notifications API, shared by the Parent, Faculty and Student portals.

Every method:
  1. refuses guests and checks the portal's role (Roles & Permissions > Portals),
  2. only ever reads or changes the signed-in user's own notifications and devices:
     Notification Log is filtered by for_user = session user (its own permission rule too),
     Portal Push Subscription by user = session user,
  3. validates every argument (portal key, ids, JSON, lengths).

Users don't choose categories: the institution decides what is sent (Portal Notification
Category). A user can only turn push on or off per device and remove their devices.
"""

import functools
import json
import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, nowdate, strip_html

from slcm.notifications.constants import PORTAL_KEYS, PORTAL_LABELS

PAGE_MAX = 50
FEED_FIELDS = [
	"name",
	"title",
	"description",
	"type",
	"link",
	"read",
	"creation",
	"slcm_priority",
	"document_name",
]


# ── Access ──────────────────────────────────────────────────────────────────


def _per_user_limit(limit: int, seconds: int):
	"""At most `limit` calls per signed-in user per `seconds` window, for each method.

	Not frappe.rate_limiter.rate_limit(user_based=True): that argument only exists from Frappe
	v16.61, and on older sites the decorator fails at import, which breaks every method here.
	"""

	def decorator(fn):
		counter = f"{fn.__module__}.{fn.__qualname__}"

		@functools.wraps(fn)
		def wrapper(*args, **kwargs):
			if frappe.request:
				user = frappe.session.user
				key = frappe.cache.make_key(f"slcm_rl:{counter}:{user}:{seconds}")
				count = frappe.cache.incrby(key, 1)
				if count == 1:
					frappe.cache.expire(key, seconds)
				if count > limit:
					frappe.throw(
						_("Too many requests. Please try again in a few minutes."),
						frappe.RateLimitExceededError,
					)
			return fn(*args, **kwargs)

		return wrapper

	return decorator


def _portal(portal: str) -> str:
	"""The validated portal key, after the guest and portal-role checks."""
	from slcm.utils.portal_access import require_portal_access

	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in again."), frappe.AuthenticationError)
	if portal not in PORTAL_KEYS:
		frappe.throw(_("Unknown portal."), frappe.ValidationError)
	if not _viewing(portal):
		require_portal_access(portal)
	return portal


def _viewing(portal: str) -> bool:
	"""View as Student / Parent / Faculty: a desk user is looking at someone's portal
	(slcm.student_portal.view_as, slcm.parent_portal.view_as, slcm.faculty_portal.view_as). They
	see that person's notifications but never change them (read, dismissed) or add push devices."""
	from slcm.faculty_portal.view_as import viewed_faculty
	from slcm.parent_portal.view_as import viewed_parent
	from slcm.student_portal.view_as import viewed_student

	viewed = {"student": viewed_student, "parent": viewed_parent, "faculty": viewed_faculty}.get(portal)
	return bool(viewed and viewed())


def _viewed_user(portal: str) -> str:
	"""Whose notifications a view shows ("Guest", none, when the person has no login)."""
	from slcm.faculty_portal.view_as import portal_user
	from slcm.parent_portal.view_as import viewed_parent
	from slcm.student_portal.view_as import student_user, viewed_student

	if portal == "student":
		return student_user(viewed_student()) or "Guest"
	if portal == "faculty":
		return portal_user()
	return viewed_parent()


def _require_member(portal: str):
	"""Push devices belong to real portal members, not to an administrator previewing a portal."""
	user = frappe.session.user
	if _viewing(portal):
		frappe.throw(
			_("Notifications can't be turned on in someone else's portal view."), frappe.PermissionError
		)
	if portal == "faculty":
		from slcm.faculty_portal.access import require_faculty

		require_faculty(write=True)
		return
	if portal == "parent":
		from slcm.notifications.recipients import wards_of

		if wards_of(user):
			return
	elif portal == "student":
		if frappe.db.exists("Student Master", {"user": user}):
			return
	frappe.throw(
		_("Only {0} accounts can turn on notifications here.").format(_(PORTAL_LABELS[portal]).lower()),
		frappe.PermissionError,
	)


def _own_logs(portal: str) -> dict:
	user = _viewed_user(portal) if _viewing(portal) else frappe.session.user
	return {"for_user": user, "slcm_portal": PORTAL_LABELS[portal], "slcm_dismissed": 0}


def _names(names) -> list[str]:
	if isinstance(names, str):
		try:
			names = json.loads(names) if names.strip().startswith("[") else [names]
		except ValueError:
			frappe.throw(_("Invalid notification list."), frappe.ValidationError)
	if (
		not isinstance(names, list)
		or len(names) > 100
		or not all(isinstance(n, str) and len(n) < 141 for n in names)
	):
		frappe.throw(_("Invalid notification list."), frappe.ValidationError)
	return list(dict.fromkeys(names))


# ── Feed ────────────────────────────────────────────────────────────────────


@frappe.whitelist(methods=["GET"])
def get_unread_count(portal: str) -> int:
	portal = _portal(portal)
	return frappe.db.count("Notification Log", {**_own_logs(portal), "read": 0})


@frappe.whitelist(methods=["GET"])
def get_categories(portal: str) -> list[dict]:
	"""The categories this portal can show (for the filter), with their icon."""
	from slcm.notifications.service import get_categories as all_categories

	portal = _portal(portal)
	return [
		{"name": c.name, "icon": c.icon}
		for c in all_categories().values()
		if portal in c["portals"] and cint(c.enabled)
	]


@frappe.whitelist(methods=["GET"])
def get_feed(
	portal: str,
	status: str = "all",
	category: str | None = None,
	search: str | None = None,
	since: str | None = None,
	start: int = 0,
	page_length: int = 20,
) -> dict:
	"""The user's notifications for this portal, newest first, one page at a time."""
	from slcm.notifications.constants import CATEGORY_NAMES
	from slcm.notifications.routes import safe_link, with_notification_id
	from slcm.notifications.service import get_categories as all_categories

	portal = _portal(portal)
	if status not in ("all", "unread", "read"):
		frappe.throw(_("Invalid status."), frappe.ValidationError)
	start = max(0, cint(start))
	page_length = min(max(1, cint(page_length)), PAGE_MAX)

	filters = _own_logs(portal)
	if status != "all":
		filters["read"] = 1 if status == "read" else 0
	if category:
		if category not in CATEGORY_NAMES:
			frappe.throw(_("Invalid category."), frappe.ValidationError)
		filters["type"] = category
	if since:
		if since not in ("today", "7", "30"):
			frappe.throw(_("Invalid date range."), frappe.ValidationError)
		filters["creation"] = [">=", nowdate() if since == "today" else add_days(nowdate(), -cint(since))]
	or_filters = None
	search = (search or "").strip()[:100]
	if search:
		like = "%" + re.sub(r"([%_\\])", r"\\\1", search) + "%"
		or_filters = {"title": ["like", like], "description": ["like", like]}

	# View as Student: Notification Log's own rule shows only the desk user's rows; the filters
	# above already pin the student's
	rows = (frappe.get_all if _viewing(portal) else frappe.get_list)(
		"Notification Log",
		filters=filters,
		or_filters=or_filters,
		fields=FEED_FIELDS,
		order_by="creation desc",
		limit_start=start,
		limit_page_length=page_length + 1,
	)
	cats = all_categories()
	items = [
		{
			"name": r.name,
			"title": r.title or "",
			"message": strip_html(r.description or ""),
			"category": r.type or "",
			"icon": (cats.get(r.type) or {}).get("icon") or "bell",
			"priority": r.slcm_priority or "Normal",
			"read": cint(r.read),
			"creation": str(r.creation),
			"url": with_notification_id(safe_link(portal, r.link), r.name),
		}
		for r in rows[:page_length]
	]
	return {"items": items, "has_more": len(rows) > page_length}


def _set_read(portal: str, names: list[str] | None, read: int):
	from slcm.notifications.service import publish_change

	if _viewing(portal):
		return 0
	filters = {**_own_logs(portal), "read": 1 - read}
	if names is not None:
		filters["name"] = ["in", names]
	changed = frappe.get_all("Notification Log", filters=filters, pluck="name")
	for name in changed:
		frappe.db.set_value("Notification Log", name, "read", read, update_modified=False)
	if changed:
		publish_change(frappe.session.user, portal)
	return len(changed)


@frappe.whitelist(methods=["POST"])
def mark_read(portal: str, names: str | list, read: int = 1) -> int:
	portal = _portal(portal)
	return _set_read(portal, _names(names), 1 if cint(read) else 0)


@frappe.whitelist(methods=["POST"])
def mark_all_read(portal: str) -> int:
	portal = _portal(portal)
	return _set_read(portal, None, 1)


# The Announcements menu shows how many announcement notifications are still unread; opening the
# page marks them read. Uses the same Notification Log rows as the bell.
ANNOUNCEMENT_DOCTYPES = {"student": "Student Announcement", "faculty": "Faculty Announcement"}


def _unread_announcements(portal: str) -> list[str]:
	doctype = ANNOUNCEMENT_DOCTYPES.get(portal)
	if not doctype:
		return []
	return frappe.get_all(
		"Notification Log", filters={**_own_logs(portal), "read": 0, "document_type": doctype}, pluck="name"
	)


@frappe.whitelist(methods=["GET"])
def get_unread_announcement_count(portal: str) -> int:
	portal = _portal(portal)
	return len(_unread_announcements(portal))


@frappe.whitelist(methods=["POST"])
def mark_announcements_read(portal: str) -> int:
	portal = _portal(portal)
	names = _unread_announcements(portal)
	return _set_read(portal, names, 1) if names else 0


@frappe.whitelist(methods=["POST"])
def dismiss(portal: str, name: str, undo: int = 0) -> bool:
	"""Hide a notification from the user's history (undo brings it back)."""
	from slcm.notifications.service import publish_change

	portal = _portal(portal)
	if _viewing(portal):
		return False
	name = _names([name])[0]
	owner = frappe.db.get_value("Notification Log", name, ["for_user", "slcm_portal"], as_dict=True)
	if not owner or owner.for_user != frappe.session.user or owner.slcm_portal != PORTAL_LABELS[portal]:
		frappe.throw(_("Notification not found."), frappe.DoesNotExistError)
	values = {"slcm_dismissed": 0 if cint(undo) else 1}
	if not cint(undo):
		values["read"] = 1
	frappe.db.set_value("Notification Log", name, values, update_modified=False)
	publish_change(frappe.session.user, portal)
	return True


# ── Push devices ────────────────────────────────────────────────────────────


@frappe.whitelist(methods=["GET"])
def get_push_config(portal: str) -> dict:
	"""What the page needs to subscribe and to listen for live updates."""
	from slcm.notifications.webpush import get_vapid, push_enabled

	portal = _portal(portal)
	vapid = get_vapid() if push_enabled() else None
	return {
		"enabled": bool(vapid),
		"public_key": vapid["public"] if vapid else "",
		"sitename": frappe.local.site,
		# bench serve (development) runs socket.io on its own port; production proxies /socket.io
		"socketio_port": frappe.conf.get("socketio_port") if frappe._dev_server else None,
	}


def _device_from_ua(ua: str) -> tuple[str, str]:
	ua = ua or ""
	if "Edg/" in ua:
		browser = "Edge"
	elif "SamsungBrowser" in ua:
		browser = "Samsung Internet"
	elif "Firefox/" in ua or "FxiOS" in ua:
		browser = "Firefox"
	elif "Chrome/" in ua or "CriOS" in ua:
		browser = "Chrome"
	elif "Safari/" in ua:
		browser = "Safari"
	else:
		browser = "Browser"
	if "iPhone" in ua or "iPad" in ua:
		os_name = "iPhone" if "iPhone" in ua else "iPad"
	elif "Android" in ua:
		os_name = "Android"
	elif "Windows" in ua:
		os_name = "Windows"
	elif "Mac OS X" in ua or "Macintosh" in ua:
		os_name = "macOS"
	elif "CrOS" in ua:
		os_name = "ChromeOS"
	elif "Linux" in ua:
		os_name = "Linux"
	else:
		os_name = ""
	return browser, os_name


@frappe.whitelist(methods=["POST"])
@_per_user_limit(limit=30, seconds=3600)
def register_subscription(portal: str, subscription: str, installed: int = 0) -> dict:
	"""Save this browser's push subscription for the signed-in user.

	The same browser endpoint signed in as someone else moves to the new user: a shared computer
	never shows the previous person's notifications."""
	from slcm.notifications.webpush import endpoint_hash, validate_endpoint, validate_keys

	portal = _portal(portal)
	_require_member(portal)
	try:
		data = json.loads(subscription) if isinstance(subscription, str) else subscription
		endpoint = data["endpoint"]
		p256dh = data["keys"]["p256dh"]
		auth = data["keys"]["auth"]
	except (ValueError, KeyError, TypeError):
		frappe.throw(_("The browser sent an invalid push subscription."), frappe.ValidationError)
	endpoint = validate_endpoint(endpoint)
	validate_keys(p256dh, auth)

	ua = ((frappe.get_request_header("User-Agent") if getattr(frappe.local, "request", None) else "") or "")[
		:500
	]
	browser, os_name = _device_from_ua(ua)
	label = f"{browser} on {os_name}" if os_name else browser
	if cint(installed):
		label = _("{0} (installed app)").format(label)

	values = {
		"user": frappe.session.user,
		"portal": PORTAL_LABELS[portal],
		"endpoint": endpoint,
		"p256dh": p256dh,
		"auth_secret": auth,
		"status": "Active",
		"device_label": label[:140],
		"browser": browser,
		"os": os_name,
		"user_agent": ua,
		"failure_count": 0,
		"last_error": None,
	}
	doc = save_subscription(endpoint_hash(endpoint), values)
	return {"name": doc.name, "device": doc.device_label}


def save_subscription(h: str, values: dict):
	"""Insert the device, or update it when its endpoint is already known (another user on a shared
	browser, a re-sync). Insert first: two requests for the same browser at once (the Turn on tap
	and the page's start-up sync) can't both see "not there yet" and collide on the unique hash.

	System action: the row is the caller's own device; the DocType has no create/write for portal users.
	"""
	savepoint = "slcm_push_subscription"
	frappe.db.savepoint(savepoint)
	messages = len(frappe.local.message_log)
	try:
		doc = frappe.get_doc({"doctype": "Portal Push Subscription", "endpoint_hash": h, **values})
		doc.insert(ignore_permissions=True)
		return doc
	except (frappe.UniqueValidationError, frappe.DuplicateEntryError):
		frappe.db.rollback(save_point=savepoint)
		# The conflict is expected here (every re-sync of a known browser): drop Frappe's
		# "Endpoint hash must be unique" message so it doesn't ride along on the response.
		del frappe.local.message_log[messages:]
	doc = frappe.get_doc("Portal Push Subscription", {"endpoint_hash": h})
	doc.update(values)
	doc.save(ignore_permissions=True)
	return doc


def _own_subscription(portal: str, endpoint: str | None = None, name: str | None = None):
	from slcm.notifications.webpush import endpoint_hash

	filters = {"user": frappe.session.user, "portal": PORTAL_LABELS[portal]}
	if name:
		filters["name"] = str(name)[:140]
	elif endpoint and isinstance(endpoint, str) and len(endpoint) <= 1000:
		filters["endpoint_hash"] = endpoint_hash(endpoint)
	else:
		frappe.throw(_("Missing device."), frappe.ValidationError)
	return frappe.db.get_value("Portal Push Subscription", filters)


@frappe.whitelist(methods=["POST"])
def unregister_subscription(portal: str, endpoint: str | None = None, name: str | None = None) -> bool:
	"""Stop push to one of the user's own devices (this browser by endpoint, or one by name)."""
	portal = _portal(portal)
	sub = _own_subscription(portal, endpoint, name)
	if sub:
		frappe.db.set_value("Portal Push Subscription", sub, "status", "Revoked")
	return bool(sub)


@frappe.whitelist(methods=["GET"])
def get_devices(portal: str) -> list[dict]:
	"""The user's devices with push on for this portal. `endpoint_hash` lets the page tell which
	one is this browser."""
	portal = _portal(portal)
	return frappe.get_all(
		"Portal Push Subscription",
		filters={"user": frappe.session.user, "portal": PORTAL_LABELS[portal], "status": "Active"},
		fields=["name", "device_label", "creation", "last_success_on", "endpoint_hash"],
		order_by="creation desc",
	)


@frappe.whitelist(methods=["POST"])
@_per_user_limit(limit=5, seconds=600)
def send_test(portal: str, endpoint: str) -> str:
	"""Send a test notification to this browser. Returns Sent / Retry / Failed / Expired."""
	from slcm.notifications.webpush import send_test as push_test

	portal = _portal(portal)
	sub = _own_subscription(portal, endpoint=endpoint)
	if not sub or frappe.db.get_value("Portal Push Subscription", sub, "status") != "Active":
		frappe.throw(_("Push isn't on for this device."), frappe.ValidationError)
	return push_test(sub)


# ── Student portal (server-rendered pages) ──────────────────────────────────


def student_feed_items(user: str, limit: int = 20) -> list[dict]:
	"""Stored notifications in the shape of slcm.api.student_portal.get_portal_notifications,
	so the student bell and Notifications page show them beside the live items."""
	from slcm.notifications.routes import safe_link, with_notification_id
	from slcm.notifications.service import get_categories as all_categories

	if not user or user == "Guest":
		return []
	rows = frappe.get_all(
		"Notification Log",
		filters={"for_user": user, "slcm_portal": "Student", "slcm_dismissed": 0},
		fields=[*FEED_FIELDS, "document_type"],
		order_by="creation desc",
		limit=limit,
	)
	cats = all_categories()
	out = []
	for r in rows:
		out.append(
			{
				"id": f"log:{r.name}",
				"log": r.name,
				"read": cint(r.read),
				"date": str(getdate(r.creation)),
				"type": "stored",
				"category": r.type or _("Notification"),
				"priority": r.slcm_priority or "Normal",
				"title": r.title or "",
				"subtitle": strip_html(r.description or "")[:160],
				"icon": "notifications",
				"lucide": (cats.get(r.type) or {}).get("icon") or "bell",
				"link": with_notification_id(safe_link("student", r.link), r.name),
				"sort_key": -1 if not r.read else 3,
				"document_type": r.document_type,
				"document_name": r.document_name,
			}
		)
	return out
