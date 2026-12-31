"""The Student Portal viewer: who the student is for this request (spec/GLOSSARY.md).

Every student-facing API in the app resolves the student here, never with its own lookup:
  - require_student(section=None): raise unless the request may act as a student,
  - current_student(): the same answer, None instead of an error,
  - student_for_user(user): the bare Student Master lookup for a login or email.

One gate for every Student Portal API (frontend/src/student_portal).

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
from slcm.utils.portal_access import has_portal_access, require_portal_access


def student_for_user(user: str | None) -> str | None:
	"""The Student Master linked to the login or email `user` (Student Master.user, then .email,
	then .official_email_id), or None. A plain lookup: no View as Student, no role check."""
	if not user or user == "Guest":
		return None
	for field in ("user", "email", "official_email_id"):
		name = frappe.db.get_value("Student Master", {field: user}, "name")
		if name:
			return name
	return None


def get_student_name(user: str | None = None) -> str | None:
	"""The Student Master linked to `user` (default: the signed-in user, or the student a desk
	user is viewing), or None. No role check: use current_student() / require_student() to
	answer "may this request act as a student"."""
	if not user and viewed_student():
		return viewed_student()
	return student_for_user(user or frappe.session.user)


def current_student() -> str | None:
	"""The student this request acts as, or None: the viewed student in View as Student, else
	the signed-in user's Student Master when they hold the Student Portal role.

	The non-raising twin of require_student(), for APIs that answer "nothing" instead of an error."""
	if viewed_student():
		return viewed_student()
	if frappe.session.user == "Guest" or not has_portal_access("student"):
		return None
	return student_for_user(frappe.session.user)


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
