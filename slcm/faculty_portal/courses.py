"""My Courses: every class the faculty member teaches, with grouped counts (a fixed handful of
queries however many classes), and a class's enrolled students on demand. Replaces
www/faculty-portal/my_classes.py, which ran six queries per class and embedded every class's
student list in the page."""

import frappe
from frappe.utils import formatdate, get_datetime, getdate, now_datetime

from slcm.security.access import safe_external_url
from slcm.slcm.doctype.classes.class_faculty import faculty_class_names, is_class_faculty
from slcm.faculty_portal.identity import fmt_time

NOT_HELD = ("Cancelled", "Postponed")


def my_courses(faculty_name):
	from slcm.api.faculty_portal import _class_label

	classes = frappe.get_all(
		"Classes",
		filters={"name": ["in", faculty_class_names(faculty_name) or [""]]},
		fields=["name", "course", "course_name", "class_type", "section", "group_name", "academic_term",
				"academic_year", "credit", "programme"],
		order_by="academic_year desc, academic_term asc, course_name asc",
		ignore_permissions=True,  # the faculty member's own classes only (filter above)
	)
	years = frappe.get_all("Academic Year", fields=["name", "status", "year_start_date", "year_end_date"],
						   ignore_permissions=True)
	active_years = {y.name for y in years if y.status == "Active"}
	today = getdate()
	current_year = next(
		(y.name for y in sorted(years, key=lambda y: y.year_start_date or today, reverse=True)
		 if y.status == "Active" and y.year_start_date and y.year_end_date and y.year_start_date <= today <= y.year_end_date),
		None,
	)

	names = [c.name for c in classes]
	students = _grouped(
		"""SELECT parent AS k, COUNT(*) AS n FROM `tabClass Enrolled Student`
		   WHERE parenttype = 'Classes' AND status = 'Enrolled' AND parent IN %(names)s GROUP BY parent""",
		names,
	)
	held = _grouped(
		"""SELECT class_name AS k, COUNT(*) AS n, AVG(attendance_percentage) AS avg_pct FROM `tabAttendance Session`
		   WHERE attendance_marked = 1 AND class_name IN %(names)s GROUP BY class_name""",
		names,
		value=lambda r: (r.n, r.avg_pct),
	)
	pending = _grouped(
		"""SELECT class_name AS k, COUNT(*) AS n FROM `tabAttendance Session`
		   WHERE attendance_marked = 0 AND docstatus < 2 AND IFNULL(session_status, '') NOT IN %(not_held)s
		     AND TIMESTAMP(session_date, IFNULL(session_start_time, '00:00:00')) <= %(now)s
		     AND class_name IN %(names)s GROUP BY class_name""",
		names,
	)
	next_sessions = _next_sessions(names)
	programmes = dict(
		frappe.get_all("Programme", filters={"name": ["in", list({c.programme for c in classes if c.programme})]},
					   fields=["name", "program_name"], as_list=True, ignore_permissions=True)
	) if classes else {}
	course_ids = list({c.course for c in classes if c.course})
	course_lms = dict(
		frappe.get_all("Course", filters={"name": ["in", course_ids]},
					   fields=["name", "lms_url"], as_list=True, ignore_permissions=True)
	) if course_ids else {}

	rows = []
	for c in classes:
		sessions, avg = held.get(c.name, (0, None))
		rows.append({
			"name": c.name,
			"course": c.course,
			"label": _class_label(c),
			"course_name": c.course_name or c.course or c.name,
			"academic_term": c.academic_term or "",
			"academic_year": c.academic_year or "",
			"credits": c.credit or 0,
			"programme": programmes.get(c.programme) or c.programme or "",
			"lms_url": safe_external_url(course_lms.get(c.course)),
			"student_count": students.get(c.name, 0),
			"total_sessions": sessions,
			"avg_attendance": round(float(avg), 1) if avg is not None else None,
			"pending_sessions": pending.get(c.name, 0),
			"next_session": next_sessions.get(c.name),
			"status": "Active" if c.academic_year in active_years else "Closed",
		})

	return {
		"classes": rows,
		"years": sorted({r["academic_year"] for r in rows if r["academic_year"]}, reverse=True),
		"terms": sorted({(r["academic_term"], r["academic_year"]) for r in rows if r["academic_term"]}),
		"current_year": current_year if current_year in {r["academic_year"] for r in rows} else "",
		"summary": {
			"courses": len(rows),
			"students": _distinct_students(names),
			"active": sum(1 for r in rows if r["status"] == "Active"),
			"sessions": sum(r["total_sessions"] for r in rows),
		},
	}


def _grouped(sql, names, value=lambda r: r.n):
	if not names:
		return {}
	return {r.k: value(r) for r in frappe.db.sql(
		sql, {"names": tuple(names), "not_held": NOT_HELD, "now": now_datetime()}, as_dict=True)}


def _distinct_students(names):
	if not names:
		return 0
	return frappe.db.sql(
		"""SELECT COUNT(DISTINCT se.student) FROM `tabClass Enrolled Student` ces
		   JOIN `tabStudent Enrollment` se ON se.name = ces.student_enrollment
		   WHERE ces.parenttype = 'Classes' AND ces.status = 'Enrolled' AND ces.parent IN %(names)s""",
		{"names": tuple(names)},
	)[0][0] or 0


def _next_sessions(names):
	"""{class: next session that hasn't ended} (Cancelled / Postponed left out), one query."""
	if not names:
		return {}
	now = now_datetime()
	rows = frappe.db.sql(
		"""SELECT class_name, session_date, session_start_time, session_end_time, room
		   FROM `tabAttendance Session`
		   WHERE class_name IN %(names)s AND docstatus < 2 AND IFNULL(session_status, '') NOT IN %(not_held)s
		     AND session_date >= %(today)s
		   ORDER BY session_date ASC, session_start_time ASC""",
		{"names": tuple(names), "not_held": NOT_HELD, "today": now.date()},
		as_dict=True,
	)
	out = {}
	for s in rows:
		if s.class_name in out:
			continue
		end = s.session_end_time or s.session_start_time
		if s.session_date == now.date() and end is not None:
			if get_datetime(f"{s.session_date} {end}") < now:
				continue  # already over today
		out[s.class_name] = {
			"date": str(s.session_date),
			"date_fmt": formatdate(s.session_date, "dd MMM"),
			"from_time": fmt_time(s.session_start_time),
			"to_time": fmt_time(s.session_end_time),
			"room": s.room or "",
		}
	return out


def class_students(faculty_name, class_name):
	"""Enrolled students of one of the faculty member's classes."""
	if not is_class_faculty(class_name, str(faculty_name or "")):
		frappe.throw(frappe._("You are not the faculty of this class."), frappe.PermissionError)
	rows = frappe.db.sql(
		"""SELECT DISTINCT se.student AS student_id, se.student_name, sm.registration_id
		   FROM `tabClass Enrolled Student` ces
		   JOIN `tabStudent Enrollment` se ON se.name = ces.student_enrollment
		   LEFT JOIN `tabStudent Master` sm ON sm.name = se.student
		   WHERE ces.parenttype = 'Classes' AND ces.parent = %s AND ces.status = 'Enrolled'
		   ORDER BY se.student_name""",
		class_name,
		as_dict=True,
	)
	return [
		{"id": r.student_id, "reg_id": r.registration_id or r.student_id or "", "name": r.student_name or r.student_id or ""}
		for r in rows
	]
