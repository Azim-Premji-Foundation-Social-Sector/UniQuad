# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""An announcement or alert a Notification Manager sends to portal users. Submit = send (now, or
at `scheduled_at`). Recipients are worked out on the server when it sends, from existing SLCM
records (slcm.notifications.recipients.resolve_audience)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, cint, get_datetime, now_datetime, strip_html

from slcm.notifications.constants import (
	AUDIENCE_DOCTYPES,
	AUDIENCES_BY_PORTAL,
	MAX_ATTEMPTS,
	MAX_MESSAGE,
	MAX_TITLE,
)


class PortalPushMessage(Document):
	@property
	def portal_key(self) -> str:
		return (self.portal or "").lower()

	def validate(self):
		from slcm.notifications.routes import build_link
		from slcm.notifications.service import get_categories

		key = self.portal_key
		if key not in AUDIENCES_BY_PORTAL:
			frappe.throw(_("Choose a portal."))
		if self.audience not in AUDIENCES_BY_PORTAL[key]:
			frappe.throw(
				_("{0} can't be used for the {1} Portal. Choose one of: {2}.").format(
					_(self.audience), _(self.portal), ", ".join(_(a) for a in AUDIENCES_BY_PORTAL[key])
				)
			)
		cat = get_categories().get(self.category)
		if not cat or key not in cat["portals"]:
			frappe.throw(_("{0} isn't a category of the {1} Portal.").format(self.category, _(self.portal)))
		if not cint(cat.get("enabled")):
			frappe.throw(_("The {0} category is switched off.").format(self.category))

		self.title = strip_html(self.title or "").strip()[:MAX_TITLE]
		self.message = strip_html(self.message or "").strip()
		if not self.title or not self.message:
			frappe.throw(_("Add a title and a message."))
		if len(self.message) > MAX_MESSAGE:
			frappe.throw(_("Keep the message under {0} characters.").format(MAX_MESSAGE))
		self.open_page = (self.open_page or "").strip()
		build_link(key, self.open_page)  # raises for anything outside the portal

		doctype = AUDIENCE_DOCTYPES[self.audience]
		if doctype:
			seen = set()
			rows = []
			for row in self.targets:
				if row.target_doctype != doctype:
					frappe.throw(
						_('Row {0}: for "{1}" every row must be a {2}.').format(
							row.idx, _(self.audience), _(doctype)
						)
					)
				if row.target_name in seen:
					continue
				seen.add(row.target_name)
				rows.append(row)
			self.targets = rows
			if not self.targets:
				frappe.throw(_("Add at least one {0} under Which ones.").format(_(doctype)))
		else:
			self.targets = []

		if self.docstatus == 0:
			self.status = "Draft"

	def before_submit(self):
		if self.scheduled_at and get_datetime(self.scheduled_at) <= now_datetime():
			self.scheduled_at = None
		users = self.resolve()
		if not users:
			frappe.throw(
				_("No one with access to the {0} Portal matches these recipients.").format(_(self.portal))
			)
		self.recipient_count = len(users)
		self.status = "Scheduled" if self.scheduled_at else "Queued"

	def on_submit(self):
		if self.status == "Queued":
			frappe.enqueue(
				"slcm.slcm.doctype.portal_push_message.portal_push_message.send_message",
				name=self.name,
				enqueue_after_commit=True,
			)

	def on_cancel(self):
		if self.status not in ("Scheduled", "Queued"):
			frappe.throw(_("This message has already been sent and can't be cancelled."))
		self.db_set("status", "Cancelled")

	def resolve(self) -> list[str]:
		from slcm.notifications.recipients import resolve_audience

		return resolve_audience(self.portal_key, self.audience, [r.target_name for r in self.targets])

	@frappe.whitelist()
	def preview_recipients(self) -> dict:
		self.check_permission("read")
		return {"count": len(self.resolve())}

	@frappe.whitelist(methods=["POST"])
	def retry_failed(self) -> dict:
		"""Give failed pushes of this message one more try now."""
		self.check_permission("submit")
		rows = frappe.get_all(
			"Portal Push Delivery Log", filters={"push_message": self.name, "status": "Failed"}, pluck="name"
		)
		for name in rows:
			frappe.db.set_value(
				"Portal Push Delivery Log",
				name,
				{"status": "Retry", "attempts": MAX_ATTEMPTS - 1, "next_retry_at": now_datetime()},
			)
		if rows:
			frappe.enqueue("slcm.notifications.tasks.retry_push_deliveries", enqueue_after_commit=True)
			update_stats(self.name)
		return {"count": len(rows)}


def send_message(name: str):
	"""Background job (and the scheduler for scheduled messages)."""
	from slcm.notifications.service import notify

	doc = frappe.get_doc("Portal Push Message", name)
	if doc.docstatus != 1 or doc.status not in ("Scheduled", "Queued"):
		return
	users = doc.resolve()
	doc.db_set({"status": "Sending", "recipient_count": len(users), "sent_on": now_datetime()})
	sent = users and notify(
		doc.portal_key,
		doc.category,
		users,
		doc.title,
		doc.message,
		path=doc.open_page,
		reference_doctype=doc.doctype,
		reference_name=doc.name,
		event_key=f"MSG:{doc.name}",
		priority=doc.priority,
		push_message=doc.name,
	)
	if not sent:
		doc.db_set("status", "Sent" if not users else "Cancelled")
		if users:
			doc.add_comment("Comment", _("Not sent: the {0} category was switched off.").format(doc.category))


def update_stats(name: str, final: bool = False):
	"""Recount delivery for a message (each delivery job and the retry job call this)."""
	msg = frappe.db.get_value(
		"Portal Push Message", name, ["status", "recipient_count", "sent_on", "docstatus"], as_dict=True
	)
	if not msg or msg.docstatus != 1:
		return
	inapp = frappe.db.count("Notification Log", {"slcm_push_message": name})
	counts = dict(
		frappe.db.sql(
			"select status, count(*) from `tabPortal Push Delivery Log` where push_message = %s group by status",
			name,
		)
	)
	values = {
		"inapp_count": inapp,
		"push_sent": cint(counts.get("Sent")),
		"push_failed": cint(counts.get("Failed")),
		"push_retrying": cint(counts.get("Retry")),
		"push_expired": cint(counts.get("Expired")),
	}
	stale = msg.sent_on and get_datetime(msg.sent_on) < add_to_date(now_datetime(), minutes=-15)
	if msg.status in ("Sending", "Sent", "Partially Failed") and (
		final or stale or inapp >= cint(msg.recipient_count)
	):
		if not values["push_retrying"]:
			values["status"] = "Partially Failed" if values["push_failed"] else "Sent"
	frappe.db.set_value("Portal Push Message", name, values, update_modified=False)


def finalize_stale():
	"""Scheduler: settle messages still marked Sending (e.g. a recipient was disabled meanwhile)."""
	for name in frappe.get_all(
		"Portal Push Message",
		filters={
			"docstatus": 1,
			"status": ["in", ["Sending", "Sent", "Partially Failed"]],
			"sent_on": [">", add_to_date(now_datetime(), days=-2)],
		},
		pluck="name",
	):
		update_stats(name)
