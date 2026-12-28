"""CLAT allotment fields are read-only for verifiers: permission level 2 (2026-12-28).

The Consortium's allotment data on a candidate (round, admit card, application number, CLAT rank,
category, allotted category, horizontal category, PwD, Karnataka) drives fees and seats. Those fields
now sit at permlevel 2 in the DocType JSON, with write for the roles that edit candidates and read
only for CLAT Document Verifier and CLAT Correction Reviewer. Who may change them is then a normal
Role Permissions Manager setting (CLAT Admission Candidate, level 2).

A site with Custom DocPerm rows for the candidate ignores the JSON rules, so level 2 would have no
rule there and nobody could edit the fields. This patch adds the level-2 rules on such a site with
Frappe's own permission helpers: every role that can read the candidate at level 0 gets read at
level 2, and write too when it writes at level 0 (except the two verifier roles). Roles that already
have a level-2 rule are left as the site set them. Idempotent; nothing to do on a site without
Custom DocPerm for the candidate.
"""

import frappe
from frappe.permissions import add_permission, update_permission_property

CANDIDATE = "CLAT Admission Candidate"
LEVEL = 2
# verifiers check the allotment; they don't change it (the office does)
READ_ONLY_ROLES = {"CLAT Document Verifier", "CLAT Correction Reviewer"}


def execute():
	if not frappe.db.exists("Custom DocPerm", {"parent": CANDIDATE}):
		return  # the DocType JSON rules apply
	have = set(
		frappe.get_all("Custom DocPerm", filters={"parent": CANDIDATE, "permlevel": LEVEL}, pluck="role")
	)
	level0 = frappe.get_all(
		"Custom DocPerm",
		filters={"parent": CANDIDATE, "permlevel": 0, "if_owner": 0, "read": 1},
		fields=["role", "write"],
	)
	for row in level0:
		if row.role in have:
			continue
		add_permission(CANDIDATE, row.role, permlevel=LEVEL, ptype="read")
		if row.write and row.role not in READ_ONLY_ROLES:
			update_permission_property(CANDIDATE, row.role, LEVEL, "write", 1, validate=False)
		have.add(row.role)
	frappe.clear_cache(doctype=CANDIDATE)
