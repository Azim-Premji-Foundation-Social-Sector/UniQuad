"""Developer-site helper for the Student Portal browser checks (students sign in with Google only).

	bench --site <site> execute slcm.tests.student_portal.session.make_sid --kwargs "{'user': '<email>'}"
	bench --site <site> execute slcm.tests.student_portal.session.students_with_data

The sid goes in a `sid` cookie (Playwright: context.addCookies). Developer-mode sites only.
"""

import frappe
from frappe import _


def _guard():
	if not frappe.conf.developer_mode:
		frappe.throw(_("Only on a developer-mode site."))


def make_sid(user: str) -> str:
	"""A signed-in session for `user` (a Website User with a Student Master)."""
	from frappe.sessions import Session
	from werkzeug.test import EnvironBuilder
	from werkzeug.wrappers import Request

	_guard()
	frappe.local.request = Request(EnvironBuilder(path="/", headers={"User-Agent": "slcm-e2e"}).get_environ())
	frappe.local.request_ip = "127.0.0.1"
	frappe.local.form_dict = frappe._dict()
	sid = Session(user, full_name=user, user_type="Website User").sid
	frappe.local.request = None
	return sid  # bench execute commits the new session


def students_with_data() -> list[dict]:
	"""Students with a portal user, and how much data each has (to pick one for a check)."""
	_guard()
	out = []
	for s in frappe.get_all("Student Master", fields=["name", "user", "email", "official_email_id"]):
		user = s.user or s.official_email_id or s.email
		if not user or not frappe.db.exists("User", user):
			continue
		out.append(
			{
				"student": s.name,
				"user": user,
				"enrollments": frappe.db.count("Student Enrollment", {"student": s.name}),
				"attendance": frappe.db.count("Student Attendance", {"student": s.name}),
				"fee_demands": frappe.db.count("Fee Demand", {"student": s.name}),
				"fee_invoices": frappe.db.count("Fee Invoice", {"student": s.name}),
				"course_marks": frappe.db.count("Student Course Marks", {"student": s.name}) if frappe.db.has_column("Student Course Marks", "student") else 0,
			}
		)
	return out
