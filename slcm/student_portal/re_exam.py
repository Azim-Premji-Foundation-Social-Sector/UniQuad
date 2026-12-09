"""Student Portal > Re-Exam (port of www/student-portal/re_exam.py).

Courses the student failed (grade in the course's Grading Schema failed grades), with the re-exam
fee and registration window (Re Exam Course Setting), the admin's block (Re Exam Student Override)
and the student's registration / payment.

Re-exams go on until the student passes: an earlier plan shows only where the student registered;
the course's latest record shows while still failed (slcm.slcm.utils.reexam_attempts.latest).
"""

import frappe
from frappe.utils import date_diff, formatdate, getdate, today

from slcm.slcm.utils.reexam_attempts import latest

PAID = ("Paid", "Captured")


def build(student: str) -> dict:
	marks_rows = frappe.db.sql(
		"""
		SELECT scm.exam_plan, scm.course, scm.grade, scm.total_marks
		FROM `tabStudent Course Marks` scm
		WHERE scm.student = %(student)s
		  AND scm.grade IS NOT NULL AND scm.grade != ''
		ORDER BY scm.exam_plan, scm.course
		""",
		{"student": student},
		as_dict=True,
	)

	regs = {}
	for r in frappe.get_all(
		"Re Exam Registration",
		filters={"student": student, "status": ["!=", "Cancelled"]},
		fields=["name", "exam_plan", "course", "status", "payment_status", "re_exam_fee"],
		order_by="creation desc",
		ignore_permissions=True,
	):
		regs.setdefault((r.exam_plan, r.course), r)

	now = today()
	courses = []
	for row in marks_rows:
		reg = regs.get((row.exam_plan, row.course))
		if not _is_failed(row.exam_plan, row.course, row.grade):
			continue
		if not reg and not _latest_failed_here(student, row.exam_plan, row.course):
			continue

		# The admin may block a student from rewriting
		override = frappe.db.get_value(
			"Re Exam Student Override",
			{"exam_plan": row.exam_plan, "course": row.course, "student": student},
			"is_allowed",
		)
		setting = frappe.db.get_value(
			"Re Exam Course Setting",
			{"exam_plan": row.exam_plan, "course": row.course},
			["re_exam_fee", "deadline_from", "deadline_to"],
			as_dict=True,
		) or {}
		ep = frappe.db.get_value("Exam Plan", row.exam_plan, ["exam_name", "term"], as_dict=True) or frappe._dict()

		d_from, d_to = setting.get("deadline_from"), setting.get("deadline_to")
		deadline_passed = bool(d_to and str(d_to) < now)
		deadline_active = bool(d_from and d_to and str(d_from) <= now <= str(d_to))
		# an enrolled student carries the fee on the registration (what checkout charges)
		fee = float((reg and reg.re_exam_fee) or setting.get("re_exam_fee") or 0)

		courses.append({
			"exam_plan": row.exam_plan,
			"exam_name": ep.exam_name or row.exam_plan,
			"term": ep.term or "",
			"course": row.course,
			"course_name": frappe.db.get_value("Course", row.course, "course_name") or row.course,
			"grade": row.grade,
			"total_marks": row.total_marks,
			"re_exam_fee": fee,
			"deadline_from": formatdate(d_from, "d MMM yyyy") if d_from else "",
			"deadline_to": formatdate(d_to, "d MMM yyyy") if d_to else "",
			"deadline_passed": deadline_passed,
			"deadline_active": deadline_active,
			# registration opens later (the registration endpoints refuse until then)
			"not_open_yet": bool(d_from and str(d_from) > now),
			"days_remaining": date_diff(getdate(d_to), getdate(now)) if d_to and not deadline_passed else None,
			"has_setting": bool(setting),
			"is_allowed": not (override is not None and not override),
			# Fix: the old page's template read these but the page never set them, so a registered or
			# paid course still offered "Pay" and never showed the receipt.
			"registration_name": reg.name if reg else "",
			"payment_status": (reg.payment_status or "") if reg else "",
			"is_registered": bool(reg),
			"is_paid": bool(reg and reg.payment_status in PAID),
		})

	return {"courses": courses}



def is_eligible(student: str, exam_plan: str, course: str, grade: str) -> bool:
	"""The rule this page lists a course by, for a student without a registration: failed in this
	plan, and this plan holds the course's latest (still failed) attempt. Also the server-side gate
	of the registration endpoints (slcm.student_portal.exam_registration)."""
	return bool(grade) and _is_failed(exam_plan, course, grade) and _latest_failed_here(student, exam_plan, course)


def _latest_failed_here(student, exam_plan, course) -> bool:
	last = latest(student, course)
	return bool(last and last.exam_plan == exam_plan and last.failed)


def _is_failed(exam_plan, course, grade) -> bool:
	"""Grade is a failed grade of the course's Grading Schema (the plan's assignment, else any
	assignment of the course). No failed flags set: any graded course counts (old rule)."""
	assignment = frappe.db.get_value(
		"Course Schema Assignment", {"course": course, "exam_plan": exam_plan}, "grade_schema"
	) or frappe.db.get_value("Course Schema Assignment", {"course": course}, "grade_schema")
	failed = set()
	if assignment:
		failed = set(frappe.get_all(
			"Grading Schema Component", filters={"parent": assignment, "failed": 1}, pluck="grade", ignore_permissions=True
		))
		failed.discard(None)
		failed.discard("")
	return grade in failed if failed else bool(grade)
