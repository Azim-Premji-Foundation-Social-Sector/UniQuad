"""Who may register for a re-exam or an improvement exam (server-side gate).

The registration / payment endpoints (slcm.api.student_portal.initiate_*_registration,
slcm.api.student_payment.create_*_exam_payment_order, register_re_exam_for_cash) used to check only
that a Course Setting existed and the closing date had not passed, so a student could register for
a course they never took (or one the office blocked), before the window opened, or at the counter
with counter payment switched off (audit fees_exams S1, academic S3). Each of them now calls
`assert_can_register` before it creates a registration. An existing (not cancelled) registration
— e.g. one the examination office enrolled — is not re-checked: paying for it stays possible.
"""

import frappe
from frappe import _
from frappe.utils import cint, formatdate, getdate, today

RE_EXAM = "re_exam"
IMPROVEMENT = "improvement"

_SETTING = {RE_EXAM: "Re Exam Course Setting", IMPROVEMENT: "Improvement Exam Course Setting"}
_REGISTRATION = {RE_EXAM: "Re Exam Registration", IMPROVEMENT: "Improvement Exam Registration"}
# Student Portal Settings: page switch, counter switch
_SWITCHES = {
	RE_EXAM: ("enable_re_exam_menu", "enable_counter_payment_re_exam"),
	IMPROVEMENT: ("enable_improvement_exam_menu", "enable_counter_payment_improvement"),
}


def has_registration(student: str, exam_plan: str, course: str, kind: str) -> bool:
	return bool(frappe.db.exists(
		_REGISTRATION[kind], {"student": student, "exam_plan": exam_plan, "course": course, "status": ["!=", "Cancelled"]}
	))


def assert_can_register(student: str, exam_plan: str, course: str, kind: str, counter: bool = False) -> None:
	"""Throw unless `student` may open a new `kind` registration for exam_plan + course.

	counter=True: a registration that is paid in cash at the counter (or a fee-bearing registration
	without online payment), allowed only when the counter-payment switch is on."""
	if not exam_plan or not course:
		frappe.throw(_("Choose the exam and the course."))

	settings = _portal_settings()
	page_switch, counter_switch = _SWITCHES[kind]
	if not _on(settings, page_switch):
		frappe.throw(_("Registration for this exam is switched off."), frappe.PermissionError)
	if counter and not _on(settings, counter_switch):
		frappe.throw(_("Payment at the counter is not available. Please pay online."))

	marks = frappe.db.get_value(
		"Student Course Marks",
		{"student": student, "exam_plan": exam_plan, "course": course},
		["name", "grade", "updated_grade", "moderated_grade"],
		as_dict=True,
	)
	if not marks:
		frappe.throw(_("You can register only for a course you took in this exam."), frappe.PermissionError)

	if kind == RE_EXAM:
		from slcm.student_portal.re_exam import is_eligible

		if not is_eligible(student, exam_plan, course, marks.grade):
			frappe.throw(_("This course is not open for a re-exam for you."), frappe.PermissionError)
		override = frappe.db.get_value(
			"Re Exam Student Override", {"exam_plan": exam_plan, "course": course, "student": student}, "is_allowed"
		)
		if override is not None and not override:
			frappe.throw(_("You are not allowed to register for this re-examination. Please contact the faculty."))
	elif not (marks.updated_grade or marks.moderated_grade or marks.grade):
		frappe.throw(_("You can apply for an improvement exam only after your grade is published."))

	opens = frappe.db.get_value(_SETTING[kind], {"exam_plan": exam_plan, "course": course}, "deadline_from")
	if opens and getdate(opens) > getdate(today()):
		frappe.throw(_("Registration opens on {0}.").format(formatdate(opens, "d MMM yyyy")))


def _portal_settings() -> dict:
	from slcm.student_portal.boot import get_settings

	return get_settings() or {}


def _on(settings: dict, field: str) -> bool:
	value = settings.get(field)
	return True if value is None else bool(cint(value))
