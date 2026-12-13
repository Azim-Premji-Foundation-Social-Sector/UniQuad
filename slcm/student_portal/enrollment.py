"""Enrollment page of the Student Portal app (old www/student-portal/enrollment.py).

The active enrollment (programme, year, academic year, adviser, credit split), its current-year
courses with attendance and exam eligibility, dropped courses, and the history: one entry per
Academic Log year with that year's courses. Same rules as the Jinja page; the per-course
Attendance Summary lookups are batched.
"""

import frappe
from frappe.utils import cint, flt, getdate, nowdate

from slcm.slcm.doctype.classes.class_faculty import with_class_faculty
from slcm.slcm.doctype.student_enrollment.student_enrollment import get_current_logs, get_log


def build(student: str) -> dict:
	enrollments = frappe.get_all(
		"Student Enrollment",
		filters={"student": student},
		fields=["name", "batch", "program", "status", "faculty_advisor", "enrollment_date", "creation"],
		order_by="creation desc",
		ignore_permissions=True,  # the student's own enrollments
	)
	logs = get_current_logs([e.name for e in enrollments])
	today = getdate(nowdate())
	active = None
	for e in enrollments:
		log = logs.get(e.name)
		e.academic_year = log.academic_year if log else None
		e.year_no = log.year_no if log else None
		e.is_active = e.status == "Enrolled"
		# A Pending enrollment, or one dated in the future
		e.is_upcoming = e.status == "Pending" or bool(
			e.status == "Enrolled" and e.enrollment_date and getdate(e.enrollment_date) > today
		)
		if e.is_active and not active:
			active = e

	hist_rows = _course_rows([e.name for e in enrollments])
	course_map = _course_map({r.course for r in hist_rows if r.course})
	advisers = _faculty_names({e.faculty_advisor for e in enrollments if e.faculty_advisor})
	for e in enrollments:
		e.faculty_advisor_name = advisers.get(str(e.faculty_advisor)) or e.faculty_advisor or ""

	history = _history(enrollments, hist_rows, course_map)
	current, dropped = _active_courses(student, active, hist_rows, course_map) if active else ([], [])
	total = sum(c["credits"] for c in current)
	core = sum(c["credits"] for c in current if c["course_type"] == "Core")
	elective = sum(c["credits"] for c in current if c["course_type"] == "Elective")

	return {
		"active": _active_view(active) if active else None,
		"courses": current,
		"dropped": dropped,
		"credits": {
			"total": total,
			"core": core,
			"elective": elective,
			"other": max(0, total - core - elective),
		},
		"history": history,
	}


def _active_view(e):
	return {
		"name": e.name,
		"program": e.program or "",
		"batch": e.batch or "",
		"status": e.status or "",
		"year_no": e.year_no or "",
		"academic_year": e.academic_year or "",
		"enrollment_date": str(e.enrollment_date or ""),
		"faculty_advisor_name": e.faculty_advisor_name,
	}


# ── Course rows ──────────────────────────────────────────────────────────────


def _course_rows(enrollment_names):
	"""Course rows of every enrollment; a row that only links a Class gets its course, name and
	credits from the Class."""
	if not enrollment_names:
		return []
	rows = frappe.get_all(
		"Student Enrollment Course",
		filters={"parent": ["in", enrollment_names], "parenttype": "Student Enrollment"},
		fields=[
			"parent",
			"course",
			"class_name",
			"course_type",
			"credits",
			"status",
			"grade",
			"idx",
			"academic_year",
			"academic_term",
			"year_no",
			"faculty",
		],
		order_by="idx asc",
		ignore_permissions=True,
	)
	cls_ids = list({r.class_name for r in rows if r.class_name and not r.course})
	cls_map = {}
	if cls_ids:
		cls_map = {
			o.name: o
			for o in frappe.get_all(
				"Classes",
				filters={"name": ["in", cls_ids]},
				fields=["name", "course_name", "course", "credit"],
				ignore_permissions=True,
			)
		}
	for r in rows:
		o = cls_map.get(r.class_name) if not r.course else None
		if o:
			r.course = o.course or None
			r.class_course_name = o.course_name
			r.class_credits = o.credit
	return rows


def _course_map(course_ids):
	if not course_ids:
		return {}
	return {
		c.name: c
		for c in frappe.get_all(
			"Course",
			filters={"name": ["in", list(course_ids)]},
			fields=["name", "course_name", "course_code", "credit_value"],
			ignore_permissions=True,
		)
	}


def _faculty_names(ids):
	ids = [str(i) for i in ids if i]
	if not ids:
		return {}
	return {
		str(f.name): " ".join(x for x in (f.first_name, f.last_name) if x) or str(f.name)
		for f in frappe.get_all(
			"Faculty",
			filters={"name": ["in", ids]},
			fields=["name", "first_name", "last_name"],
			ignore_permissions=True,
		)
	}


# ── History ──────────────────────────────────────────────────────────────────


