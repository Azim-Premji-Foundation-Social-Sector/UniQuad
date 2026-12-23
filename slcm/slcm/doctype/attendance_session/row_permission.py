# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Single-record access for the attendance doctypes, from their list rules.

hooks.py `permission_query_conditions` scopes the list views (slcm/permissions.py: faculty see only
the classes / students they teach). Without a matching `has_permission`, a faculty user could still
open or save any record by name (/api/resource/<doctype>/<name>). The controllers' has_permission
functions call `row_allowed`, which applies the very same list condition to the one record, so a
record is reachable by name exactly when it would show in the user's list.
"""

import frappe

# The list rules exist to scope these roles to their own classes / records. Any other role with
# DocPerm access (NLSIU Admin, Academics User, ...) is left to Role Permissions, as before the hook:
# the list rules return "1=0" for roles they do not name, which would otherwise lock them out.
SCOPED_ROLES = frozenset({"slcm_Faculty", "slcm_Student", "Student"})


def row_allowed(doc, user, query_conditions) -> bool:
	user = user or frappe.session.user
	if user != "Administrator" and not SCOPED_ROLES & set(frappe.get_roles(user)):
		return True

	condition = query_conditions(user)
	if not condition:
		# The list rule does not restrict this user (Administrator, System Manager, Registrar, AAD, ...)
		return True

	name = doc.get("name")
	if not name or not frappe.db.exists(doc.doctype, name):
		# Unsaved record: the DocType's create permission decides, as before; once saved, the rule applies.
		return True

	return bool(
		frappe.db.sql(
			f"SELECT `name` FROM `tab{doc.doctype}` WHERE `name` = %(name)s AND ({condition}) LIMIT 1",
			{"name": name},
		)
	)
