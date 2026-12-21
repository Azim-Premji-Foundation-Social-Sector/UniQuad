# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT verifiers see only the candidates assigned to them.

A user is "verifier-scoped" when CLAT Document Verifier (the verifiers' role, for interview and document
verifiers alike, see spec/admission/clat_admission.md) is their only CLAT role. AAD Staff is the Academics
staff role and gives no CLAT access. Role names are used here on purpose: this is an "own records only"
boundary the permission table cannot express. Office roles (and System Manager) keep full access
through the normal DocPerms. Assigned = Lead Verifier, an Interview Verifier or the Document Verifier.
"""

import frappe

CANDIDATE = "CLAT Admission Candidate"
VERIFIER_ROLE = "CLAT Document Verifier"
# Full access to everything CLAT. Named here because it must never be verifier-scoped and it acts as a
# Correction Reviewer and change-request approver (approval chains defined around roles).
CLAT_ADMIN_ROLE = "CLAT Admin"
# roles with the round / candidate DocPerms for the whole process (not scoped)
OFFICE_ROLES = {
	"System Manager",
	"Administrator",
	"Admission Admin",
	"Admission Manager",
	"AAD",
	"Admission Officer",
	"slcm_FINO Officer",
	CLAT_ADMIN_ROLE,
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
		f"(`tab{CANDIDATE}`.`verifier` = {u} or `tab{CANDIDATE}`.`document_verifier` = {u} or exists (select 1 from `tabCLAT Verifier` v "
		f"where v.parent = `tab{CANDIDATE}`.`name` and v.parenttype = {frappe.db.escape(CANDIDATE)} "
		f"and v.parentfield = 'interview_verifiers' and v.`user` = {u}))"
	)


def candidate_has_permission(doc, ptype=None, user=None) -> bool:
	"""Single-record check (form, API). True for everyone not scoped (the DocPerms decide)."""
	user = user or frappe.session.user
	if not is_verifier_scoped(user):
		return True
	if user in (doc.get("verifier"), doc.get("document_verifier")):
		return True
	return any(r.user == user for r in doc.get("interview_verifiers") or [])


# The second check of a verifier's correction request is an approval step of its own: the role is
# named here on purpose (the approval chain is defined around it). System Manager stays able to act.
CORRECTION_REVIEWER_ROLE = "CLAT Correction Reviewer"


def can_review_corrections(user: str | None = None, round_name: str | None = None) -> bool:
	"""Reviewer of a correction request. With a round: when the round lists Correction Reviewers,
	only those people (and System Manager); an empty list = anyone with the role. CLAT Admin counts as
	having the role (the round's list still applies)."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	roles = set(frappe.get_roles(user))
	if "System Manager" in roles:
		return True
	if not roles & {CORRECTION_REVIEWER_ROLE, CLAT_ADMIN_ROLE}:
		return False
	if round_name is None:
		return True
	from slcm.admission.clat import verifier_team

	team = verifier_team(round_name, "review")
	return not team or user in team


def may_review_own_request(user: str | None = None) -> bool:
	"""The second check is a different person, except for the site's administrators: Administrator and
	System Manager may decide their own correction request (named on purpose: an admin override of the
	approval chain). The decision is logged with their name like any other."""
	user = user or frappe.session.user
	return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def correction_reviewers(round_name: str | None) -> list[str]:
	"""Who gets the review to-do: the round's Correction Reviewers, else everyone with the role."""
	from slcm.admission.clat import verifier_team

	team = verifier_team(round_name, "review")
	if team:
		return team
	return frappe.get_all(
		"Has Role",
		filters={"role": CORRECTION_REVIEWER_ROLE, "parenttype": "User"},
		pluck="parent",
		distinct=True,
	)
