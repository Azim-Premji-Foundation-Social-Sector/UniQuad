# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT verifiers see only the candidates assigned to them.

A user is "verifier-scoped" when AAD Staff (the verifiers' role, see spec/admission/clat_admission.md)
is their only CLAT role. Role names are used here on purpose: this is an "own records only"
boundary the permission table cannot express. Office roles (and System Manager) keep full access
through the normal DocPerms. Assigned = Lead Verifier or one of the Interview Verifiers.
"""

import frappe

CANDIDATE = "CLAT Admission Candidate"
VERIFIER_ROLE = "AAD Staff"
# roles with the round / candidate DocPerms for the whole process (not scoped)
OFFICE_ROLES = {
	"System Manager",
	"Administrator",
	"Admission Admin",
	"Admission Manager",
	"AAD",
	"Admission Officer",
	"slcm_FINO Officer",
}


def is_verifier_scoped(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user in ("Administrator", "Guest"):
		return False
	roles = set(frappe.get_roles(user))
	return VERIFIER_ROLE in roles and not (roles & OFFICE_ROLES)


def candidate_query(user: str | None = None) -> str:
	"""List / report / get_list filter for CLAT Admission Candidate."""
	user = user or frappe.session.user
	if not is_verifier_scoped(user):
		return ""
	u = frappe.db.escape(user)
	return (
		f"(`tab{CANDIDATE}`.`verifier` = {u} or exists (select 1 from `tabCLAT Verifier` v "
		f"where v.parent = `tab{CANDIDATE}`.`name` and v.parenttype = {frappe.db.escape(CANDIDATE)} "
		f"and v.parentfield = 'interview_verifiers' and v.`user` = {u}))"
	)


def candidate_has_permission(doc, ptype=None, user=None) -> bool:
	"""Single-record check (form, API). True for everyone not scoped (the DocPerms decide)."""
	user = user or frappe.session.user
	if not is_verifier_scoped(user):
		return True
	if doc.get("verifier") == user:
		return True
	return any(r.user == user for r in doc.get("interview_verifiers") or [])
