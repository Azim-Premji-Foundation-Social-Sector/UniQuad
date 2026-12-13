"""notify(): the one way SLCM code sends a portal notification.

	Business event -> notify() -> (after the event's transaction commits) background job ->
	Notification Log per user (history, unread count, realtime) -> Web Push to that user's
	devices for the portal -> Portal Push Delivery Log -> email, when the portal's settings
	have "Email portal notifications" on

- Nothing runs inside the business transaction: notify() only queues, and a rolled-back
  transaction queues nothing. A failing notification never breaks the event that caused it.
- Idempotent: an `event_key` is stored per recipient with a unique index, so firing the same
  event twice (a re-save, a retried job, two workers) gives each person one notification.
"""

import frappe
from frappe import _
from frappe.utils import cint, strip_html

from slcm.notifications.constants import (
	CATEGORY_NAMES,
	EMAILED_ELSEWHERE,
	MAX_MESSAGE,
	MAX_TITLE,
	PORTAL_KEYS,
	PORTAL_LABELS,
	PORTAL_SETTINGS,
	PRIORITIES,
)
from slcm.notifications.routes import build_link

BATCH_SIZE = 500


def get_categories() -> dict:
	"""{name: {enabled, send_push, generic_lock_screen, icon, default_priority, portals}}"""

	def load():
		rows = frappe.get_all(
			"Portal Notification Category",
			fields=[
				"name",
				"enabled",
				"send_push",
				"generic_lock_screen",
				"icon",
				"default_priority",
				"for_parent",
				"for_faculty",
				"for_student",
			],
		)
		out = {}
		for r in rows:
			r["portals"] = [p for p in PORTAL_KEYS if cint(r.get(f"for_{p}"))]
			out[r.name] = r
		return out

	return frappe.cache.get_value("slcm_portal_notification_categories", load)


def clear_category_cache(*args, **kwargs):
	frappe.cache.delete_value("slcm_portal_notification_categories")


def notify(
	portal: str,
	category: str,
	users,
	title: str,
	message: str = "",
	*,
	path: str = "",
	params: dict | None = None,
	reference_doctype: str | None = None,
	reference_name: str | None = None,
	event_key: str | None = None,
	priority: str | None = None,
	push_message: str | None = None,
	now: bool = False,
) -> bool:
	"""Queue a notification for `users` (User names) of `portal` ("parent" / "faculty" / "student").

	Returns False (and sends nothing) when the category is switched off or doesn't belong to the
	portal. Raises for programming errors (unknown portal or category, a bad link).
	`now=True` delivers in this transaction (tests, or a job that already runs in the background).
	"""
	if portal not in PORTAL_KEYS:
		frappe.throw(_("Unknown portal: {0}").format(portal))
	if category not in CATEGORY_NAMES:
		frappe.throw(_("Unknown notification category: {0}").format(category))
	cat = get_categories().get(category)
	if not cat or not cint(cat.get("enabled")) or portal not in cat["portals"]:
		return False
	if priority not in PRIORITIES:
		priority = cat.get("default_priority") or "Normal"

	users = [u for u in dict.fromkeys(users or []) if u and u not in ("Guest", "Administrator")]
	if not users:
		return False

	payload = {
		"portal": portal,
		"category": category,
		"title": strip_html(title or "").strip()[:MAX_TITLE] or category,
		"message": strip_html(message or "").strip()[:MAX_MESSAGE],
		"link": build_link(portal, path, params),
		"reference_doctype": reference_doctype,
		"reference_name": reference_name,
		"event_key": (event_key or "")[:140] or None,
		"priority": priority,
		"push_message": push_message,
	}
	if now or frappe.in_test:
		# Tests roll back instead of committing, so the after-commit queue would never run.
		deliver(payload, users)
	else:
		_queue(payload, users)
	return True


# ── Queue: flushed once per transaction, after it commits ────────────────────


def _queue(payload, users):
	queue = getattr(frappe.local, "slcm_notify_queue", None)
	if queue is None:
		queue = frappe.local.slcm_notify_queue = []
		frappe.db.after_commit.add(_flush)
		frappe.db.after_rollback.add(_drop)
	queue.append((payload, users))


def _drop():
	frappe.local.slcm_notify_queue = None


def _flush():
	queue = getattr(frappe.local, "slcm_notify_queue", None) or []
	frappe.local.slcm_notify_queue = None
	for payload, users in queue:
		for i in range(0, len(users), BATCH_SIZE):
			try:
				frappe.enqueue(
					"slcm.notifications.service.deliver",
					queue="default",
					payload=payload,
					users=users[i : i + BATCH_SIZE],
				)
			except Exception:
				# Redis down: the event itself already succeeded; keep a trace for the admin.
				frappe.log_error(title="Portal notification: could not queue")


