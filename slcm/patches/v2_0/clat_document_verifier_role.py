"""CLAT verifiers get their own role, CLAT Document Verifier, in place of AAD Staff.

AAD Staff is the Academics staff role (Timetable, Attendance, Course, ...): it no longer gives CLAT
access. The CLAT DocTypes, reports, dashboard page and desktop icon ship the new role in their JSON;
this patch moves what lives in the database:

1. Creates the role (the fixtures sync runs after the patches).
2. Gives it to every AAD Staff user who verifies CLAT candidates today: in a round's Interview or
   Document Verifiers team, on an interview slot, or assigned on a candidate. They keep AAD Staff
   (it is their Academics role) and keep the same CLAT access as before.
3. A site that customised permissions (Custom DocPerm on a CLAT DocType, Custom Role on a CLAT report
   or the dashboard page): the AAD Staff rules there move to the new role.

Idempotent, and does nothing on a site without CLAT data.
"""

import frappe

OLD = "AAD Staff"
NEW = "CLAT Document Verifier"
CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"


def execute():
	if not frappe.db.exists("Role", NEW):
		frappe.get_doc({"doctype": "Role", "role_name": NEW, "desk_access": 1}).insert(
			ignore_permissions=True  # system action: install a shipped role
		)
	_grant_to_current_verifiers()
	_move_custom_docperms()
	_move_custom_roles()


def current_verifiers() -> set[str]:
	"""Users named as a CLAT interview or document verifier anywhere."""
	from slcm.admission.clat import parse_verifiers

	users = set()
	if frappe.db.table_exists("CLAT Verifier"):
		users.update(
			frappe.get_all(
				"CLAT Verifier",
				filters={
					"parenttype": ["in", [ROUND, CANDIDATE, "CLAT Programme"]],
					# correction reviewers have their own role (CLAT Correction Reviewer)
					"parentfield": [
						"in",
						["interview_verifier_team", "document_verifier_team", "interview_verifiers"],
					],
				},
				pluck="user",
			)
		)
	if frappe.db.table_exists("CLAT Interview Slot"):
		for v in frappe.get_all("CLAT Interview Slot", filters={"verifier": ["is", "set"]}, pluck="verifier"):
			users.update(parse_verifiers(v))
	if frappe.db.table_exists(CANDIDATE):
		for field in ("verifier", "document_verifier"):
			if frappe.db.has_column(CANDIDATE, field):
				users.update(frappe.get_all(CANDIDATE, filters={field: ["is", "set"]}, pluck=field))
	return {u for u in users if u and u not in ("Administrator", "Guest")}


def _grant_to_current_verifiers():
	verifiers = current_verifiers()
	if not verifiers:
		return
	had_old = set(
		frappe.get_all(
			"Has Role",
			filters={"parenttype": "User", "role": OLD, "parent": ["in", list(verifiers)]},
			pluck="parent",
		)
	)
	for user in sorted(had_old):
		if not frappe.db.get_value("User", user, "enabled"):
			continue
		u = frappe.get_doc("User", user)
		if NEW in [r.role for r in u.roles]:
			continue
		u.flags.ignore_permissions = True  # system action: role migration
		u.add_roles(NEW)


def _move_custom_docperms():
	doctypes = frappe.get_all("DocType", filters={"name": ["like", "CLAT %"], "istable": 0}, pluck="name")
	for row in frappe.get_all(
		"Custom DocPerm",
		filters={"parent": ["in", doctypes], "role": OLD},
		fields=["name", "parent", "permlevel"],
	):
		if frappe.db.exists(
			"Custom DocPerm", {"parent": row.parent, "role": NEW, "permlevel": row.permlevel}
		):
			frappe.delete_doc("Custom DocPerm", row.name, ignore_permissions=True)  # system action
		else:
			frappe.db.set_value("Custom DocPerm", row.name, "role", NEW)
		frappe.clear_cache(doctype=row.parent)


def _move_custom_roles():
	reports = frappe.get_all("Report", filters={"name": ["like", "CLAT %"]}, pluck="name")
	pages = frappe.get_all("Page", filters={"name": ["like", "clat-%"]}, pluck="name")
	names = set()
	if reports:
		names.update(frappe.get_all("Custom Role", filters={"report": ["in", reports]}, pluck="name"))
	if pages:
		names.update(frappe.get_all("Custom Role", filters={"page": ["in", pages]}, pluck="name"))
	for name in sorted(names):
		doc = frappe.get_doc("Custom Role", name)
		roles = [r.role for r in doc.roles]
		if OLD not in roles:
			continue
		doc.set("roles", [r for r in doc.roles if r.role != OLD])
		if NEW not in roles:
			doc.append("roles", {"role": NEW})
		doc.save(ignore_permissions=True)  # system action: role migration
