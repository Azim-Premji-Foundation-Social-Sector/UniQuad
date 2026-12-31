"""Business events -> portal notifications (hooks.doc_events and two scheduler calls).

Each handler only reads the document that changed and calls notify(); the business rules stay
where they are. A handler never raises: a notification problem must not block saving the
attendance, payment or announcement that caused it.
"""

import functools
import re
from html import unescape

import frappe
from frappe import _
from frappe.utils import add_days, cint, fmt_money, formatdate, getdate, nowdate

from slcm.notifications import notify
from slcm.notifications import recipients as R


def _safe(fn):
	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		if (
			frappe.flags.in_import
			or frappe.flags.in_migrate
			or frappe.flags.in_patch
			or frappe.flags.in_install
		):
			return
		try:
			fn(*args, **kwargs)
		except Exception:
			frappe.log_error(title=f"Portal notification: {fn.__name__}")

	return wrapper


def _plain(html_text, limit=200):
	text = " ".join(unescape(re.sub(r"<[^>]+>", " ", html_text or "")).split())
	return text[: limit - 1] + "…" if len(text) > limit else text


def _first_name(student):
	return frappe.db.get_value("Student Master", student, "first_name") or _("Your ward")


def _course_label(course=None, class_name=None):
	if course:
		return frappe.db.get_value("Course", course, "course_name") or course
	if class_name:
		return frappe.db.get_value("Classes", class_name, "course_name") or class_name
	return _("a class")


def _live(doc):
	today = getdate(nowdate())
	return (
		cint(doc.is_active)
		and doc.publish_date
		and getdate(doc.publish_date) <= today
		and (not doc.expiry_date or getdate(doc.expiry_date) >= today)
	)


# ── Announcements ───────────────────────────────────────────────────────────


def _announcement_students(doc):
	audience = doc.target_audience or "All Students"
	if audience == "All Students":
		return R.active_students()
	if audience == "Specific Programme(s)":
		programmes = [r.programme for r in doc.get("target_programmes") or [] if r.programme]
		return R.active_students({"programme_of_study": ["in", programmes]}) if programmes else []
	if audience == "Specific Batch Year(s)":
		# Same rule as the student portal: the batch or the academic year matches
		years = [str(r.batch_year) for r in doc.get("target_batch_years") or [] if r.batch_year]
		if not years:
			return []
		return list(
			dict.fromkeys(
				R.active_students({"batch": ["in", years]})
				+ R.active_students({"academic_year": ["in", years]})
			)
		)
	if audience == "Specific Student(s)":
		return [r.student for r in doc.get("target_students") or [] if r.student]
	return []


def send_student_announcement(doc, event_key: str) -> tuple[bool, int]:
	"""Notify the announcement's audience. Returns (queued, number of users addressed).
	Each event_key reaches a person once: saving again re-uses "ANN:<name>" (sends nothing new);
	"Send again" passes a fresh key (slcm.slcm.doctype.student_announcement.send_again)."""
	users = R.student_users(_announcement_students(doc))
	queued = notify(
		"student",
		"Important Notice" if doc.priority == "Urgent" else "Announcement",
		users,
		doc.title,
		_plain(doc.content) or doc.announcement_type,
		path="announcements",
		reference_doctype=doc.doctype,
		reference_name=doc.name,
		event_key=event_key,
		priority=doc.priority,
	)
	return queued, len(users)


@_safe
def on_student_announcement(doc, method=None):
	if not _live(doc):
		return
	send_student_announcement(doc, f"ANN:{doc.name}")


@_safe
def on_faculty_announcement(doc, method=None):
	if not _live(doc):
		return
	audience = doc.target_audience or "All Faculty"
	if audience == "Specific Department(s)":
		users = R.faculty_users(
			departments=[r.department for r in doc.get("target_departments") or [] if r.department]
		)
	elif audience == "Specific Faculty":
		users = R.faculty_users(faculty=[r.faculty for r in doc.get("target_faculties") or [] if r.faculty])
	else:
		users = R.faculty_users()
	notify(
		"faculty",
		"Important Notice" if doc.priority == "Urgent" else "Announcement",
		users,
		doc.title,
		_plain(doc.content) or doc.announcement_type,
		path="communication",
		reference_doctype=doc.doctype,
		reference_name=doc.name,
		event_key=f"FANN:{doc.name}",
		priority=doc.priority,
	)


def send_due_announcement_reminders():
	"""Every 5 minutes: Student Announcement reminders whose time has come. Each reminder row has
	its own event key, so a row processed twice still reaches each person once. A reminder for an
	announcement that is no longer live (inactive or expired) is marked Skipped."""
	from frappe.utils import now_datetime

	for row in frappe.get_all(
		"Announcement Reminder",
		filters={
			"parenttype": "Student Announcement",
			"status": "Scheduled",
			"remind_at": ["<=", now_datetime()],
		},
		fields=["name", "parent"],
		order_by="remind_at asc",
	):
		# One reminder failing must not undo the others (the scheduler commits at the end)
		frappe.db.savepoint("slcm_announcement_reminder")
		try:
			doc = frappe.get_doc("Student Announcement", row.parent)
			queued, count = (False, 0)
			if _live(doc):
				queued, count = send_student_announcement(doc, f"ANN:{doc.name}:REM:{row.name}")
			sent = bool(queued and count)
			frappe.db.set_value(
				"Announcement Reminder",
				row.name,
				{
					"status": "Sent" if sent else "Skipped",
					"sent_on": now_datetime(),
					"recipients": count if sent else 0,
				},
				update_modified=False,
			)
			doc.add_comment(
				"Info",
				_("Reminder sent to {0} student(s).").format(count)
				if sent
				else _("Reminder skipped: the announcement isn't live or no one matches its audience."),
			)
		except Exception:
			frappe.db.rollback(save_point="slcm_announcement_reminder")
			frappe.log_error(title=f"Portal notification: announcement reminder {row.name}")


