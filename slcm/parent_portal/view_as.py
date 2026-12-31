"""View as Parent: a desk user opens the Parent Portal as one of a student's parents/guardians.

Works like View as Student (slcm.student_portal.view_as): the desk user stays signed in as
themselves, nothing logs in as the parent, so the parent gets no login, alert or notification.
The Parent Portal knows a parent only by the email on a Student Master's Parent Details, so the
view stores that email (and the student it was chosen from) against the desk user's session.

Every request checks again that the desk user may edit that Student Master and that the email
is still one of its parents/guardians.
"""

import frappe
from frappe import _

from slcm.student_portal.view_as import TTL_SECONDS, can_view_as

CACHE_PREFIX = "slcm:view_as_parent:"


@frappe.whitelist(methods=["GET"])
def get_parents(student: str) -> list[dict]:
	"""The parents/guardians of `student` that can be viewed (they need an email)."""
	if not can_view_as(student):
		frappe.throw(_("You are not permitted to view this student's portals."), frappe.PermissionError)
	rows = frappe.get_all(
		"Student Parent",
		filters={"parent": student, "parenttype": "Student Master"},
		fields=["first_name", "relation", "email"],
		order_by="idx",
	)
	return [
		{"name": (r.first_name or "").strip() or r.email, "relation": r.relation or "", "email": r.email or ""}
		for r in rows
	]


@frappe.whitelist(methods=["POST"])
def start(student: str, email: str) -> str:
	"""Show the Parent Portal as the parent with `email`. Returns the portal URL (on `student`)."""
	if not _may_view(student, email):
		frappe.throw(_("You are not permitted to view this parent's portal."), frappe.PermissionError)
	frappe.cache.set_value(_key(), {"student": student, "email": email}, expires_in_sec=TTL_SECONDS)
	return f"/parent-portal?ward={student}"


@frappe.whitelist(methods=["POST"])
def stop() -> str:
	"""End the parent view. Returns the desk URL of the student it was opened from."""
	view = frappe.cache.get_value(_key()) if _has_session() else None
	if _has_session():
		frappe.cache.delete_value(_key())
	frappe.local.flags.slcm_view_as_parent = None
	student = (view or {}).get("student")
	return f"/app/student-master/{student}" if student else "/app/student-master"


def viewed_parent() -> str | None:
	"""The parent email this session is viewing the Parent Portal as, or None. Checked once per request."""
	flags = frappe.local.flags
	if "slcm_view_as_parent" not in flags:
		view = frappe.cache.get_value(_key()) if _has_session() else None
		ok = isinstance(view, dict) and _may_view(view.get("student"), view.get("email"))
		flags.slcm_view_as_parent = view["email"] if ok else None
	return flags.slcm_view_as_parent


def _may_view(student: str, email: str) -> bool:
	if not email or not isinstance(email, str) or not can_view_as(student):
		return False
	return bool(
		frappe.db.exists("Student Parent", {"parent": student, "parenttype": "Student Master", "email": email})
	)


def _has_session() -> bool:
	return frappe.session.user != "Guest" and bool(getattr(frappe.session, "sid", None))


def _key() -> str:
	return CACHE_PREFIX + frappe.session.sid
