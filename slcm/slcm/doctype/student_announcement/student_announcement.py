# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import today, nowdate, getdate


# At most this many reminders waiting to go out per announcement (keeps phones from being flooded)
MAX_SCHEDULED_REMINDERS = 10


class StudentAnnouncement(Document):
	def validate(self):
		if self.expiry_date and self.publish_date and self.expiry_date < self.publish_date:
			frappe.throw("Expiry Date cannot be before Publish Date.")
		self.validate_reminders()

	def validate_reminders(self):
		"""Reminders (Announcement Reminder rows) are sent by the scheduler. Status, Sent On and
		Recipients belong to the server: a form left open while a reminder went out must not
		turn it back into Scheduled."""
		from frappe import _
		from frappe.utils import add_to_date, get_datetime, now_datetime

		saved = {}
		if not self.is_new():
			for r in frappe.get_all(
				"Announcement Reminder",
				filters={"parent": self.name, "parenttype": self.doctype},
				fields=["name", "remind_at", "status", "sent_on", "recipients"],
			):
				saved[r.name] = r

		# A minute of slack for the time it takes to fill the row in and save
		earliest = add_to_date(now_datetime(), minutes=-1)
		seen = set()
		scheduled = 0
		for row in self.get("reminders") or []:
			old = saved.get(row.name)
			if old:
				row.status, row.sent_on, row.recipients = old.status, old.sent_on, old.recipients
			else:
				row.status, row.sent_on, row.recipients = "Scheduled", None, 0
			when = get_datetime(row.remind_at)
			changed = not old or get_datetime(old.remind_at) != when

			if row.status != "Scheduled":
				if changed:
					frappe.throw(
						_(
							"Row {0}: this reminder was already {1}; add a new one instead of changing it."
						).format(row.idx, _(row.status).lower())
					)
				continue

			scheduled += 1
			if when in seen:
				frappe.throw(_("Row {0}: there is already a reminder at this time.").format(row.idx))
			seen.add(when)
			if not changed:
				continue
			if when < earliest:
				frappe.throw(_("Row {0}: the reminder time has to be in the future.").format(row.idx))
			if self.publish_date and when.date() < getdate(self.publish_date):
				frappe.throw(_("Row {0}: the reminder can't be before the Publish Date.").format(row.idx))
			if self.expiry_date and when.date() > getdate(self.expiry_date):
				frappe.throw(_("Row {0}: the reminder can't be after the Expiry Date.").format(row.idx))

		if scheduled > MAX_SCHEDULED_REMINDERS:
			frappe.throw(
				_("At most {0} reminders can be waiting to go out for one announcement.").format(
					MAX_SCHEDULED_REMINDERS
				)
			)

	def before_save(self):
		if not self.publish_date:
			self.publish_date = today()


# A second "Send again" for the same announcement within this window is refused (double clicks)
RESEND_COOLDOWN_SECONDS = 120


@frappe.whitelist(methods=["POST"])
def send_again(name: str) -> dict:
	"""Send the announcement's notification again to its current audience (bell, push, and email
	when Student Portal Settings has it on), instead of creating a new announcement."""
	from frappe import _
	from frappe.utils import now_datetime

	from slcm.notifications.events import _live, send_student_announcement

	doc = frappe.get_doc("Student Announcement", name)
	doc.check_permission("write")
	if not _live(doc):
		frappe.throw(
			_("Only an active announcement whose publish date has come and which hasn't expired can be sent.")
		)

	lock = f"slcm:student-announcement-resend:{doc.name}"
	if frappe.cache.get_value(lock):
		frappe.throw(
			_("This announcement was just sent. Please wait a couple of minutes before sending it again.")
		)

	queued, count = send_student_announcement(doc, f"ANN:{doc.name}:R{now_datetime():%Y%m%d%H%M%S}")
	if not count:
		frappe.throw(_("No students with a portal account match this announcement's audience."))
	if not queued:
		frappe.throw(
			_(
				"Nothing was sent: the announcement's category is switched off in Portal Notification Category."
			)
		)

	frappe.cache.set_value(lock, 1, expires_in_sec=RESEND_COOLDOWN_SECONDS)
	doc.add_comment("Info", _("Notification sent again to {0} student(s).").format(count))
	return {"recipients": count}


@frappe.whitelist(methods=["POST"])
def add_reminder(name: str, remind_at: str) -> dict:
	"""The form's "Set reminder": add a scheduled reminder and save (validate_reminders checks the
	time). Nothing changes when the time is refused."""
	from frappe.utils import get_datetime

	doc = frappe.get_doc("Student Announcement", name)
	doc.check_permission("write")
	try:
		when = get_datetime(remind_at)
	except Exception:
		when = None
	if not when:
		frappe.throw(frappe._("Choose a date and time for the reminder."))
	doc.append("reminders", {"remind_at": when})
	doc.save()
	return {"remind_at": str(when)}


@frappe.whitelist(allow_guest=False)
def get_active_announcements(student=None, limit=20):
	"""Return announcements visible to the given student."""
	today_str = nowdate()

	records = frappe.get_all(
		"Student Announcement",
		filters=[["is_active", "=", 1], ["publish_date", "<=", today_str]],
		fields=[
			"name", "title", "content", "announcement_type", "priority",
			"publish_date", "expiry_date", "target_audience",
		],
		order_by="priority desc, publish_date desc",
		limit=int(limit),
		ignore_permissions=True,
	)

	student_data = None
	if student:
		student_data = frappe.db.get_value(
			"Student Master", student, ["programme_of_study"], as_dict=True
		)
		if student_data:
			# Announcement Programme Target.programme links to Programme;
			# Student Master has no batch_year field.
			student_data.programme = student_data.programme_of_study
			student_data.batch_year = None

	visible = []
	today_date = getdate(today_str)
	for r in records:
		if r.expiry_date and getdate(r.expiry_date) < today_date:
			continue

		if r.target_audience == "All Students":
			visible.append(r)
			continue

		if not student_data:
			visible.append(r)
			continue

		if r.target_audience == "Specific Programme(s)":
			target_programmes = frappe.get_all(
				"Announcement Programme Target",
				filters={"parent": r.name},
				fields=["programme"],
				ignore_permissions=True,
			)
			if any(t.programme == student_data.programme for t in target_programmes):
				visible.append(r)

		elif r.target_audience == "Specific Batch Year(s)":
			target_batches = frappe.get_all(
				"Announcement Batch Target",
				filters={"parent": r.name},
				fields=["batch_year"],
				ignore_permissions=True,
			)
			if any(str(t.batch_year) == str(student_data.batch_year or "") for t in target_batches):
				visible.append(r)

	return visible
