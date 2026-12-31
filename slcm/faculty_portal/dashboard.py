"""Faculty Portal dashboard data (slcm.api.faculty_portal.get_dashboard).

Everything is limited to the faculty member's own classes (Classes.faculty, Active academic
years). Pending attendance comes from slcm.faculty_portal.tasks.task_counts, the same count as the
navbar bell, the sidebar pill and the "Attendance Tasks" drill-down.
"""

import frappe
from frappe.utils import add_days, formatdate, getdate, today

from slcm.faculty_portal.tasks import task_counts
from slcm.faculty_portal.identity import fmt_time


def session_venue_map(sessions):
	"""{session: venue}: the session's room, else its Time Table's venue."""
	tt_names = list({s.class_schedule for s in sessions if s.class_schedule and not s.room})
	tt_venue = {}
	if tt_names:
		tt_venue = dict(
			frappe.get_all("Time Table", filters={"name": ("in", tt_names)}, fields=["name", "venue"], as_list=True, ignore_permissions=True)
		)
	return {s.name: s.room or tt_venue.get(s.class_schedule) or "" for s in sessions}


def distinct_student_count(class_names):
	if not class_names:
		return 0
	res = frappe.db.sql(
		"""SELECT COUNT(DISTINCT se.student) AS cnt
		   FROM `tabClass Enrolled Student` ces
		   JOIN `tabStudent Enrollment` se ON se.name = ces.student_enrollment
		   WHERE ces.parenttype = 'Classes' AND ces.parent IN %(classes)s AND ces.status = 'Enrolled'""",
		{"classes": tuple(class_names)},
		as_dict=True,
	)
	return (res[0].cnt or 0) if res else 0


def _ordinal_label(d):
	suffix = "th" if 11 <= d.day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
	return f"{d.day}{suffix} {d.strftime('%B')}"


def _session_rows(sessions, labels, comb_map=None):
	from slcm.slcm.doctype.time_table.combined_class import combined_session_label

	venues = session_venue_map(sessions)
	comb_map = comb_map or {}
	rows = []
	for s in sessions:
		status = s.session_status or "Scheduled"
		comb_label = combined_session_label(comb_map.get(s.name)) if s.name in comb_map else ""
		rows.append(
			{
				"name": s.name,
				"class_name": s.class_name,
				"course_name": comb_label or labels.get(s.class_name) or s.class_name or s.name,
				"date": str(s.session_date),
				"date_label": formatdate(s.session_date, "dd MMM"),
				"from_time": fmt_time(s.session_start_time),
				"to_time": fmt_time(s.session_end_time),
				"venue": venues.get(s.name) or "",
				"total_students": s.total_students or 0,
				"status": status,
				"cancelled": status in ("Cancelled", "Postponed"),
				"attendance_marked": bool(s.attendance_marked),
			}
		)
	return rows


def build_dashboard(faculty_name):
	from slcm.api.faculty_portal import _class_label, _get_faculty_classes

	now = today()
	classes = _get_faculty_classes(
		faculty_name,
		fields=["name", "course", "course_name", "class_type", "section", "group_name", "academic_term", "academic_year", "credit"],
	)
	labels = {c.name: _class_label(c) for c in classes}
	co_names = list(labels)

	from slcm.slcm.doctype.time_table.combined_class import (
		combined_classes_by_parent,
		faculty_attendance_sessions,
	)

	fields = [
		"name", "class_name", "session_date", "session_start_time", "session_end_time", "room",
		"class_schedule", "session_status", "total_students", "attendance_marked",
	]
	todays, upcoming = [], []
	if co_names or faculty_name:
		todays = faculty_attendance_sessions(
			faculty_name,
			co_names,
			extra_filters=[["session_date", "=", now], ["docstatus", "<", 2]],
			fields=fields,
			order_by="session_start_time asc",
		)
		upcoming = faculty_attendance_sessions(
			faculty_name,
			co_names,
			extra_filters=[
				["session_date", ">", now],
				["session_date", "<=", add_days(now, 7)],
				["docstatus", "<", 2],
			],
			fields=fields,
			order_by="session_date asc, session_start_time asc",
			limit=8,
		)

	comb_map = combined_classes_by_parent("Attendance Session", [s.name for s in todays + upcoming if not s.class_name])
	tasks = task_counts(co_names, faculty_name=faculty_name)
	emails = frappe.db.get_value("Faculty", faculty_name, ["official_email_id", "email"], as_dict=True) or {}
	official = (emails.get("official_email_id") or "").strip()
	personal = (emails.get("email") or "").strip()
	return {
		# Google Calendar sync: the addresses sync_faculty_calendar accepts
		"sync_emails": {"official": official, "personal": personal if personal != official else ""},
		"today": now,
		"today_label": _ordinal_label(getdate(now)),
		"todays_sessions": _session_rows(todays, labels, comb_map),
		"upcoming_sessions": _session_rows(upcoming, labels, comb_map),
		"kpis": {
			"courses": len(co_names),
			"students": distinct_student_count(co_names),
			"attendance_tasks": tasks["course_att"],
		},
		"task_counts": tasks,
	}
