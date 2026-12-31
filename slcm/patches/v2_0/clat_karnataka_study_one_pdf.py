# Copyright (c) 2026, TFSS and contributors
"""CLAT Karnataka Study Certificate as one PDF (2026-12-21).

Candidates combine all their Karnataka study certificates into one PDF and upload that one file (the
portal now accepts only a PDF for this document). This updates the document's guidance in CLAT
Admission Settings and the copies on candidates' document rows, but only where the guidance is still
the old default text: an admin's own wording is kept.

Safe to run again (the old text is gone after the first run) and on sites with no CLAT data.
"""

import frappe

DOC = "Karnataka Study Certificate"
OLD = (
	"Required for a Karnataka Student seat (e.g. GC-KA, OBC-KA, SC-KA, ST-KA, EWS-KA, KA-Students). Study "
	"certificate(s) from duly recognised and affiliated schools/colleges showing at least seven years of study "
	"in Karnataka; one file may combine several certificates. A domicile certificate is not accepted."
)


def execute():
	if not frappe.db.table_exists("CLAT Document Requirement"):
		return
	from slcm.admission.clat.defaults import DOCUMENT_REQUIREMENTS

	new = next(r[4] for r in DOCUMENT_REQUIREMENTS if r[0] == DOC)
	for doctype in ("CLAT Document Requirement", "CLAT Candidate Document"):
		if not frappe.db.table_exists(doctype):
			continue
		t = frappe.qb.DocType(doctype)
		(frappe.qb.update(t).set(t.guidance, new).where((t.document_type == DOC) & (t.guidance == OLD)).run())
	frappe.clear_document_cache("CLAT Admission Settings", "CLAT Admission Settings")
