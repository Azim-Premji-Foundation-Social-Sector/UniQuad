"""View as Faculty: a desk user opens the Faculty Portal on one faculty member's data.

Works like View as Student (slcm.student_portal.view_as): the desk user stays signed in as
themselves, nothing logs in as the faculty member, so they get no login, alert or notification.
The chosen Faculty is kept in the cache against the desk user's session, one at a time.

Every request checks again that the desk user is a System User who may edit that Faculty.
The faculty member's own account settings (password, portal preferences) stay closed.

`viewed_faculty()` is read by slcm.faculty_portal.identity.get_faculty_name, so every portal API
resolves the viewed faculty member.
"""

import frappe
from frappe import _

from slcm.student_portal.view_as import TTL_SECONDS

CACHE_PREFIX = "slcm:view_as_faculty:"
PERSONAL_SETTINGS_CLOSED = "This is the faculty member's own account setting. It can't be changed in faculty view."


@frappe.whitelist(methods=["POST"])
def start(faculty: str) -> str:
	"""Show `faculty` in this session's Faculty Portal. Returns the portal URL to open."""
	faculty = str(faculty or "")
	if not can_view_as(faculty):
		frappe.throw(_("You are not permitted to view this faculty member's portal."), frappe.PermissionError)
	frappe.cache.set_value(_key(), faculty, expires_in_sec=TTL_SECONDS)
	return "/faculty-portal"


@frappe.whitelist(methods=["POST"])
def stop() -> str:
	"""End the faculty view. Returns the desk URL of the faculty member that was shown."""
	faculty = frappe.cache.get_value(_key()) if _has_session() else None
	if _has_session():
		frappe.cache.delete_value(_key())
	frappe.local.flags.slcm_view_as_faculty = None
	return f"/app/faculty/{faculty}" if faculty else "/app/faculty"


def viewed_faculty() -> str | None:
	"""The Faculty this session is viewing, or None. Checked once per request."""
	flags = frappe.local.flags
	if "slcm_view_as_faculty" not in flags:
		faculty = frappe.cache.get_value(_key()) if _has_session() else None
		flags.slcm_view_as_faculty = faculty if faculty and can_view_as(faculty) else None
	return flags.slcm_view_as_faculty


def faculty_user(faculty: str) -> str | None:
	"""The portal login of `faculty` (its User, else the email the portal matches on)."""
	row = frappe.db.get_value("Faculty", faculty, ["user_id", "official_email_id", "email"], as_dict=True)
	if not row:
		return None
	for login in (row.user_id, row.official_email_id, row.email):
		if login and frappe.db.exists("User", login):
			return login
	return None


def portal_user() -> str:
	"""Whose account the Faculty Portal acts for: the viewed faculty member's login ("Guest" when
	they have none), else the session user."""
	faculty = viewed_faculty()
	if faculty:
		return faculty_user(faculty) or "Guest"
	return frappe.session.user


def block_personal_settings():
	"""Refuse a change to the faculty member's own account while viewing their portal."""
	if viewed_faculty():
		frappe.throw(_(PERSONAL_SETTINGS_CLOSED), frappe.PermissionError)


def can_view_as(faculty: str) -> bool:
	"""May the session user view `faculty`'s portal: a System User who may edit that Faculty."""
	user = frappe.session.user
	if not faculty or user == "Guest" or not isinstance(faculty, str):
		return False
	if frappe.get_cached_value("User", user, "user_type") != "System User":
		return False
	if not frappe.db.exists("Faculty", faculty):
		return False
	return bool(frappe.has_permission("Faculty", "write", doc=faculty, user=user))


def _has_session() -> bool:
	return frappe.session.user != "Guest" and bool(getattr(frappe.session, "sid", None))


def _key() -> str:
	return CACHE_PREFIX + frappe.session.sid
