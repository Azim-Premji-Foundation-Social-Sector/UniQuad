"""The current academic term, for pages that show only this term's data (Exam Timetable,
Assessment Schedule). Past and future terms are not shown to the student.
"""

import frappe
from frappe.utils import today

from slcm.slcm.doctype.academic_term.academic_term import get_current_term
from slcm.slcm.utils.exam_schedule import get_visible_exam_plans


def portal_term() -> str:
	"""The Active term whose dates contain today. Between two terms (the exam weeks after a term's
	end date, a break), the latest Active term that has started, so its exams stay in view."""
	return get_current_term() or frappe.db.get_value(
		"Academic Term",
		{"status": "Active", "term_start_date": ["<=", today()]},
		"name",
		order_by="term_start_date desc",
	) or ""


def current_exam_plans(student: str, term: str) -> dict:
	"""get_visible_exam_plans, limited to the exam plans of `term`."""
	visible = get_visible_exam_plans(student)
	if not term or not visible:
		return {}
	in_term = set(
		frappe.get_all(
			"Exam Plan",
			filters={"name": ["in", list(visible)], "term": term},
			pluck="name",
			ignore_permissions=True,
		)
	)
	return {plan: courses for plan, courses in visible.items() if plan in in_term}
