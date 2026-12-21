"""One gate for every Student Portal API (frontend/src/student_portal).

`require_student(section=None)`:
  1. refuses Guests,
  2. requires the Student Portal role (Roles & Permissions > Portals, slcm.utils.portal_access);
     portal_access.guard covers only the page URLs, not API calls,
  3. resolves the signed-in user's Student Master (user, then email, then official email),
     or, in "View as Student" (slcm.student_portal.view_as), the student a desk user chose,
  4. with `section`, refuses when Student Portal Settings switches that page off (boot.menu()).

Every builder in slcm/student_portal/ works only on the student this returns, so a student can
never ask for another student's data by passing a name.
"""

import frappe
from frappe import _

from slcm.student_portal.view_as import student_user, viewed_student
from slcm.utils.portal_access import require_portal_access


def get_student_name(user: str | None = None) -> str | None:
	"""The Student Master linked to `user` (default: the signed-in user, or the student a desk
	user is viewing), or None."""
	if not user and viewed_student():
		return viewed_student()
	user = user or frappe.session.user
	if not user or user == "Guest":
		return None
	for field in ("user", "email", "official_email_id"):
		name = frappe.db.get_value("Student Master", {field: user}, "name")
		if name:
			return name
	return None


def require_student(section: str | None = None) -> str:
	"""The signed-in user's Student Master name, or raise."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in again."), frappe.AuthenticationError)
	# A desk user viewing a student needs no Student Portal role (view_as checks their access)
	if not viewed_student():
		require_portal_access("student")
	student = get_student_name()
	if not student:
		frappe.throw(
			_("No student record is linked to your account. Please contact the administrator."),
			frappe.PermissionError,
		)
	if section:
		from slcm.student_portal.boot import menu

		if not menu().get(section):
			frappe.throw(_("This page is switched off in the Student Portal."), frappe.PermissionError)
	return student


def portal_user() -> str:
	"""Whose portal this is: the viewed student's login in View as Student ("Guest", matching
	nothing, when they have no login), else the session user."""
	student = viewed_student()
	if student:
		return student_user(student) or "Guest"
	return frappe.session.user


def viewable_file_url(url: str | None) -> str:
	"""`url` when the signed-in user may open it (a public file, or a private one they may
	download), else "" (a broken image and a 403 in the console otherwise)."""
	if not url:
		return ""
	if not url.startswith("/private/"):
		return url
	name = frappe.db.get_value("File", {"file_url": url}, "name")
	if not name:
		return ""
	try:
		return url if frappe.get_doc("File", name).is_downloadable() else ""
	except Exception:
		return ""
