"""My Profile: the faculty member's own record and their classes of the active academic years."""

import frappe
from frappe.utils import formatdate

from slcm.faculty_portal.access import viewable_file_url
from slcm.faculty_portal.view_as import portal_user


def get_profile(faculty_name):
	from slcm.api.faculty_portal import _class_label, _get_faculty_classes

	f = frappe.db.get_value(
		"Faculty",
		faculty_name,
		["name", "faculty_id", "first_name", "last_name", "email", "official_email_id", "phone", "designation",
		 "department", "qualification", "specialization", "experience_years", "joining_date", "status", "photo",
		 "highlights", "institution"],
		as_dict=True,
	)
	classes = _get_faculty_classes(
		faculty_name,
		fields=["name", "course", "course_name", "class_type", "section", "group_name", "academic_term",
				"academic_year", "credit"],
	)
	return {
		"faculty": {
			"name": f.name,
			"faculty_id": f.faculty_id or f.name,
			"full_name": " ".join(x.strip() for x in (f.first_name, f.last_name) if x and x.strip() not in ("", ".")) or f.name,
			"email": f.official_email_id or f.email or _login(),
			"personal_email": f.email if f.email and f.email != f.official_email_id else "",
			"phone": f.phone or "",
			"designation": f.designation or "",
			"department": (frappe.db.get_value("SLCM Department", f.department, "department_name") if f.department else "") or f.department or "",
			"qualification": f.qualification or "",
			"specialization": f.specialization or "",
			"experience_years": f.experience_years,
			"joining_date": formatdate(f.joining_date, "dd MMM yyyy") if f.joining_date else "",
			"status": f.status or "Active",
			"photo": viewable_file_url(f.photo),
			"highlights": f.highlights or "",
			"institution": f.institution or "",
		},
		"classes": [
			{
				"name": c.name,
				"label": _class_label(c),
				"academic_term": c.academic_term or "",
				"academic_year": c.academic_year or "",
				"credits": c.credit or 0,
			}
			for c in classes
		],
		"institution_name": frappe.db.get_single_value("Website Settings", "app_name") or "",
	}


def _login():
	"""The faculty member's login ("" when they have none; View as Faculty shows theirs)."""
	user = portal_user()
	return "" if user == "Guest" else user
