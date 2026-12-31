"""Student Course Marks: faculty see and change only the marks of courses they teach.

slcm_Faculty has read/write/create on Student Course Marks (the desk Course Results tools and the
portal's Grades page use it). Without these hooks a faculty member could open or edit any
student's marks through /api/resource or the desk, ignoring Access Result Settings. A user whose
marks access comes only from slcm_Faculty is limited to rows whose course + academic term match a
Classes record they teach (Classes.faculty). Users with any other role that has a permission on
Student Course Marks (System Manager, Academics User, AAD, Programme Chair, … including Custom
DocPerms) are not restricted. Hooks: permission_query_conditions + has_permission (slcm/hooks.py).
"""

import frappe

DOCTYPE = "Student Course Marks"
FACULTY_ROLE = "slcm_Faculty"


def _faculty_only(user):
	"""The user's Faculty name when slcm_Faculty is their only way into Student Course Marks, else None."""
	if not user or user == "Administrator":
		return None
	roles = set(frappe.get_roles(user))
	if FACULTY_ROLE not in roles:
		return None
	other = {p.role for p in frappe.get_meta(DOCTYPE).permissions if p.role != FACULTY_ROLE and p.read}
	if roles & other:
		return None
	return _faculty_of(user) or "__no_faculty__"


def _faculty_of(user):
	"""The user's own Faculty record (same matches as slcm.faculty_portal.identity, without the
	admin-preview fallback), cached per request."""
	cache = frappe.flags.setdefault("scm_perm_faculty", {})
	if user not in cache:
		name = None
		for field in ("user_id", "official_email_id", "email"):
			name = frappe.db.get_value("Faculty", {field: user}, "name")
			if name:
				break
		cache[user] = str(name) if name is not None else None
	return cache[user]


def query_conditions(user=None):
	user = user or frappe.session.user
	faculty = _faculty_only(user)
	if not faculty:
		return ""
	return (
		"exists (select 1 from `tabClasses` fpc"
		" join `tabClass Faculty` fpcf on fpcf.parent = fpc.name"
		" and fpcf.parenttype = 'Classes' and fpcf.parentfield = 'faculty'"
		f" where fpcf.faculty = {frappe.db.escape(faculty)}"
		" and fpc.course = `tabStudent Course Marks`.course"
		" and ifnull(fpc.academic_term, '') = ifnull(`tabStudent Course Marks`.academic_term, ''))"
	)


def has_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	faculty = _faculty_only(user)
	if not faculty:
		return True
	return bool(
		frappe.db.sql(
			"""select 1 from `tabClasses` c
			join `tabClass Faculty` cf on cf.parent = c.name
				and cf.parenttype = 'Classes' and cf.parentfield = 'faculty'
			where cf.faculty = %s and c.course = %s
			and ifnull(c.academic_term, '') = %s limit 1""",
			(faculty, doc.course, doc.academic_term or ""),
		)
	)
