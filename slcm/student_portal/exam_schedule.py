"""Student Portal > Assessment Schedule (port of www/student-portal/exam_schedule.py).

The exam plans the student may see (slcm.slcm.utils.exam_schedule.get_visible_exam_plans), each
course with its attendance status and its continuing-evaluation items (Exam Assessment Schedule:
assessment date, submission deadlines). Assessments whose term has no Exam Plan card get a card
of their own. Exam dates and re-exam papers live on the Exam Timetable page. Only the current
term is shown (slcm.student_portal.current_term).

Also holds the small helpers the Exam Timetable page shares (time format, invigilator, room).
"""

import frappe
from frappe.utils import format_datetime, formatdate, get_datetime, now_datetime

from slcm.student_portal.current_term import current_exam_plans, portal_term


def build(student: str) -> dict:
	term = portal_term()
	visible = current_exam_plans(student, term)
	plan_names = list(visible)

	marks_map = {}
	for row in frappe.get_all(
		"Student Course Marks",
		filters={"student": student, "exam_plan": ["in", plan_names or ["__none__"]]},
		fields=["name", "exam_plan", "course", "attendance_status", "enrollment_status"],
		order_by="modified desc",
		ignore_permissions=True,
	):
		marks_map.setdefault((row.exam_plan, row.course), row)  # newest first

	published_map = {
		row.exam_plan: row
		for row in frappe.get_all(
			"Student Result Publish",
			filters={"student": student},
			fields=["exam_plan", "is_published", "published_on"],
			ignore_permissions=True,
		)
	}
	plan_info = {
		p.name: p
		for p in frappe.get_all(
			"Exam Plan",
			filters={"name": ["in", plan_names or ["__none__"]]},
			fields=["name", "exam_name", "term", "status"],
			ignore_permissions=True,
		)
	}
	course_info = _courses({c for cs in visible.values() for c in cs})

	plans = []
	for exam_plan, plan_courses in visible.items():
		ep = plan_info.get(exam_plan) or frappe._dict()
		pub = published_map.get(exam_plan)
		courses = []
		for course in plan_courses:
			c = course_info.get(course) or frappe._dict()
			row = marks_map.get((exam_plan, course))
			courses.append(_course_entry(course, c, attendance=attendance_status(row, student, ep.term) if row else ""))
		plans.append({
			"name": exam_plan,
			"exam_name": ep.exam_name or exam_plan,
			"term": ep.term or "",
			"status": ep.status or "Active",
			"is_published": bool(pub and pub.is_published),
			"published_on": str(pub.published_on) if pub and pub.published_on else "",
			"courses": courses,
		})

	_attach_assessments(plans, student, term)

	# Published first, then by name
	plans.sort(key=lambda p: (not p["is_published"], p["exam_name"]))

	upcoming, next_date, next_course = 0, None, ""
	for plan in plans:
		plan["courses"].sort(key=lambda c: c["course_name"])
		plan["course_count"] = len(plan["courses"])
		for course in plan["courses"]:
			for a in course["assessments"]:
				nxt = a.pop("_next_date")
				if not nxt:
					continue
				upcoming += 1
				if next_date is None or nxt.date() < next_date:
					next_date = nxt.date()
					next_course = f"{course['course_name']} · {a['label']}"

	return {
		"plans": plans,
		"upcoming_count": upcoming,
		"next_date": formatdate(next_date, "d MMM yyyy") if next_date else "",
		"next_course": next_course,
		"term": term,
	}


def _courses(names) -> dict:
	names = [n for n in names if n]
	if not names:
		return {}
	return {
		c.name: c
		for c in frappe.get_all(
			"Course", filters={"name": ["in", names]}, fields=["name", "course_name", "course_code"], ignore_permissions=True
		)
	}


def _course_entry(course, info, attendance="", fallback_name=None):
	return {
		"course": course,
		# Course codes carry a "-<section>" suffix in some records: show the code only
		"course_code": (info.get("course_code") or course or "").split("-")[0],
		"course_name": info.get("course_name") or fallback_name or course,
		"attendance_status": attendance,
		"assessments": [],
		"next_assessment": None,
	}


