"""Who receives a notification, worked out on the server from existing SLCM records.

	students  Student Master.user (active students)
	parents   Student Parent.email of the student -> the enabled User with that email
	faculty   Faculty.user_id (active faculty)

Every list ends in portal_users(): enabled users who may open that portal (Roles & Permissions >
Portals). Recipient ids from a browser are never used as they are.

These are internal lookups (frappe.get_all): the caller is a system event or a Notification
Manager, and the result only decides who gets a message.
"""

import frappe

from slcm.notifications.constants import AUDIENCE_DOCTYPES, AUDIENCES_BY_PORTAL


def _unique(values):
	return list(dict.fromkeys(v for v in values if v))


# ── Students ────────────────────────────────────────────────────────────────


def active_students(filters: dict | None = None) -> list[str]:
	f = {"student_status": "Active"}
	f.update(filters or {})
	return frappe.get_all("Student Master", filters=f, pluck="name")


def students_in_classes(class_filters: dict) -> list[str]:
	"""Students enrolled in the Classes matching `class_filters` (e.g. {"course": ["in", [...]]})."""
	classes = frappe.get_all("Classes", filters=class_filters, pluck="name")
	if not classes:
		return []
	enrollments = frappe.get_all(
		"Class Enrolled Student",
		filters={"parent": ["in", classes], "parenttype": "Classes", "status": "Enrolled"},
		pluck="student_enrollment",
	)
	enrollments = _unique(enrollments)
	if not enrollments:
		return []
	return _unique(
		frappe.get_all("Student Enrollment", filters={"name": ["in", enrollments]}, pluck="student")
	)


def student_users(students: list[str]) -> list[str]:
	students = _unique(students)
	if not students:
		return []
	return _unique(frappe.get_all("Student Master", filters={"name": ["in", students]}, pluck="user"))


def parent_users(students: list[str]) -> list[str]:
	"""Users of the parents listed on these students (Student Master > Parent Details)."""
	students = _unique(students)
	if not students:
		return []
	emails = _unique(
		(e or "").strip().lower()
		for e in frappe.get_all(
			"Student Parent",
			filters={"parent": ["in", students], "parenttype": "Student Master"},
			pluck="email",
		)
	)
	if not emails:
		return []
	return _unique(frappe.get_all("User", filters={"email": ["in", emails], "enabled": 1}, pluck="name"))


def wards_of(user: str) -> list[str]:
	"""Student Master names the parent `user` is listed on."""
	from slcm.slcm.utils.parent_portal import get_parent_wards

	email = frappe.db.get_value("User", user, "email") or user
	return get_parent_wards(email) or []


# ── Faculty ─────────────────────────────────────────────────────────────────


def faculty_users(faculty: list[str] | None = None, departments: list[str] | None = None) -> list[str]:
	f = {"status": "Active", "user_id": ["is", "set"]}
	if faculty is not None:
		if not faculty:
			return []
		f["name"] = ["in", [str(x) for x in faculty]]
	if departments is not None:
		if not departments:
			return []
		f["department"] = ["in", departments]
	return _unique(frappe.get_all("Faculty", filters=f, pluck="user_id"))


def class_faculty_users(class_name: str) -> list[str]:
	from slcm.slcm.doctype.classes.class_faculty import class_faculty

	faculty = class_faculty(class_name)
	return faculty_users(faculty) if faculty else []


# ── Filter ──────────────────────────────────────────────────────────────────


def portal_users(users, portal: str) -> list[str]:
	"""Enabled users allowed into `portal`, in one query each (thousands of recipients)."""
	from slcm.utils.portal_access import get_portal_roles

	users = [u for u in _unique(users) if u not in ("Guest", "Administrator")]
	if not users:
		return []
	enabled = set(frappe.get_all("User", filters={"name": ["in", users], "enabled": 1}, pluck="name"))
	roles = get_portal_roles().get(portal) or []
	if not roles:
		return []
	allowed = (
		set(
			frappe.get_all(
				"Has Role",
				filters={"parent": ["in", list(enabled)], "parenttype": "User", "role": ["in", roles]},
				pluck="parent",
			)
		)
		if enabled
		else set()
	)
	return [u for u in users if u in allowed]


# ── Portal Push Message audiences ───────────────────────────────────────────


def resolve_audience(portal: str, audience: str, targets: list[str]) -> list[str]:
	"""Users of `portal` for a Portal Push Message audience and its target names."""
	if audience not in AUDIENCES_BY_PORTAL.get(portal, ()):
		frappe.throw(frappe._("{0} can't be used for the {1} portal.").format(audience, portal))
	if AUDIENCE_DOCTYPES[audience] and not targets:
		return []

	if audience == "Users":
		return portal_users(targets, portal)

	if portal == "faculty":
		if audience == "All":
			users = faculty_users()
		elif audience == "Departments":
			users = faculty_users(departments=targets)
		else:  # Faculty Members
			users = faculty_users(faculty=targets)
		return portal_users(users, portal)

	# Student and parent audiences start from students
	if audience == "All":
		students = active_students()
	elif audience == "Programmes":
		students = active_students({"programme_of_study": ["in", targets]})
	elif audience == "Batches":
		students = active_students({"batch": ["in", targets]})
	elif audience == "Courses":
		students = students_in_classes({"course": ["in", targets]})
	elif audience == "Academic Years":
		students = students_in_classes({"academic_year": ["in", targets]})
	else:  # Students
		students = targets
	users = parent_users(students) if portal == "parent" else student_users(students)
	return portal_users(users, portal)
