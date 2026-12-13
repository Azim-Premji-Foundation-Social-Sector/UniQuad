"""Student Portal app — Examinations area: Exam Timetable, Assessment Schedule, Grades, Re-Exam,
Grade Appeal (frontend/src/student_portal/pages/{ExamTimetable,ExamSchedule,Results,ReExam,GradeAppeal}.vue).

Every endpoint starts with require_student(section=…): a signed-in user with the Student Portal role,
a linked Student Master, and the page switched on in Student Portal Settings. The builders in
slcm/student_portal/ read only that student's records. Re-exam / improvement registration and
payment, and the receipts, stay on the existing endpoints (slcm.api.student_payment.*,
slcm.api.student_portal.initiate_*_registration / download_*_receipt), which check the student
themselves.
"""

import frappe

from slcm.student_portal.access import require_student


@frappe.whitelist(methods=["GET"])
def get_exam_timetable() -> dict:
	from slcm.student_portal.exam_timetable import build

	return build(require_student(section="exam_timetable"))


@frappe.whitelist(methods=["GET"])
def get_exam_schedule() -> dict:
	from slcm.student_portal.exam_schedule import build

	return build(require_student(section="exam_schedule"))


@frappe.whitelist(methods=["GET"])
def get_results() -> dict:
	from slcm.student_portal.boot import get_settings
	from slcm.student_portal.results import build

	student = require_student(section="results")
	return build(student, get_settings())


@frappe.whitelist(methods=["GET"])
def get_re_exam() -> dict:
	from slcm.student_portal.boot import get_settings
	from slcm.student_portal.re_exam import build

	student = require_student(section="re_exam")
	out = build(student)
	value = get_settings().get("enable_counter_payment_re_exam")
	out["counter_enabled"] = True if value is None else bool(int(value or 0))
	return out


@frappe.whitelist(methods=["GET"])
def get_grade_appeals() -> dict:
	from slcm.student_portal.grade_appeal import build

	return build(require_student(section="grade_appeal"))


@frappe.whitelist(methods=["POST"])
def submit_grade_appeal(exam_plan: str, course: str, appeal_type: str, reason: str, supporting_remarks: str | None = None) -> dict:
	from slcm.student_portal.grade_appeal import submit

	student = require_student(section="grade_appeal")
	return submit(student, exam_plan, course, appeal_type, reason, supporting_remarks or "")