# ── Job ─────────────────────────────────────────────────────────────────────


def deliver(payload: dict, users: list[str]):
	"""Create the Notification Logs, then push them. Runs as a background job."""
	from slcm.notifications import webpush
	from slcm.notifications.recipients import portal_users

	categories = get_categories()
	created = []
	# Only enabled users who may open this portal, whatever the caller passed
	users = portal_users(users, payload["portal"])
	label = PORTAL_LABELS[payload["portal"]]
	key = payload.get("event_key")
	existing = set()
	if key:
		existing = set(
			frappe.get_all(
				"Notification Log",
				filters={"for_user": ["in", users], "slcm_event_key": key},
				pluck="for_user",
			)
		)
	for user in users:
		if user in existing:
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"type": payload["category"],
				"title": payload["title"],
				"subject": payload["title"],
				"description": payload["message"],
				"email_content": payload["message"],
				"link": payload["link"],
				"document_type": payload.get("reference_doctype"),
				"document_name": payload.get("reference_name"),
				"slcm_portal": label,
				"slcm_priority": payload["priority"],
				"slcm_event_key": key,
				"slcm_push_message": payload.get("push_message"),
			}
		)
		savepoint = "slcm_notify"
		frappe.db.savepoint(savepoint)
		try:
			# System action: recipients were worked out on the server; portal users can't create logs.
			doc.insert(ignore_permissions=True)
		except (frappe.DuplicateEntryError, frappe.UniqueValidationError):
			frappe.db.rollback(save_point=savepoint)  # same event already notified this user
			continue
		created.append(doc)

	if created:
		# The push links open the notification; it must be readable before the phone buzzes.
		# (Not in tests: IntegrationTestCase rolls back.)
		if not frappe.in_test:
			frappe.db.commit()  # nosemgrep
		for user in dict.fromkeys(d.for_user for d in created):
			frappe.publish_realtime("slcm_notifications", {"portal": payload["portal"]}, user=user)
		try:
			webpush.push_logs(created, categories)
		except Exception:
			frappe.log_error(title="Portal notification: push failed")
		try:
			email_logs(created, payload)
		except Exception:
			frappe.log_error(title="Portal notification: email failed")
		if not frappe.in_test:
			frappe.db.commit()  # nosemgrep

	if payload.get("push_message"):
		from slcm.slcm.doctype.portal_push_message.portal_push_message import update_stats

		update_stats(payload["push_message"])


def email_enabled(portal: str, category: str) -> bool:
	"""The portal's settings switch ("Email portal notifications", on by default)."""
	if category in EMAILED_ELSEWHERE:
		return False
	return bool(cint(frappe.db.get_single_value(PORTAL_SETTINGS[portal], "email_portal_notifications")))


def email_logs(logs: list, payload: dict):
	"""One email per new notification, to the user's email, linking to the page in the portal.

	Frappe's own "new notification" email stays off for portal categories (hooks.py
	notification_skip_email_types): it links to the Desk form, which portal users can't open,
	and it can't follow a per-portal switch.
	"""
	from frappe.utils import escape_html, get_url

	from slcm.notifications.routes import with_notification_id

	if not logs or not email_enabled(payload["portal"], payload["category"]):
		return
	emails = dict(
		frappe.get_all(
			"User",
			filters={"name": ["in", [d.for_user for d in logs]], "enabled": 1},
			fields=["name", "email"],
			as_list=True,
		)
	)
	portal = _("{0} Portal").format(_(PORTAL_LABELS[payload["portal"]]))
	title = escape_html(payload["title"])
	message = escape_html(payload["message"] or "").replace("\n", "<br>")
	for log in logs:
		recipient = emails.get(log.for_user)
		if not recipient:
			continue
		url = escape_html(get_url(with_notification_id(log.link, log.name)))
		frappe.sendmail(
			recipients=[recipient],
			subject=payload["title"],
			message=(
				f"<p><strong>{title}</strong></p>"
				+ (f"<p>{message}</p>" if message else "")
				+ f'<p><a href="{url}">{escape_html(_("Open in the {0}").format(portal))}</a></p>'
			),
			header=[portal, "blue"],
			reference_doctype="Notification Log",
			reference_name=log.name,
		)


def publish_change(user: str, portal: str):
	"""Other open tabs and devices of `user` refresh their bell (read / dismissed)."""
	frappe.publish_realtime("slcm_notifications", {"portal": portal}, user=user, after_commit=True)
