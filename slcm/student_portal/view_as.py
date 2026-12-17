"""View as Student: a desk user opens the Student Portal on one student's data.

The desk user stays signed in as themselves. Nothing logs in as the student, so the student gets
no login, security alert or notification. The chosen student is kept in the cache against the
desk user's session, one student at a time: opening another student replaces it, Exit or
sign-out ends it.

Every request checks again that the desk user is a System User who may edit that Student Master;
if not, the portal falls back to the desk user's own (non-student) view.

`viewed_student()` is read by the portal's "which student" lookups
(slcm.student_portal.access.get_student_name and the older API modules' helpers).
"""

import frappe
from frappe import _

CACHE_PREFIX = "slcm:view_as_student:"
# Matches a working day; the portal falls back to the desk user's own view after it
TTL_SECONDS = 12 * 60 * 60


@frappe.whitelist(methods=["POST"])
def start(student: str) -> str:
	"""Show `student` in this session's Student Portal. Returns the portal URL to open."""
	if not can_view_as(student):
		frappe.throw(_("You are not permitted to view this student's portal."), frappe.PermissionError)
	frappe.cache.set_value(_key(), student, expires_in_sec=TTL_SECONDS)
	return "/student-portal"


@frappe.whitelist(methods=["POST"])
def stop() -> str:
	"""End the student view. Returns the desk URL of the student that was shown."""
	student = frappe.cache.get_value(_key()) if _has_session() else None
	if _has_session():
		frappe.cache.delete_value(_key())
	frappe.local.flags.slcm_view_as = None
	return f"/app/student-master/{student}" if student else "/app/student-master"


def viewed_student() -> str | None:
	"""The Student Master this session is viewing, or None. Checked once per request."""
	flags = frappe.local.flags
	if "slcm_view_as" not in flags:
		student = frappe.cache.get_value(_key()) if _has_session() else None
		flags.slcm_view_as = student if student and can_view_as(student) else None
	return flags.slcm_view_as


def student_user(student: str) -> str | None:
	"""The portal login of `student` (its User, else the email the portal matches on)."""
	row = frappe.db.get_value("Student Master", student, ["user", "email", "official_email_id"], as_dict=True)
	if not row:
		return None
	for login in (row.user, row.email, row.official_email_id):
		if login and frappe.db.exists("User", login):
			return login
	return None


def can_view_as(student: str) -> bool:
	"""May the session user view `student`'s portals: a System User who may edit the Student Master."""
	user = frappe.session.user
	if not student or user == "Guest" or not isinstance(student, str):
		return False
	if frappe.get_cached_value("User", user, "user_type") != "System User":
		return False
	if not frappe.db.exists("Student Master", student):
		return False
	return bool(frappe.has_permission("Student Master", "write", doc=student, user=user))


def _has_session() -> bool:
	return frappe.session.user != "Guest" and bool(getattr(frappe.session, "sid", None))


def _key() -> str:
	return CACHE_PREFIX + frappe.session.sid
