"""Student Portal > Exam Timetable (port of www/student-portal/exam_timetable.py).

End-term and re-exam papers of the student's courses, shown only once the Examinations Office
publishes the plan's timetable (Exam Plan.timetable_published / reexam_timetable_published).
Continuing evaluation (quizzes, projects, deadlines) is on the Assessment Schedule page.
Only the current term's plans are shown (slcm.student_portal.current_term).
"""

import frappe
from frappe.utils import formatdate, getdate, today

from slcm.student_portal.current_term import current_exam_plans, portal_term
from slcm.student_portal.exam_schedule import attendance_status, fmt_time, invigilator, student_room


def build(student: str) -> dict:
	term = portal_term()
	plans = [_plan(plan, courses, student) for plan, courses in current_exam_plans(student, term).items()]
	plans = [p for p in plans if p]
	plans.sort(key=lambda p: (not p["published"], p["exam_name"]))

	now = getdate(today())
	upcoming = sorted(
		(r for p in plans for r in p["rows"] if r["_date"] and r["_date"] >= now),
		key=lambda r: (r["_date"], r["_start"]),
	)
	nxt = upcoming[0] if upcoming else None
	next_exam = (
		{"date": nxt["date"], "course_name": nxt["course_name"], "time": nxt["time"], "room": nxt["room"]} if nxt else None
	)
	for p in plans:
		for r in p["rows"]:
			r.pop("_date")
			r.pop("_start")
	return {"plans": plans, "upcoming_count": len(upcoming), "next_exam": next_exam, "term": term}


def _plan(exam_plan, courses, student):
	ep = frappe.db.get_value(
		"Exam Plan",
		exam_plan,
		["exam_name", "term", "timetable_published", "timetable_show_invigilator",
		 "reexam_timetable_published", "reexam_show_invigilator"],
		as_dict=True,
	)
	if not ep:
		return None

	reexam_courses = frappe.get_all(
		"Re Exam Registration",
		filters={"student": student, "exam_plan": exam_plan, "status": "Registered"},
		pluck="course",
		ignore_permissions=True,
	)
	names = {
		c.name: c
		for c in frappe.get_all(
			"Course",
			filters={"name": ["in", list(set(courses) | set(reexam_courses)) or ["__none__"]]},
			fields=["name", "course_name", "course_code"],
			ignore_permissions=True,
		)
	}
	# Same Detained rule as the Assessment Schedule (marks row, else Attendance Summary); the old page
	# read only the marks row, so the two pages could disagree (audit academic, medium)
	attendance = {}
	if ep.timetable_published:
		for m in frappe.get_all(
			"Student Course Marks",
			filters={"student": student, "exam_plan": exam_plan},
			fields=["course", "attendance_status"],
			order_by="modified desc",
			ignore_permissions=True,
		):
			attendance.setdefault(m.course, attendance_status(m, student, ep.term))

	rows, scheduled = [], set()
	if ep.timetable_published:
		for course, s in _student_rows("Exam Course Schedule", exam_plan, courses, student).items():
			scheduled.add(course)
			rows.append(_row(s, names.get(course), attendance.get(course), ep.timetable_show_invigilator))

	if ep.reexam_timetable_published and reexam_courses:
		for course, s in _student_rows("Exam Reexam Schedule", exam_plan, reexam_courses, student).items():
			rows.append(_row(s, names.get(course), None, ep.reexam_show_invigilator, reexam=True))

	rows.sort(key=lambda r: (r["_date"] or getdate("2999-12-31"), r["_start"]))
	pending = sorted(
		(names[c].course_name or c) if c in names else c for c in courses if c not in scheduled
	) if ep.timetable_published else []

	return {
		"name": exam_plan,
		"exam_name": ep.exam_name or exam_plan,
		"term": ep.term or "",
		"published": bool(ep.timetable_published or (ep.reexam_timetable_published and reexam_courses)),
		"rows": rows,
		"pending": pending,
		"show_invigilator": any(r["invigilator"] for r in rows),
	}


def _student_rows(doctype, exam_plan, courses, student):
	"""{course: the row the student sits in}; a course in several rooms is split by ID Nos. range."""
	by_course = {}
	for s in frappe.get_all(
		doctype,
		filters={"parent": exam_plan, "parenttype": "Exam Plan", "course": ["in", list(courses) or ["__none__"]]},
		fields=["course", "exam_date", "session", "start_time", "end_time", "venue", "hall",
				"paper", "id_from", "id_to", "invigilator", "invigilator_name"],
		order_by="idx asc",
		ignore_permissions=True,
	):
		by_course.setdefault(s.course, []).append(s)
	return {course: student_room(rows, student) for course, rows in by_course.items()}


def _row(s, course, attendance_status, show_invigilator, reexam=False):
	start, end = fmt_time(s.start_time), fmt_time(s.end_time)
	course = course or frappe._dict(name=s.course, course_name=s.course, course_code=s.course)
	date = getdate(s.exam_date) if s.exam_date else None
	return {
		"course": course.name,
		"course_name": (course.course_name or course.name) + (" (Re-exam)" if reexam else ""),
		"course_code": (course.course_code or course.name or "").split("-")[0],
		"paper": s.paper if s.paper and s.paper != course.course_name else "",
		"date": formatdate(date, "EEE, d MMM yyyy") if date else "",
		"session": s.session or "",
		"time": f"{start} – {end}" if start and end else start,  # noqa: RUF001 (en dash for display)
		"room": " | ".join([x for x in [s.venue, s.hall] if x]),
		"invigilator": invigilator(s) if show_invigilator else "",
		"detained": attendance_status == "Detained",
		"is_reexam": reexam,
		"is_past": bool(date and date < getdate(today())),
		"_date": date,
		"_start": str(s.start_time or ""),
	}
