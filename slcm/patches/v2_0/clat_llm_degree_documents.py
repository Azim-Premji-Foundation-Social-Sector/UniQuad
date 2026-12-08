# Copyright (c) 2026, TFSS and contributors
"""CLAT LL.M. documents (2026-12-07): LL.M. candidates must have completed a law undergraduate degree.

Settings: the combined "LLB Degree Certificate and Marksheet" row and the "LLB Undertaking" row are
switched off (uploads under them stay on the candidates), and three rows are added after them:
LLB Degree Certificate / LLB Provisional Degree Certificate (by the candidate's choice) and LLB
Transcript / Consolidated Marksheets (always). LL.M. candidates not yet verified get their document
list rebuilt. Safe to run again and on sites with no CLAT data.
"""

import frappe

SETTINGS = "CLAT Admission Settings"
CANDIDATE = "CLAT Admission Candidate"
RETIRED = ("LLB Degree Certificate and Marksheet", "LLB Undertaking")
NEW_ROWS = (
	"LLB Degree Certificate",
	"LLB Provisional Degree Certificate",
	"LLB Transcript / Consolidated Marksheets",
)
NOT_YET_VERIFIED = (
	"Allotted",
	"Form Sent",
	"Form Submitted",
	"Interview Scheduled",
	"Returned for Correction",
)


def execute():
	if not frappe.db.has_column(CANDIDATE, "llb_certificate_type"):
		return
	from slcm.admission.clat.defaults import DOCUMENT_REQUIREMENTS

	settings = frappe.get_single(SETTINGS)
	if not settings.document_requirements:
		return  # a new site gets the defaults (with the new rows) from clat_admission_defaults
	defaults = {r[0]: r for r in DOCUMENT_REQUIREMENTS}
	existing = {r.document_type for r in settings.document_requirements}
	rows = []
	for row in settings.document_requirements:
		if row.document_type in RETIRED:
			row.enabled = 0
		rows.append(row)
		if row.document_type == RETIRED[-1]:
			for name in NEW_ROWS:
				if name not in existing:
					doc_type, applies_to, when, mandatory, guidance = defaults[name]
					rows.append(
						frappe._dict(
							doctype="CLAT Document Requirement",
							enabled=1,
							document_type=doc_type,
							applies_to=applies_to,
							applies_when=when,
							is_mandatory=mandatory,
							guidance=guidance,
						)
					)
	settings.set("document_requirements", rows)
	if not any(r.document_type == NEW_ROWS[0] for r in settings.document_requirements):
		for name in NEW_ROWS:  # the undertaking row was deleted by the office: add at the end
			doc_type, applies_to, when, mandatory, guidance = defaults[name]
			settings.append(
				"document_requirements",
				{
					"document_type": doc_type,
					"applies_to": applies_to,
					"applies_when": when,
					"is_mandatory": mandatory,
					"guidance": guidance,
				},
			)
	settings.flags.ignore_permissions = True  # settings fix from a patch
	settings.save()

	for name in frappe.get_all(
		CANDIDATE, filters={"programme_level": "PG", "status": ["in", NOT_YET_VERIFIED]}, pluck="name"
	):
		doc = frappe.get_doc(CANDIDATE, name)
		doc.flags.ignore_permissions = True  # data fix from a patch
		doc.flags.ignore_mandatory = True
		doc.save()
