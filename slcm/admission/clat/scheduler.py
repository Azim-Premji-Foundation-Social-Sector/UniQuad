# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Daily CLAT jobs (hooks.py, 10:00): fee reminders, fee default, Class XII marksheet reminders and
the stage reminders set up in CLAT Admission Settings; reminders with a "Send at" time run every
15 minutes (send_timed_stage_reminders)."""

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
	for job in (
		send_fee_reminders,
		handle_fee_default,
		send_class_xii_reminders,
		send_stage_reminders,
		delete_expired_sessions,
	):
		try:
			job()
		except Exception:
			frappe.log_error(title=f"CLAT daily job failed: {job.__name__}")


def delete_expired_sessions():
	from slcm.admission.clat import portal  # the portal module imports a lot: load it only here

	portal.delete_expired_sessions()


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


# deadline of a reminder rule -> (where it is: "round" / "candidate", field)
DEADLINE_FIELDS = {
	"Form deadline": ("round", "form_deadline"),
	"Correction deadline": ("candidate", "correction_deadline"),
	"Interview date": ("candidate", "interview_date"),
	"Consortium confirmation fee deadline": ("round", "confirmation_fee_deadline"),
	"University Fee deadline": ("round", "fee_deadline"),
	"Reporting Day": ("round", "reporting_date"),
	"Class XII deadline": ("round", "class_xii_deadline"),
}
LOG = "CLAT Reminder Log"


def _days(raw) -> set[int]:
	return {cint(x) for x in str(raw or "").replace(";", ",").split(",") if x.strip().lstrip("-").isdigit()}


def _send_at(day, rule):
	"""When a timed rule's reminder may go out on `day` (None: an untimed rule, the daily run)."""
	if not rule.send_time:
		return None
	return get_datetime(f"{getdate(day)} {rule.send_time}")


def due_stage_reminders(on=None, timed: bool = False, now=None) -> list[tuple]:
	"""(candidate, rule, days, key) for every stage reminder due on `on` (default today) and not
	sent yet. A key is one candidate + rule + day count + the date counted from, so a candidate
	gets each reminder once, and again only if they reach the stage anew or the deadline moves.
	timed=False: the rules without a "Send at" time (daily run); timed=True: the rules with one,
	due once their time of day has passed (`now`, default the current time)."""
	now = get_datetime(now or now_datetime())
	on = getdate(on or now)
	rules = [
		r
		for r in (get_settings().reminder_rules or [])
		if cint(r.enabled) and r.email_template and bool(r.send_time) == bool(timed)
	]
	if not rules:
		return []
	rounds = {
		r.name: r
		for r in frappe.get_all(
			ROUND,
			filters={"status": "Active"},
			fields=["name", *[f for w, f in DEADLINE_FIELDS.values() if w == "round"]],
		)
	}
	if not rounds:
		return []
	due = []
	for rule in rules:
		days = _days(rule.days)
		if not days:
			continue
		filters = {"admission_round": ["in", list(rounds)], "status": rule.stage}
		if rule.programme_level:
			filters["programme_level"] = rule.programme_level
		fields = [
			"name",
			"admission_round",
			"stage_since",
			"modified",
			"correction_deadline",
			"interview_date",
		]
		for c in frappe.get_all(CANDIDATE, filters=filters, fields=fields):
			if rule.timing == "Days after reaching the stage":
				since = get_datetime(c.stage_since or c.modified)
				start = getdate(since)
				n = date_diff(on, start)
				anchor = start
				send_at = _send_at(on, rule)
				# timed: not before the time of day, and only for candidates already in the stage then
				# (form sent at 22:00 does not get the 20:00 reminder late)
				if send_at and (now < send_at or since > send_at):
					continue
			else:
				where, field = DEADLINE_FIELDS.get(rule.deadline, (None, None))
				if not field:
					continue
				value = (rounds[c.admission_round] if where == "round" else c).get(field)
				if not value:
					continue
				anchor = getdate(value)
				n = date_diff(anchor, on)
				send_at = _send_at(on, rule)
				if send_at and now < send_at:
					continue
			if n in days:
				key = f"{c.name}|{rule.name}|{n}|{anchor}"
				due.append((c.name, rule, n, key))
	sent = (
		set(
			frappe.get_all(LOG, filters={"reminder_key": ["in", [k for *_x, k in due]]}, pluck="reminder_key")
		)
		if due
		else set()
	)
	return [d for d in due if d[3] not in sent]


def send_timed_stage_reminders():
	"""Every 15 minutes (hooks.py): the stage reminders with a "Send at" time, e.g. the evening
	reminder to candidates who have not filled the form on the day the login mail went out."""
	try:
		send_stage_reminders(timed=True)
	except Exception:
		frappe.log_error(title="CLAT timed stage reminders failed")


def send_stage_reminders(timed: bool = False, now=None):
	for name, rule, n, key in due_stage_reminders(timed=timed, now=now):
		frappe.db.savepoint("clat_stage_reminder")
		try:
			doc = frappe.get_doc(CANDIDATE, name)
			mailer.send_template_mail(doc, rule.email_template, {"days_left": n, "days": n})
			frappe.get_doc(
				{
					"doctype": LOG,
					"candidate": name,
					"stage": rule.stage,
					"email_template": rule.email_template,
					"days": n,
					"sent_on": now_datetime(),
					"reminder_key": key,
				}
			).insert(ignore_permissions=True)  # system job: the log of what was sent
			if not frappe.flags.in_test:
				frappe.db.commit()  # nosemgrep: frappe-manual-commit -- scheduler: one mail per candidate
		except Exception:
			frappe.db.rollback(save_point="clat_stage_reminder")
			frappe.log_error(title=f"CLAT stage reminder: {name}")
