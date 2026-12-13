"""Pending attendance / participation tasks of a faculty member. One definition, used by the
dashboard tiles and Pending Tasks card, the navbar bell and the sidebar's Attendance pill (before,
each used a different rule and showed a different number)."""

import frappe
from frappe.utils import today

from slcm.slcm.utils.class_participation import TASKS, get_session_task_flags


def task_counts(class_names, faculty_name=None):
	"""{task key: number of sessions} over sessions of `class_names` (or combined
	/ faculty-assigned sessions) that have started (see get_session_task_flags).
	Cancelled and Postponed sessions are never pending."""
	counts = dict.fromkeys(TASKS, 0)
	if not class_names and not faculty_name:
		return counts
	from slcm.slcm.doctype.time_table.combined_class import faculty_attendance_sessions

	due = faculty_attendance_sessions(
		faculty_name or "",
		list(class_names or []),
		extra_filters=[
			["session_date", "<=", today()],
			["docstatus", "<", 2],
			["session_status", "not in", ["Cancelled", "Postponed"]],
		],
		fields=["name", "class_schedule", "session_date", "session_start_time", "session_type", "attendance_marked"],
	)
	for keys in get_session_task_flags(due).values():
		for key in keys:
			counts[key] += 1
	return counts
