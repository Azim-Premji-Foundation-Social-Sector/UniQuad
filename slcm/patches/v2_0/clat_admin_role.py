"""Create the CLAT Admin role before the CLAT DocTypes sync (their permissions name it).
Idempotent; the role is also shipped in fixtures/role.json."""

import frappe


def execute():
	if frappe.db.exists("Role", "CLAT Admin"):
		return
	frappe.get_doc({"doctype": "Role", "role_name": "CLAT Admin", "desk_access": 1}).insert(
		ignore_permissions=True  # system action: install a shipped role
	)
