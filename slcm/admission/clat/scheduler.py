# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Daily CLAT jobs (hooks.py, 10:00): fee reminders, fee default, Class XII marksheet reminders."""

import frappe
from frappe.utils import cint, date_diff, get_datetime, getdate, now_datetime, today

from slcm.admission.clat import CANDIDATE, ROUND, get_settings, mailer


def _reminder_days() -> set[int]:
	raw = get_settings().fee_reminder_days or ""
	return {cint(x) for x in raw.replace(";", ",").split(",") if x.strip().isdigit()}


def _active_rounds():
	return frappe.get_all(
		ROUND, filters={"status": "Active"}, fields=["name", "fee_deadline", "class_xii_deadline"]
	)


def daily():
	for job in (send_fee_reminders, handle_fee_default, send_class_xii_reminders):
		try:
			job()
		except Exception:
			frappe.log_error(title=f"CLAT daily job failed: {job.__name__}")


def send_fee_reminders():
	days = _reminder_days()
	if not days:
		return
	for r in _active_rounds():
		if not r.fee_deadline:
			continue
		left = date_diff(getdate(r.fee_deadline), getdate(today()))
		if left not in days:
			continue
		for name in frappe.get_all(
			CANDIDATE,
			{"admission_round": r.name, "status": "Fee Pending", "university_fee_status": "Pending"},
			pluck="name",
		):
			_try_mail(name, "fee_reminder", {"days_left": left})


def handle_fee_default():
	"""After the fee deadline: mark unpaid candidates Overdue, and cancel them if the setting says so."""
	auto_cancel = cint(get_settings().auto_cancel_on_fee_default)
	now = now_datetime()
	for r in _active_rounds():
		if not r.fee_deadline or now <= get_datetime(r.fee_deadline):
			continue
		for name in frappe.get_all(
			CANDIDATE,
			{
				"admission_round": r.name,
				"status": "Fee Pending",
				"university_fee_status": ["in", ["Pending", "Overdue"]],
			},
			pluck="name",
		):
			frappe.db.savepoint("clat_fee_default")
			try:
				doc = frappe.get_doc(CANDIDATE, name)
				if auto_cancel:
					doc.close("Cancelled", "University Fee not paid by the deadline")
				elif doc.university_fee_status != "Overdue":
					doc.db_set("university_fee_status", "Overdue")
				if not frappe.flags.in_test:
					frappe.db.commit()  # nosemgrep: frappe-manual-commit -- scheduler: keep each candidate's update
			except Exception:
				frappe.db.rollback(save_point="clat_fee_default")
				frappe.log_error(title=f"CLAT fee default: {name}")


def send_class_xii_reminders():
	before = cint(get_settings().xii_reminder_days_before) or 15
	for r in _active_rounds():
		if not r.class_xii_deadline:
			continue
		left = date_diff(getdate(r.class_xii_deadline), getdate(today()))
		# one reminder `before` days ahead and one on the last day
		if left not in (before, 0):
			continue
		for name in frappe.get_all(
			CANDIDATE,
			{
				"admission_round": r.name,
				"class_xii_compliance": "Pending",
				"status": ["in", ["Fee Paid", "Admission Confirmed", "Enrolled"]],
			},
			pluck="name",
		):
			_try_mail(name, "xii_reminder", {"days_left": left})


def _try_mail(name, mail_type, extra=None):
	frappe.db.savepoint("clat_mail")
	try:
		mailer.send_mail(frappe.get_doc(CANDIDATE, name), mail_type, extra)
		if not frappe.flags.in_test:
			frappe.db.commit()  # nosemgrep: frappe-manual-commit -- scheduler: one mail per candidate
	except Exception:
		frappe.db.rollback(save_point="clat_mail")
		frappe.log_error(title=f"CLAT {mail_type} mail: {name}")
