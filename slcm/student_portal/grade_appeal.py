"""Student Portal > Grade Appeal (port of www/student-portal/grade_appeal.py).

The student's appeals (last 50) and the published results they may still appeal: published
(Student Result Publish.is_published), inside Examination Settings.appeal_window_days, graded and
not Absent. One open appeal per type per course (Grade Appeal.validate rejects duplicates).
The rules a new appeal must meet live in the Grade Appeal controller (_apply_student_rules), so
the portal and a direct REST insert are held to the same checks.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, fmt_money, today

from slcm.slcm.doctype.grade_appeal.grade_appeal import (
	ACTIVE_STATUSES,
	APPEAL_TYPES,
	MAX_REASON_CHARS,
	MAX_REMARKS_CHARS,
	MIN_REASON_CHARS,
	within_appeal_window,
)

TYPE_INFO = {
	"Re-evaluation": ("lucide-file-search", "Ask for your answer script to be evaluated again"),
	"Marks Correction": ("lucide-calculator", "Marks were totalled or entered incorrectly"),
	"Grade Change": ("lucide-arrow-up-down", "The grade doesn't match the marks awarded"),
}


def appeal_types() -> list[dict]:
	"""The appeal types, with the revaluation fee (Examination Settings) in the Re-evaluation hint."""
	fee = flt(frappe.db.get_single_value("Examination Settings", "revaluation_fee_per_paper"))
	out = []
	for value in APPEAL_TYPES:
		icon, hint = TYPE_INFO[value]
		if value == "Re-evaluation" and fee:
			hint += f" (fee {fmt_money(fee, currency='INR')}, added to your fee dues)"
		out.append({"value": value, "icon": icon, "hint": hint})
	return out


def build(student: str) -> dict:
	appeals = frappe.get_all(
		"Grade Appeal",
		filters={"student": student},
		fields=[
			"name", "exam_plan", "course", "appeal_type", "status", "current_grade", "reason",
			"resolution", "submitted_on", "resolved_on", "revised_grade",
		],
		order_by="creation desc",
		limit=50,
		ignore_permissions=True,
	)

	published = [
		p for p in frappe.get_all(
			"Student Result Publish",
			filters={"student": student, "is_published": 1},
			fields=["exam_plan", "published_on"],
			ignore_permissions=True,
		)
		if within_appeal_window(p.published_on)
	]
	marks = frappe.get_all(
		"Student Course Marks",
		filters={"student": student, "exam_plan": ["in", [p.exam_plan for p in published] or ["__none__"]]},
		fields=["exam_plan", "course", "grade", "moderated_grade", "updated_grade",
				"total_marks", "updated_final_marks", "attendance_status"],
		ignore_permissions=True,
	)

	courses = _courses({a.course for a in appeals} | {m.course for m in marks})
	exams = _exams({a.exam_plan for a in appeals} | {m.exam_plan for m in marks})

	active_types = {}  # "exam_plan|course" → appeal types still open
	appeal_rows = []
	for a in appeals:
		c = courses.get(a.course) or {}
		is_active = a.status in ACTIVE_STATUSES
		if is_active:
			active_types.setdefault(f"{a.exam_plan}|{a.course}", []).append(a.appeal_type)
		appeal_rows.append({
			"name": a.name,
			"course_name": c.get("course_name") or a.course or "—",
			"course_code": c.get("course_code") or a.course or "",
			"exam_name": exams.get(a.exam_plan) or a.exam_plan,
			"appeal_type": a.appeal_type,
			"status": a.status or "Submitted",
			"current_grade": a.current_grade or "",
			"revised_grade": a.revised_grade or "",
			"reason": a.reason or "",
			"resolution": a.resolution or "",
			"submitted_on": str(a.submitted_on or ""),
			"resolved_on": str(a.resolved_on or "")[:10],
			"is_active": is_active,
		})

	show_total = {p.exam_plan: _shows_total(p.exam_plan) for p in published}
	eligible = []
	for m in marks:
		grade = m.updated_grade or m.moderated_grade or m.grade or ""
		if not grade or m.attendance_status == "Absent":
			continue  # nothing published to appeal against
		c = courses.get(m.course) or {}
		key = f"{m.exam_plan}|{m.course}"
		total = m.updated_final_marks or m.total_marks
		taken = active_types.get(key, [])
		eligible.append({
			"key": key,
			"exam_plan": m.exam_plan,
			"exam_name": exams.get(m.exam_plan) or m.exam_plan,
			"course": m.course,
			"course_name": c.get("course_name") or m.course or "—",
			"course_code": c.get("course_code") or m.course or "",
			"grade": grade,
			"marks": round(float(total), 2) if (total is not None and show_total.get(m.exam_plan)) else None,
			"active_types": taken,
			"all_blocked": len(taken) >= len(APPEAL_TYPES),
		})
	eligible.sort(key=lambda r: (r["exam_name"], r["course_name"]))

	return {
		"appeal_types": appeal_types(),
		"min_reason_chars": MIN_REASON_CHARS,
		"max_reason_chars": MAX_REASON_CHARS,
		"max_remarks_chars": MAX_REMARKS_CHARS,
		"appeals": appeal_rows,
		"eligible": eligible,
		"counts": {
			"total": len(appeal_rows),
			"active": sum(1 for a in appeal_rows if a["is_active"]),
			"resolved": sum(1 for a in appeal_rows if a["status"] == "Resolved"),
			"rejected": sum(1 for a in appeal_rows if a["status"] == "Rejected"),
			"open_for_appeal": sum(1 for r in eligible if not r["all_blocked"]),
		},
	}


def submit(student: str, exam_plan: str, course: str, appeal_type: str, reason: str, supporting_remarks: str = "") -> dict:
	"""Raise an appeal (was www/student-portal/grade_appeal.submit_appeal, blocked by api_guard).
	Same checks; the Grade Appeal controller enforces them again for every student insert."""
	if appeal_type not in APPEAL_TYPES:
		frappe.throw(_("Please choose a valid appeal type."))
	reason = (reason or "").strip()
	if len(reason) < MIN_REASON_CHARS:
		frappe.throw(_("Please describe your reason in at least {0} characters.").format(MIN_REASON_CHARS))

	publish = frappe.db.get_value(
		"Student Result Publish", {"student": student, "exam_plan": exam_plan, "is_published": 1}, ["name", "published_on"], as_dict=True
	)
	if not publish:
		frappe.throw(_("You can only appeal results that have been published."))
	if not within_appeal_window(publish.published_on):
		frappe.throw(_("The appeal window for this result has closed."))

	academic_term = frappe.db.get_value(
		"Student Course Marks", {"student": student, "exam_plan": exam_plan, "course": course}, "academic_term"
	)
	doc = frappe.get_doc({
		"doctype": "Grade Appeal",
		"student": student,
		"exam_plan": exam_plan,
		"course": course,
		"academic_term": academic_term or frappe.db.get_value("Exam Plan", exam_plan, "term"),
		"appeal_type": appeal_type,
		"reason": reason,
		"supporting_remarks": (supporting_remarks or "").strip(),
		"status": "Submitted",
		"submitted_on": today(),
	})
	# The student's own appeal, as the old portal method did; Grade Appeal.validate applies the
	# student rules (published, window, graded, starts Submitted) because the user can't write.
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "status": doc.status, "fee_amount": flt(doc.fee_amount)}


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


def _exams(names) -> dict:
	names = [n for n in names if n]
	if not names:
		return {}
	return dict(frappe.get_all("Exam Plan", filters={"name": ["in", names]}, fields=["name", "exam_name"], as_list=True, ignore_permissions=True))


def _shows_total(exam_plan) -> bool:
	return bool(cint(frappe.db.get_value("Publish Result Setting", exam_plan, "show_total_marks")))