def _history(enrollments, hist_rows, course_map):
	"""One entry per Academic Log year (academic year + year of study), newest first."""
	by_year = {}
	for r in hist_rows:
		if not (r.course or r.class_name):
			continue  # blank child row
		c = course_map.get(r.course) or frappe._dict()
		by_year.setdefault((r.parent, r.academic_year or "", cint(r.year_no)), []).append(
			{
				"course_code": c.course_code or r.course or "",
				"course_name": r.get("class_course_name") or c.course_name or r.course or r.class_name,
				"course_type": r.course_type or "Core",
				"credits": r.credits or r.get("class_credits") or c.credit_value or 0,
				"status": r.status or "Ongoing",
				"grade": r.grade or "",
			}
		)

	history = []
	for e in enrollments:
		years = {}
		for row in get_log(e.name):
			years.setdefault((row.academic_year or "", cint(row.year_no)), []).append(row)
		if not years:
			years[(e.academic_year or "", cint(e.year_no))] = []
		current_key = (e.academic_year or "", cint(e.year_no))
		first_key = next(iter(years))
		for key, rows in reversed(list(years.items())):
			statuses = [r.status for r in rows]
			if "Ongoing" in statuses:
				year_status = "Ongoing"
			elif statuses and all(s == "Completed" for s in statuses):
				year_status = "Completed"
			else:
				year_status = statuses[-1] if statuses else e.status
			courses = by_year.get((e.name, *key), [])
			if key == current_key and key != ("", 0):
				# Course rows without a year belong to the current one
				courses = courses + by_year.get((e.name, "", 0), [])
			history.append(
				{
					"key": f"{e.name}:{key[0]}:{key[1]}",
					"name": e.name,
					"program": e.program or "",
					"academic_year": key[0] or "",
					"year_no": key[1] or None,
					"status": year_status or "",
					"is_current": bool(e.is_active and key == current_key),
					"is_upcoming": year_status == "Upcoming" or (key == current_key and e.is_upcoming),
					"enrollment_date": str(e.enrollment_date or "") if key == first_key else "",
					"faculty_advisor_name": e.faculty_advisor_name,
					"courses": courses,
					"total_credits": sum(
						c["credits"] for c in courses if c["status"] not in ("Dropped", "Withdrawn")
					),
				}
			)
	return history


# ── Current year's courses ───────────────────────────────────────────────────


def _active_courses(student, active, hist_rows, course_map):
	"""The active enrollment's current-year courses (the table holds every year's), with faculty,
	attendance % and exam eligibility. Dropped ones separately."""
	current_ay = active.academic_year
	rows = [
		r
		for r in hist_rows
		if r.parent == active.name
		and (not current_ay or not r.academic_year or r.academic_year == current_ay)
	]
	co_names = [r.class_name for r in rows if r.class_name]
	co_map = {}
	if co_names:
		co_map = {
			co.name: co
			for co in with_class_faculty(
				frappe.get_all(
					"Classes",
					filters={"name": ["in", co_names]},
					fields=["name", "course_name", "faculty_name", "credit", "academic_term"],
					ignore_permissions=True,
				)
			)
		}
	fac_ids = {co.faculty for co in co_map.values() if co.faculty} | {r.faculty for r in rows if r.faculty}
	fac_names = _faculty_names(fac_ids)
	att = {}
	if co_names:
		for a in frappe.get_all(
			"Attendance Summary",
			filters={"student": student, "class_name": ["in", co_names]},
			fields=[
				"class_name",
				"attendance_percentage",
				"minimum_required_percentage",
				"eligible_for_exam",
			],
			ignore_permissions=True,  # the student's own summaries
		):
			att.setdefault(a.class_name, a)

	current, dropped = [], []
	for r in rows:
		co = co_map.get(r.class_name) or frappe._dict()
		if co.faculty:
			faculty = co.faculty_name or fac_names.get(str(co.faculty)) or co.faculty
		elif r.faculty:
			faculty = fac_names.get(str(r.faculty)) or r.faculty
		else:
			faculty = ""
		a = att.get(r.class_name) if r.class_name else None
		c = course_map.get(r.course) or frappe._dict()
		entry = {
			"course": r.course or "",
			"course_code": c.course_code or r.course or "",
			"class_name": r.class_name or "",
			"course_name": co.course_name or c.course_name or r.course or "—",
			"course_type": r.course_type or "Core",
			"course_status": r.status or "Ongoing",
			"credits": co.credit or r.credits or 0,
			"faculty": faculty,
			"term": co.academic_term or r.academic_term or "",
			# None = no attendance recorded yet (not the same as 0%)
			"attendance_pct": round(flt(a.attendance_percentage), 1) if a else None,
			"minimum": flt(a.minimum_required_percentage) if a else 0,
			"eligible": bool(a.eligible_for_exam) if a else None,
		}
		(dropped if r.status == "Dropped" else current).append(entry)
	current.sort(key=lambda c: (c["course_type"] != "Core", c["course_name"]))
	return current, dropped
