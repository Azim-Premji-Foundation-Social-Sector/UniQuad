"""Student Portal > Grades (port of www/student-portal/results.py).

Only exam plans whose Student Result Publish row for this student is published (is_published = 1)
are shown; within one, every Student Course Marks row of the student (no status filter). The plan's
Publish Result Setting decides whether totals and SGPA show, hides SGPA / Term % when the student
failed a course (hide_sgpa_for_failed), and limits the marks components shown (publish_components).

Improvement exam: offered for a course with an Improvement Exam Course Setting when the student's
published CGPA is below Examination Settings.max_cgpa_for_improvement (0 = no limit) and the
Student Portal Settings switch "Enable Improvement Exam Registration" is on.
"""

import frappe
from frappe.utils import cint, getdate

from slcm.slcm.doctype.academic_term.academic_term import get_current_term
from slcm.slcm.utils.result_access import grade_marker, grade_markers, is_improved

PAID = ("Paid", "Captured")
RETRY = ("Payment Cancelled", "Payment Failed")
FALLBACK_FAIL_GRADES = {"F", "FF", "FAIL", "AB", "AS", "I", "W", "U", "E"}


def build(student: str, settings: dict | None = None) -> dict:
	from slcm.api.student_portal import improvement_cgpa_limit

	settings = settings or {}
	improvement_on = bool(cint(settings.get("enable_improvement_exam_menu", 1)))
	max_cgpa = improvement_cgpa_limit()  # 0 = no limit

	publish_records = frappe.get_all(
		"Student Result Publish",
		filters={"student": student, "is_published": 1},
		fields=["exam_plan", "term_gpa", "term_percentage", "cumulative_gpa", "cumulative_percentage", "published_on"],
		ignore_permissions=True,
	)

	results = []
	for rec in publish_records:
		results.append(_plan_result(student, rec, max_cgpa, improvement_on))

	# Most recently published first
	results.sort(key=lambda r: r["published_on"], reverse=True)

	# Trend, oldest first; SGPA only where the plan shows SGPA
	trend = []
	for r in sorted(results, key=lambda x: x["published_on"]):
		sgpa = r["term_gpa"] if r["show_sgpa"] else None
		if sgpa is not None or r["term_percentage"] is not None:
			trend.append({"label": r["term"] or r["exam_name"], "sgpa": sgpa, "pct": r["term_percentage"]})

	return {
		"results": results,
		"trend": trend,
		"academic_term": get_current_term() or "",
		"improvement": {
			"enabled": improvement_on,
			"counter": bool(cint(settings.get("enable_counter_payment_improvement", 1))),
		},
	}


