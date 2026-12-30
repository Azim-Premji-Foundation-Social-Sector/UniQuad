"""Store class durations as decimal hours, and fix the attendance hours built from them.

Time Table saved its duration as hours + minutes / 100: a 50-minute class became 0.50 h and
a 1 h 30 min class 1.30 h. Attendance Sessions and the students' Student Attendance hours
copied that value, and Attendance Summary added it up as decimal hours, so attended hours,
class hours and percentages were wrong.

This patch recomputes the durations from the stored from/to times (safe to run again: it
only touches rows whose value differs), corrects the hours of Student Attendance rows that
had copied their session's duration, then recalculates the summaries of the classes touched.
"""

import frappe


def execute():
	classes = set()
	classes |= _fix_time_tables()
	classes |= _fix_sessions_and_attendance()
	_recalculate(classes)


def _fix_time_tables():
	# Decimal hours between the TIME columns, rounded like the Float(precision 2) field
	rows = frappe.db.sql(
		"""SELECT name, class_name FROM `tabTime Table`
		WHERE from_time IS NOT NULL AND to_time IS NOT NULL AND to_time > from_time
		AND COALESCE(duration_hours, 0) != ROUND(TIME_TO_SEC(TIMEDIFF(to_time, from_time)) / 3600, 2)""",
		as_dict=True,
	)
	if not rows:
		return set()
	names = [r.name for r in rows]
	frappe.db.sql(
		"""UPDATE `tabTime Table`
		SET duration_hours = ROUND(TIME_TO_SEC(TIMEDIFF(to_time, from_time)) / 3600, 2)
		WHERE name IN %(names)s""",
		{"names": names},
	)
	return {r.class_name for r in rows if r.class_name} | _combined_classes("Time Table", names)


def _fix_sessions_and_attendance():
	rows = frappe.db.sql(
		"""SELECT s.name, s.class_name FROM `tabAttendance Session` s
		WHERE s.session_start_time IS NOT NULL AND s.session_end_time IS NOT NULL
		AND s.session_end_time > s.session_start_time
		AND COALESCE(s.duration_hours, 0) != ROUND(TIME_TO_SEC(TIMEDIFF(s.session_end_time, s.session_start_time)) / 3600, 2)""",
		as_dict=True,
	)
	if not rows:
		return set()
	names = [r.name for r in rows]

	# Student Attendance first, while the session still holds the old value: only rows that had
	# copied it (hours_counted = the session's duration) are corrected. Absent rows (0 hours)
	# and hours someone set by hand stay as they are.
	att_classes = frappe.db.sql(
		"""SELECT DISTINCT sa.class_name FROM `tabStudent Attendance` sa
		JOIN `tabAttendance Session` s ON s.name = sa.attendance_session
		WHERE s.name IN %(names)s AND sa.hours_counted > 0 AND sa.hours_counted = s.duration_hours""",
		{"names": names},
		pluck=True,
	)
	frappe.db.sql(
		"""UPDATE `tabStudent Attendance` sa
		JOIN `tabAttendance Session` s ON s.name = sa.attendance_session
		SET sa.hours_counted = ROUND(TIME_TO_SEC(TIMEDIFF(s.session_end_time, s.session_start_time)) / 3600, 2)
		WHERE s.name IN %(names)s AND sa.hours_counted > 0 AND sa.hours_counted = s.duration_hours""",
		{"names": names},
	)
	frappe.db.sql(
		"""UPDATE `tabAttendance Session` s
		SET s.duration_hours = ROUND(TIME_TO_SEC(TIMEDIFF(s.session_end_time, s.session_start_time)) / 3600, 2)
		WHERE s.name IN %(names)s""",
		{"names": names},
	)
	return (
		{r.class_name for r in rows if r.class_name}
		| {c for c in att_classes if c}
		| _combined_classes("Attendance Session", names)
	)


def _combined_classes(parenttype, parents):
	if not parents or not frappe.db.table_exists("Time Table Combined Class"):
		return set()
	return set(
		frappe.get_all(
			"Time Table Combined Class",
			filters={"parenttype": parenttype, "parent": ["in", parents]},
			pluck="class_name",
		)
	) - {None, ""}


def _recalculate(classes):
	if not classes:
		return
	from slcm.slcm.utils.attendance_calculator import calculate_student_attendance

	summaries = frappe.get_all(
		"Attendance Summary",
		filters={"class_name": ["in", sorted(classes)]},
		fields=["student", "class_name"],
	)
	for s in summaries:
		try:
			calculate_student_attendance(s.student, s.class_name)
		except Exception:
			frappe.log_error(
				frappe.get_traceback(), f"Decimal duration patch: summary {s.student} / {s.class_name}"
			)