def _attach_assessments(plans, student, term):
	"""Exam Assessment Schedule rows (assessment date + submission deadlines) for the courses the
	student is studying (Ongoing), matched on course + term + the programme of the student's Class
	(falling back to the enrolment's programme), so every section of the course sees the schedule."""
	rows = frappe.db.sql(
		"""
		SELECT DISTINCT eas.term, item.course, item.course_name,
		       item.assessment_label, item.assessment_date,
		       item.first_submission_deadline, item.second_submission_deadline, item.remarks,
		       item.marks_text, item.date_text, item.idx
		FROM `tabExam Assessment Schedule Item` item
		JOIN `tabExam Assessment Schedule` eas ON eas.name = item.parent
		JOIN `tabStudent Enrollment Course` sec
		  ON sec.course = item.course
		 AND sec.academic_term = eas.term
		 AND sec.parenttype = 'Student Enrollment'
		JOIN `tabStudent Enrollment` se ON se.name = sec.parent
		LEFT JOIN `tabClasses` cl ON cl.name = sec.class_name
		WHERE item.parenttype = 'Exam Assessment Schedule'
		  AND eas.status = 'Active'
		  AND eas.term = %(term)s
		  AND se.student = %(student)s
		  AND se.status != 'Dropped'
		  AND sec.status = 'Ongoing'
		  AND COALESCE(NULLIF(cl.programme, ''), se.program) = eas.programme
		ORDER BY item.course_name,
		         COALESCE(item.assessment_date, item.first_submission_deadline) IS NULL,
		         COALESCE(item.assessment_date, item.first_submission_deadline),
		         item.idx
		""",
		{"student": student, "term": term},
		as_dict=True,
	)
	if not rows:
		return

	now = now_datetime()
	course_info = _courses({r.course for r in rows})
	plans_by_term = {}
	for plan in plans:
		plans_by_term.setdefault(plan["term"], plan)

	for r in rows:
		plan = plans_by_term.get(r.term)
		if not plan:
			plan = {
				"name": f"assessments-{r.term}",
				"exam_name": "Assessments",
				"term": r.term,
				"status": "Active",
				"is_published": False,
				"published_on": "",
				"courses": [],
			}
			plans.append(plan)
			plans_by_term[r.term] = plan

		course = next((c for c in plan["courses"] if c["course"] == r.course), None)
		if not course:
			course = _course_entry(r.course, course_info.get(r.course) or {}, fallback_name=r.course_name)
			plan["courses"].append(course)
		course["assessments"].append(_assessment_entry(r, now))

	for plan in plans:
		for course in plan["courses"]:
			upcoming = [a for a in course["assessments"] if a["_next_date"]]
			if upcoming:
				nxt = min(upcoming, key=lambda a: a["_next_date"])
				course["next_assessment"] = {"date": _fmt_dt(nxt["_next_date"]), "label": nxt["label"]}


def _assessment_entry(r, now):
	start = get_datetime(r.assessment_date) if r.assessment_date else None
	first = get_datetime(r.first_submission_deadline) if r.first_submission_deadline else None
	second = get_datetime(r.second_submission_deadline) if r.second_submission_deadline else None

	if first and now <= first:
		if (first - now).days < 3:
			status, tone = "Due Soon", "due"
		elif start and now < start:
			status, tone = "Upcoming", "upcoming"
		else:
			status, tone = "Open", "open"
	elif second and now <= second:
		status, tone = "2nd Submission Open", "due"
	elif first or second:
		status, tone = "Closed", "closed"
	elif start:
		status, tone = ("Upcoming", "upcoming") if now < start else ("Completed", "closed")
	else:
		status, tone = "To be announced", "tba"

	future = [d for d in (start, first, second) if d and d >= now]
	return {
		"label": r.assessment_label,
		# as the office wrote it on the schedule (8th Sept 2026, Rolling submission…)
		"assessment_date": r.get("date_text") or _fmt_dt(start),
		"first_deadline": _fmt_dt(first),
		"second_deadline": _fmt_dt(second),
		"remarks": " · ".join([x for x in [r.get("marks_text"), r.remarks] if x]),
		"status": status,
		"tone": tone,
		"_next_date": min(future) if future else None,
	}


def attendance_status(row, student, term):
	"""Attendance status of a marks row; when blank, judged from the Attendance Summary of the
	course + term (also used by the Exam Timetable, so both pages agree on "Detained")."""
	if row.attendance_status:
		return row.attendance_status
	# Attendance Summary is per student per class: read it by course + the plan's term
	filters = {"student": student, "course": row.course}
	if term:
		filters["academic_term"] = term
	summary = frappe.db.get_value(
		"Attendance Summary",
		filters,
		["attendance_percentage", "eligible_for_exam", "minimum_required_percentage", "total_class_hours"],
		as_dict=True,
		order_by="modified desc",
	)
	# no sessions held yet: nothing to judge (same rule as the desk's eligibility check)
	if not summary or not float(summary.total_class_hours or 0):
		return ""
	if summary.eligible_for_exam:
		return "Present"
	minimum = float(summary.minimum_required_percentage or 75)
	return "Detained" if float(summary.attendance_percentage or 0) < minimum else "Present"


# ── Shared with the Exam Timetable page ─────────────────────────────────────


def _fmt_dt(dt):
	return format_datetime(dt, "d MMM yyyy, h:mm a") if dt else ""


def fmt_time(t):
	"""timedelta / "HH:MM[:SS]" → "9:30 AM"."""
	if t is None or t == "":
		return ""
	if hasattr(t, "seconds"):
		h, rem = divmod(int(t.seconds), 3600)
		m = rem // 60
	elif isinstance(t, str):
		parts = t.split(":")
		h = int(parts[0])
		m = int(parts[1]) if len(parts) > 1 else 0
	else:
		return str(t)
	return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def invigilator(row):
	"""Invigilator as typed on the sheet, else the linked Faculty's name."""
	if row.get("invigilator_name"):
		return row.invigilator_name
	if row.get("invigilator"):
		from slcm.slcm.utils.exam_timetable import _faculty_label

		return _faculty_label(row.invigilator)
	return ""


def student_room(rows, student):
	"""The course's timetable row the student sits in (rows split by ID Nos. range)."""
	if len(rows) == 1:
		return rows[0]
	from slcm.slcm.utils.exam_timetable import split_by_id_range

	sid = frappe.db.get_value("Student Master", student, "registration_id") or ""
	for row, got in zip(rows, split_by_id_range(rows, {student: sid}), strict=True):
		if student in got:
			return row
	return rows[0]