def _plan_result(student, rec, max_cgpa, improvement_on):
	ep_name = rec.exam_plan
	ep = frappe.db.get_value("Exam Plan", ep_name, ["exam_name", "term"], as_dict=True) or frappe._dict()

	# Improvement Exam gate: a published CGPA below the configured threshold
	cgpa_value = float(rec.cumulative_gpa) if rec.cumulative_gpa else None
	cgpa_ok = bool(cgpa_value is not None and (not max_cgpa or cgpa_value < max_cgpa))

	setting = _get_publish_setting(ep_name)
	show_total = bool(setting and setting.show_total_marks)
	show_sgpa = bool(setting and setting.show_sgpa)
	hide_sgpa_fail = bool(setting and setting.hide_sgpa_for_failed)
	allowed_components = {pc.component for pc in (setting.publish_components if setting else []) if pc.component}

	# Course Marks: no status filter, is_published is the gate
	marks_records = frappe.get_all(
		"Student Course Marks",
		filters={"student": student, "exam_plan": ep_name},
		fields=[
			"name", "course", "total_marks", "grade", "moderated_grade",
			"updated_final_marks", "updated_grade", "re_exam_grade",
			"improvement_marks", "improvement_grade", "improvement_applied",
			"enrollment_status", "attendance_status", "mfa", "remark",
		],
		ignore_permissions=True,
	)
	course_ids = sorted({m.course for m in marks_records if m.course}) or ["__none__"]
	course_info = {
		c.name: c
		for c in frappe.get_all(
			"Course", filters={"name": ["in", course_ids]}, fields=["name", "course_name", "course_code"], ignore_permissions=True
		)
	}
	improv_settings = {
		s.course: s
		for s in frappe.get_all(
			"Improvement Exam Course Setting",
			filters={"exam_plan": ep_name, "course": ["in", course_ids]},
			fields=["course", "improvement_fee", "deadline_to", "registration_limit"],
			ignore_permissions=True,
		)
	}
	improv_regs = {
		r.course: r
		for r in frappe.get_all(
			"Improvement Exam Registration",
			filters={"student": student, "exam_plan": ep_name, "course": ["in", course_ids], "status": ["!=", "Cancelled"]},
			fields=["name", "course", "payment_status", "improvement_fee"],
			ignore_permissions=True,
		)
	}
	failing = _FailingGrades(ep_name)

	courses, has_any_fail = [], False
	for m in marks_records:
		info = course_info.get(m.course) or frappe._dict()
		regular_groups, reexam_groups = _get_component_groups(m.name, ep_name, m.course, allowed_components)

		raw_total = m.updated_final_marks or m.total_marks or sum(
			c["effective_marks"] for grp in regular_groups for c in grp["components"]
		)
		display_grade = m.updated_grade or m.moderated_grade or m.grade or ""
		is_fail = bool(display_grade) and failing.is_fail(display_grade, m.course)
		has_any_fail = has_any_fail or is_fail

		arrear_marker = "" if m.mfa == "Yes" else _get_arrear_marker(student, m.course, ep_name)
		improv_setting = improv_settings.get(m.course)
		improv_reg = improv_regs.get(m.course)
		# an enrolled student pays the fee on the registration (what checkout charges)
		fee = float((improv_reg and improv_reg.improvement_fee) or (improv_setting.improvement_fee if improv_setting else 0) or 0)

		courses.append({
			"course": m.course,
			"course_name": info.course_name or m.course,
			"course_code": info.course_code or m.course,
			"display_grade": display_grade,
			"display_total": round(float(raw_total), 2) if raw_total else None,
			"overall_status": ("Fail" if is_fail else "Pass") if display_grade else "",
			"is_fail": is_fail,
			# Enrollment / attendance as recorded on the marks row. (The old page's fallbacks read
			# fields that do not exist on Student Enrollment / Attendance Summary and always gave "".)
			"enrollment_status": m.enrollment_status or "",
			"attendance_status": m.attendance_status or "",
			"mfa": m.mfa or "",
			"remark": m.remark or "",
			"updated_final_marks": round(float(m.updated_final_marks), 2) if m.updated_final_marks else None,
			"updated_grade": m.updated_grade or "",
			"re_exam_grade": m.re_exam_grade or "",
			"improvement_marks": round(float(m.improvement_marks), 2) if m.improvement_marks else None,
			"improvement_grade": m.improvement_grade or "",
			"improvement_applied": int(m.improvement_applied or 0),
			"regular_groups": regular_groups,
			"reexam_groups": reexam_groups,
			"has_comp_marks": bool(regular_groups or reexam_groups),
			"show_total": show_total,
			"arrear_marker": arrear_marker,
			# one mark per grade: Mfa, else RR / R, else I (raised by a re-exam or improvement exam)
			"improved": grade_marker(m.mfa, arrear_marker, is_improved(m)) == "I",
			"improvement_setting_exists": bool(improv_setting),
			"improvement_cgpa_ok": cgpa_ok,
			"improvement_available": bool(improv_setting) and cgpa_ok and improvement_on,
			"improvement_fee": fee,
			"improvement_deadline_to": str(improv_setting.deadline_to or "") if improv_setting else "",
			"improvement_closed": bool(improv_setting and improv_setting.deadline_to and getdate(improv_setting.deadline_to) < getdate()),
			"improvement_reg_name": improv_reg.name if improv_reg else "",
			"improvement_state": improvement_state(improv_reg, fee, _limit_reached(ep_name, m.course, improv_setting)),
		})

	courses.sort(key=lambda c: c["course_name"])

	term_gpa = round(float(rec.term_gpa), 2) if rec.term_gpa else None
	term_pct = round(float(rec.term_percentage), 2) if rec.term_percentage else None
	if show_sgpa and hide_sgpa_fail and has_any_fail:
		term_gpa = term_pct = None

	return {
		"exam_plan": ep_name,
		"exam_name": ep.exam_name or ep_name,
		"term": ep.term or "",
		"published_on": str(rec.published_on or ""),
		"term_gpa": term_gpa,
		"term_percentage": term_pct,
		"cumulative_gpa": round(float(rec.cumulative_gpa), 2) if rec.cumulative_gpa else None,
		"cumulative_percentage": round(float(rec.cumulative_percentage), 2) if rec.cumulative_percentage else None,
		"courses": courses,
		"has_any_fail": has_any_fail,
		"show_sgpa": show_sgpa,
		"show_total": show_total,
		"pass_count": sum(1 for c in courses if c["overall_status"] == "Pass"),
		"fail_count": sum(1 for c in courses if c["overall_status"] == "Fail"),
		"pending_count": sum(1 for c in courses if c["overall_status"] == ""),
	}


def improvement_state(reg, fee: float, limit_reached: bool) -> str:
	"""What the improvement exam button offers.

	paid        payment received (receipt)
	registered  registration confirmed (free, or paid at the counter and confirmed)
	counter     registered for the counter, fee not yet paid (pay at the counter, or online)
	retry       the online payment was cancelled or failed
	full        registration limit reached (only when the student holds no registration)
	open        register (and pay)

	Fix: the old page treated a "Pending" registration (free or counter registration) as not
	registered, so the student was offered "Register" again, and a student who already held a seat
	saw "Seats Full" once the limit was reached.
	"""
	if not reg:
		return "full" if limit_reached else "open"
	status = reg.payment_status or ""
	if status in PAID:
		return "paid"
	if status in RETRY:
		return "retry"
	if status == "Pending":
		return "counter" if fee > 0 else "registered"
	if status == "Payment Initiated":
		return "open"  # a checkout left unfinished: pay again
	return "registered"


