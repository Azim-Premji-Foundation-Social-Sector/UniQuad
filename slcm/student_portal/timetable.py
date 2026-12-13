"""Timetable page (old www/student-portal/timetable.py): the Course filter, the e-mail choices for
"Sync to My Calendar" and the page's default view. The calendar itself loads from
slcm.api.student_portal.get_student_calendar (shared with the Dashboard), as on the old page,
whose template only used these values (its own week grid was computed but never shown).
"""

import frappe

VIEWS = ("day", "week", "month")


def build(student: str) -> dict:
	from slcm.api.student_portal import _student_class_names

	classes = list(_student_class_names(student))
	rows = (
		frappe.get_all(
			"Classes",
			filters={"name": ["in", classes]},
			fields=["name", "course_name"],
			ignore_permissions=True,
		)
		if classes
		else []
	)
	courses = sorted(({"id": r.name, "name": r.course_name or r.name} for r in rows), key=lambda c: c["name"])

	s = (
		frappe.db.get_value("Student Master", student, ["official_email_id", "personal_email"], as_dict=True)
		or {}
	)
	emails = []
	if s.get("official_email_id"):
		emails.append({"kind": "Official Email", "email": s["official_email_id"]})
	if s.get("personal_email") and s.get("personal_email") != s.get("official_email_id"):
		emails.append({"kind": "Personal Email", "email": s["personal_email"]})

	return {"courses": courses, "sync_emails": emails, "default_view": "week"}
