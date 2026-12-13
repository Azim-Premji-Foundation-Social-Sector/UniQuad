# Copyright (c) 2026, TFSS and contributors
"""CLAT documents follow the allotted seat (2026-12-07).

Caste / EWS certificates are asked for the vertical category of the seat allotted by the
Consortium (not the candidate's own category); the Karnataka Study Certificate and the Disability
Certificate for the horizontal reservation (Karnataka Student / PwD), in any combination.

- Settings: the requirement conditions get their new names (Category SC/ST/OBC -> Allotted SC/ST/OBC,
  EWS -> Allotted EWS, PwD -> Horizontal: PwD, Karnataka Student -> Horizontal: Karnataka Student),
  and the guidance of those certificates is updated where the office has not changed it.
- Candidates: "Allotted Seat" is filled for everyone; candidates not yet verified get their document
  list rebuilt (uploaded files are always kept).

Safe to run again and on sites with no CLAT data.
"""

import frappe

RENAMED = {
	"Category SC/ST/OBC": "Allotted SC/ST/OBC",
	"EWS": "Allotted EWS",
	"PwD": "Horizontal: PwD",
	"Karnataka Student": "Horizontal: Karnataka Student",
}
OLD_KA_GUIDANCE = (
	"From duly recognised and affiliated schools/colleges, showing at least seven years of study in Karnataka. "
	"A domicile certificate is not accepted."
)
NOT_YET_VERIFIED = (
	"Allotted",
	"Form Sent",
	"Form Submitted",
	"Interview Scheduled",
	"Returned for Correction",
)
CANDIDATE = "CLAT Admission Candidate"


def execute():
	if not frappe.db.table_exists(CANDIDATE) or not frappe.db.has_column(CANDIDATE, "seat_reservation"):
		return
	from slcm.admission.clat import seat_reservation
	from slcm.admission.clat.defaults import AUTHORITIES, DOCUMENT_REQUIREMENTS

	for old, new in RENAMED.items():
		frappe.db.set_value(
			"CLAT Document Requirement",
			{"parent": "CLAT Admission Settings", "applies_when": old},
			"applies_when",
			new,
			update_modified=False,
		)
	new_guidance = {doc_type: guidance for doc_type, _to, _when, _m, guidance in DOCUMENT_REQUIREMENTS}
	old_guidance = {
		"Caste Certificate (SC / ST / OBC-NCL)": new_guidance[
			"Caste Certificate (SC / ST / OBC-NCL)"
		].replace("Required when the allotted seat is SC, ST or OBC (not your own category). ", ""),
		"EWS Certificate": AUTHORITIES + " Must not be older than one year as on the reference date.",
		"Karnataka Study Certificate": OLD_KA_GUIDANCE,
	}
	for doc_type, old in old_guidance.items():
		frappe.db.set_value(
			"CLAT Document Requirement",
			{"parent": "CLAT Admission Settings", "document_type": doc_type, "guidance": old},
			"guidance",
			new_guidance[doc_type],
			update_modified=False,
		)
	frappe.clear_document_cache("CLAT Admission Settings", "CLAT Admission Settings")

	fields = [
		"name",
		"status",
		"allotted_category",
		"horizontal_category",
		"category",
		"is_pwd",
		"is_karnataka_student",
	]
	for row in frappe.get_all(CANDIDATE, fields=fields):
		if row.status in NOT_YET_VERIFIED:
			doc = frappe.get_doc(CANDIDATE, row.name)
			doc.flags.ignore_permissions = (
				True  # data fix from a patch; validate fills the seat and rebuilds documents
			)
			doc.flags.ignore_mandatory = True  # older imports may miss fields the form asks later
			doc.save()
		else:
			frappe.db.set_value(
				CANDIDATE, row.name, "seat_reservation", seat_reservation(row)["label"], update_modified=False
			)