def _limit_reached(exam_plan, course, setting) -> bool:
	if not setting or not setting.registration_limit:
		return False
	count = frappe.db.count("Improvement Exam Registration", {"exam_plan": exam_plan, "course": course, "status": ["!=", "Cancelled"]})
	return int(count) >= int(setting.registration_limit)


def _get_publish_setting(exam_plan):
	if not frappe.db.exists("Publish Result Setting", exam_plan):
		return None
	return frappe.get_doc("Publish Result Setting", exam_plan)


class _FailingGrades:
	"""Failing grades per course of one exam plan, from the course's Grading Schema
	(Course Schema Assignment), with the old heuristic when the schema marks none."""

	def __init__(self, exam_plan):
		self.exam_plan = exam_plan
		self.cache = {}

	def is_fail(self, grade, course):
		if course not in self.cache:
			schema = frappe.db.get_value(
				"Course Schema Assignment", {"exam_plan": self.exam_plan, "course": course}, "grade_schema"
			)
			failed = set(
				frappe.get_all(
					"Grading Schema Component", filters={"parent": schema, "failed": 1}, pluck="grade", ignore_permissions=True
				)
			) if schema else set()
			self.cache[course] = failed
		failed = self.cache[course]
		if failed:
			return grade in failed
		return grade.upper() in FALLBACK_FAIL_GRADES


def _column_query(table):
	return (
		"SELECT c.component, ec.component_name, c.assessment_type, eat.type_name, c.label, c.maximum_marks "
		"FROM `tab" + table + "` c "
		"LEFT JOIN `tabExam Component` ec ON ec.name = c.component "
		"LEFT JOIN `tabExam Assessment Type` eat ON eat.name = c.assessment_type "
		"WHERE c.parent = %s ORDER BY c.idx ASC"
	)


# The two column tables of an Evaluation Schema (constant table names, never user input)
_COLUMN_QUERIES = {t: _column_query(t) for t in ("Schema Assessment Config", "Schema Reexam Config")}


def _get_component_groups(marks_doc_name, exam_plan, course, allowed_components):
	"""Component groups exactly as the admin sees them: Schema Assessment Config (regular) and
	Schema Reexam Config (re-exam) of the course's Evaluation Schema, in idx order.
	Each group: {type_name, components: [{label, max_marks, marks, revaluation_marks, effective_marks}]}"""
	evaluation_schema = frappe.db.get_value(
		"Course Schema Assignment", {"exam_plan": exam_plan, "course": course}, "evaluation_schema"
	)
	if not evaluation_schema:
		return [], []

	def cols(table):
		return frappe.db.sql(_COLUMN_QUERIES[table], (evaluation_schema,), as_dict=True)

	entries = frappe.get_all(
		"Student Marks Entry",
		filters={"parent": marks_doc_name},
		fields=["component", "assessment_type", "marks", "revaluation_marks", "moderated_marks"],
		ignore_permissions=True,
	)
	marks_map = {(e.component or "") + "|" + (e.assessment_type or ""): e for e in entries}

	def build_groups(columns):
		groups = {}
		for col in columns:
			if allowed_components and col.get("component") not in allowed_components:
				continue
			e = marks_map.get((col.get("component") or "") + "|" + (col.get("assessment_type") or ""))
			effective = _effective(e)
			groups.setdefault(col.get("component_name") or col.get("component") or "General", []).append({
				"label": col.get("label") or col.get("type_name") or col.get("assessment_type") or "—",
				"max_marks": float(col.get("maximum_marks") or 0),
				# Fix (audit academic S5): the marks that count (moderated > revalued > entered), and
				# None, not 0, when nothing is entered. The old dialog showed the raw entered marks.
				"marks": effective,
				"effective_marks": effective or 0,
			})
		return [{"type_name": k, "components": v} for k, v in groups.items()]

	return build_groups(cols("Schema Assessment Config")), build_groups(cols("Schema Reexam Config"))


def _effective(entry):
	"""Moderated, else revaluation, else entered marks of one Student Marks Entry; None when the
	component has no entry or no marks."""
	if not entry:
		return None
	for field in ("moderated_marks", "revaluation_marks", "marks"):
		if entry.get(field):
			return round(float(entry.get(field)), 2)
	return None if entry.get("marks") is None else round(float(entry.get("marks")), 2)


def _get_arrear_marker(student, course, exam_plan):
	"""RR (carried-forward course) or R (re-exam written in this exam plan); same rule as the desk
	Course Results page (slcm.slcm.utils.result_access)."""
	return grade_markers(course, exam_plan, [student]).get(student, "")
