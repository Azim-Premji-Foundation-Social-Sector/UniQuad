"""CLAT Admin: full access to everything CLAT, and files stuck as "uploader only" made viewable.

1. The CLAT DocTypes ship the CLAT Admin permissions in their JSON. A site that customised a DocType's
   permissions (Custom DocPerm) ignores the JSON ones: copy the shipped CLAT Admin rules there too.
2. Email Template (the office app's Mail Templates) is a Frappe DocType: give CLAT Admin read, write
   and create on it.
3. Files uploaded into a candidate's (or Settings') child-table rows from the staff app were never
   attached to the record, so only the uploader could open them (403 for everyone else): attach them.

Idempotent, and does nothing on a site without CLAT data.
"""

import frappe
from frappe.permissions import add_permission, update_permission_property

ROLE = "CLAT Admin"
RIGHTS = ("read", "write", "create", "delete", "report", "export", "print", "email", "share")


def execute():
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(
			ignore_permissions=True  # system action: install a shipped role
		)
	_copy_shipped_rules_to_custom_perms()
	_email_template_access()
	_attach_stuck_files()


def _copy_shipped_rules_to_custom_perms():
	doctypes = frappe.get_all("DocType", filters={"name": ["like", "CLAT %"], "istable": 0}, pluck="name")
	for dt in [*doctypes, "SLCM Payment Request"]:
		if not frappe.db.exists("Custom DocPerm", {"parent": dt}):
			continue  # the shipped JSON rules apply
		for rule in frappe.get_all("DocPerm", filters={"parent": dt, "role": ROLE}, fields=["*"]):
			if frappe.db.exists("Custom DocPerm", {"parent": dt, "role": ROLE, "permlevel": rule.permlevel}):
				continue
			doc = frappe.new_doc("Custom DocPerm")
			for f in ("permlevel", "if_owner", "select", "import", "submit", "cancel", "amend", *RIGHTS):
				doc.set(f, rule.get(f))
			doc.update({"parent": dt, "parenttype": "DocType", "parentfield": "permissions", "role": ROLE})
			doc.insert(ignore_permissions=True)  # system action: permission setup
		frappe.clear_cache(doctype=dt)


def _email_template_access():
	if not frappe.db.exists("Custom DocPerm", {"parent": "Email Template", "role": ROLE, "permlevel": 0}):
		add_permission("Email Template", ROLE, 0)
	for ptype in ("read", "write", "create", "report", "export", "print", "email", "share"):
		update_permission_property("Email Template", ROLE, 0, ptype, 1, validate=False)
	frappe.clear_cache(doctype="Email Template")


def _attach_stuck_files():
	from slcm.admission.clat.documents import attach_child_files

	stuck = set(
		frappe.get_all(
			"File",
			filters={"attached_to_doctype": ("is", "not set"), "is_folder": 0, "is_private": 1},
			pluck="file_url",
		)
	)
	if not stuck:
		return
	parents = set()
	for child, field in (
		("CLAT Candidate Document", "file"),
		("CLAT Document Version", "file"),
		("CLAT Undertaking Response", "signed_file"),
	):
		for r in frappe.get_all(
			child,
			filters={"parenttype": "CLAT Admission Candidate", field: ["is", "set"]},
			fields=["parent", f"{field} as url"],
		):
			if r.url in stuck:
				parents.add(r.parent)
	for name in sorted(parents):
		if frappe.db.exists("CLAT Admission Candidate", name):
			attach_child_files(frappe.get_doc("CLAT Admission Candidate", name), owner_only=False)
	if frappe.db.exists("DocType", "CLAT Admission Settings"):
		attach_child_files(frappe.get_single("CLAT Admission Settings"), owner_only=False)