def publish_due_announcements():
	"""Daily: announcements whose publish date is today (saved earlier with a future date)."""
	today = nowdate()
	for dt, handler in (
		("Student Announcement", on_student_announcement),
		("Faculty Announcement", on_faculty_announcement),
	):
		for name in frappe.get_all(dt, filters={"is_active": 1, "publish_date": today}, pluck="name"):
			handler(frappe.get_doc(dt, name))


# ── Attendance ──────────────────────────────────────────────────────────────


@_safe
def on_student_attendance(doc, method=None):
	"""Absent: tell the parents and the student. Only for recent classes, so a bulk import or a
	correction of last month's register doesn't flood phones."""
	if doc.status != "Absent" or not doc.student:
		return
	# Off unless Attendance Settings > Parent Absence Alert > "Notify when a student is marked absent"
	if not cint(frappe.db.get_single_value("Attendance Settings", "notify_class_absence")):
		return
	before = doc.get_doc_before_save()
	if before and before.status == "Absent":
		return
	day = doc.attendance_date or doc.get("date")
	if not day or getdate(day) < getdate(add_days(nowdate(), -1)):
		return
	course = _course_label(doc.course, doc.class_name)
	when = formatdate(day, "dd MMM yyyy")
	notify(
		"parent",
		"Student Absent",
		R.parent_users([doc.student]),
		_("{0} was marked absent").format(_first_name(doc.student)),
		f"{course} · {when}",
		path="attendance",
		params={"ward": doc.student},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
		event_key=f"ABS:{doc.name}",
	)
	notify(
		"student",
		"Attendance Update",
		R.student_users([doc.student]),
		_("Marked absent in {0}").format(course),
		_("{0}. If this is wrong, contact the course faculty.").format(when),
		path="attendance",
		reference_doctype=doc.doctype,
		reference_name=doc.name,
		event_key=f"ABS:{doc.name}",
	)


@_safe
def on_condonation_submit(doc, method=None):
	"""A condonation request reaches the class's faculty member for a recommendation."""
	if not doc.class_name:
		return
	notify(
		"faculty",
		"Approval Request",
		R.class_faculty_users(doc.class_name),
		_("Condonation request from {0}").format(doc.student_name or doc.student),
		_("{0} · awaiting your recommendation").format(_course_label(doc.course, doc.class_name)),
		path="attendance",
		params={"tab": "condonation"},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
		event_key=f"CDN:{doc.name}",
	)


def rfid_no_swipe(student, last_swipe_text: str):
	"""Called by slcm.slcm.utils.parent_rfid_alert next to its email (once per student per day)."""
	try:
		notify(
			"parent",
			"Campus Entry and Exit",
			R.parent_users([student.name]),
			_("No campus entry recorded for {0}").format(student.first_name or _("your ward")),
			_("Last swipe: {0}").format(last_swipe_text),
			path="attendance",
			params={"ward": student.name},
			event_key=f"RFID:{student.name}:{nowdate()}",
			priority="Important",
		)
	except Exception:
		frappe.log_error(title="Portal notification: rfid_no_swipe")


# ── Fees ────────────────────────────────────────────────────────────────────


@_safe
def on_fee_payment_submit(doc, method=None):
	if not doc.student:
		return
	amount = doc.paid_amount or doc.amount
	title = (
		_("Payment received: {0}").format(fmt_money(amount, currency="INR"))
		if amount
		else _("Payment received")
	)
	message = " · ".join(x for x in (doc.fee_component or _("Fees"), _("Receipt {0}").format(doc.name)) if x)
	common = dict(reference_doctype=doc.doctype, reference_name=doc.name, event_key=f"PAY:{doc.name}")
	notify(
		"parent",
		"Payment Confirmation",
		R.parent_users([doc.student]),
		title,
		message,
		path="fees",
		params={"ward": doc.student},
		**common,
	)
	notify(
		"student",
		"Payment Confirmation",
		R.student_users([doc.student]),
		title,
		message,
		path="fees",
		**common,
	)


def fee_reminder(demand, reminder: dict):
	"""Called by slcm.slcm.fee.scheduler.send_due_reminders for each demand it reminds about."""
	try:
		overdue = cint(reminder.get("offset")) < 0
		due = formatdate(demand.due_date, "dd MMM yyyy") if demand.get("due_date") else ""
		title = _("Fee overdue since {0}").format(due) if overdue else _("Fee due on {0}").format(due)
		message = " · ".join(
			x
			for x in (
				fmt_money(demand.get("outstanding_amount") or 0, currency="INR"),
				demand.get("fee_component"),
			)
			if x
		)
		common = dict(
			reference_doctype="Fee Demand",
			reference_name=demand.name,
			event_key=f"FEE:{demand.name}:{reminder.get('flag')}",
			priority="Important" if overdue else "Normal",
		)
		notify(
			"parent",
			"Fee Reminder",
			R.parent_users([demand.student]),
			title,
			message,
			path="fees",
			params={"ward": demand.student},
			**common,
		)
		notify(
			"student",
			"Fee Reminder",
			R.student_users([demand.student]),
			title,
			message,
			path="fees",
			**common,
		)
	except Exception:
		frappe.log_error(title="Portal notification: fee_reminder")
