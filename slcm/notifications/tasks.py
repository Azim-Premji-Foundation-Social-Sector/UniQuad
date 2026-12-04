"""Scheduler jobs for portal notifications (hooks.scheduler_events)."""

import frappe
from frappe.utils import add_days, now_datetime

from slcm.notifications.constants import MAX_ATTEMPTS


def retry_push_deliveries():
	"""Every 5 minutes: resend pushes that hit a rate limit, an outage or a network error."""
	from slcm.notifications import webpush
	from slcm.notifications.service import get_categories

	rows = frappe.get_all(
		"Portal Push Delivery Log",
		filters={"status": "Retry", "next_retry_at": ["<=", now_datetime()]},
		fields=["name", "notification_log", "subscription", "attempts", "push_message"],
		order_by="next_retry_at asc",
		limit=500,
	)
	if not rows or not webpush.push_enabled():
		return
	categories = get_categories()
	jobs = []
	for r in rows:
		log = (
			frappe.db.get_value(
				"Notification Log",
				r.notification_log,
				[
					"name",
					"title",
					"description",
					"link",
					"slcm_portal",
					"slcm_priority",
					"type",
					"document_name",
					"creation",
					"for_user",
				],
				as_dict=True,
			)
			if r.notification_log
			else None
		)
		sub = (
			frappe.db.get_value(
				"Portal Push Subscription",
				r.subscription,
				["name", "user", "portal", "endpoint", "p256dh", "device_label", "failure_count", "status"],
				as_dict=True,
			)
			if r.subscription
			else None
		)
		if not log or not sub or sub.status != "Active":
			frappe.db.set_value(
				"Portal Push Delivery Log",
				r.name,
				{
					"status": "Failed",
					"next_retry_at": None,
					"error": "Notification or device no longer available",
				},
			)
			continue
		auth = frappe.utils.password.get_decrypted_password(
			"Portal Push Subscription", sub.name, "auth_secret", raise_exception=False
		)
		if not auth:
			frappe.db.set_value(
				"Portal Push Delivery Log", r.name, {"status": "Failed", "next_retry_at": None}
			)
			continue
		jobs.append(
			{
				"sub": {**sub, "auth": auth, "device": sub.device_label},
				"payload": webpush.build_payload(log, categories.get(log.type)),
				"priority": log.slcm_priority or "Normal",
				"attempts": min(r.attempts, MAX_ATTEMPTS - 1),
				"delivery": r.name,
				"log": log.name,
				"push_message": r.push_message,
			}
		)
	if jobs:
		webpush.send_batch(jobs)
	for message in {r.push_message for r in rows if r.push_message}:
		from slcm.slcm.doctype.portal_push_message.portal_push_message import update_stats

		update_stats(message)


def send_scheduled_messages():
	"""Every 5 minutes: Portal Push Messages whose scheduled time has come."""
	from slcm.slcm.doctype.portal_push_message.portal_push_message import send_message

	for name in frappe.get_all(
		"Portal Push Message",
		filters={"docstatus": 1, "status": "Scheduled", "scheduled_at": ["<=", now_datetime()]},
		pluck="name",
	):
		send_message(name)


def cleanup_subscriptions():
	"""Daily: forget devices that were removed or expired more than 90 days ago."""
	frappe.db.delete(
		"Portal Push Subscription",
		{"status": ["in", ["Revoked", "Expired"]], "modified": ["<", add_days(now_datetime(), -90)]},
	)
