# Copyright (c) 2026, TFSS and contributors
"""CLAT LL.M. Annexure-I declaration (2026-12-21).

LL.M. candidates whose LL.B. result is awaited may now be admitted provisionally on the Annexure-I
declaration (LLB Result: Awaiting Result (Undertaking)), as BA LLB candidates are on Class XII. This
adds the document row "LLB Declaration and Signed Undertaking (Annexure-I)" (Required When: LLB
Awaiting Result) right after "LLB Transcript / Consolidated Marksheets". The retired "LLB Undertaking"
row stays switched off.

Candidates are not re-saved: none is on Awaiting Result yet (the form did not offer it), so the row
applies to nobody until they choose it. Safe to run again (adds the row only when no row of that name
exists, even a disabled one) and on sites with no CLAT data. A new site gets the row with the defaults.
"""

import frappe

SETTINGS = "CLAT Admission Settings"
CANDIDATE = "CLAT Admission Candidate"
ROW = "LLB Declaration and Signed Undertaking (Annexure-I)"
AFTER = "LLB Transcript / Consolidated Marksheets"


def execute():
	if not frappe.db.table_exists(CANDIDATE):
		return
	from slcm.admission.clat.defaults import DOCUMENT_REQUIREMENTS

	settings = frappe.get_single(SETTINGS)
	if not settings.document_requirements:
		return  # defaults not applied yet: they include the row
	if any(r.document_type == ROW for r in settings.document_requirements):
		return
	doc_type, applies_to, when, mandatory, guidance = next(r for r in DOCUMENT_REQUIREMENTS if r[0] == ROW)
	new = frappe._dict(
		doctype="CLAT Document Requirement",
		enabled=1,
		document_type=doc_type,
		applies_to=applies_to,
		applies_when=when,
		is_mandatory=mandatory,
		guidance=guidance,
	)
	rows = list(settings.document_requirements)
	at = next((i + 1 for i, r in enumerate(rows) if r.document_type == AFTER), len(rows))
	rows.insert(at, new)
	settings.set("document_requirements", rows)
	for idx, r in enumerate(settings.document_requirements, start=1):
		r.idx = idx  # rows keep their stored idx otherwise, and the list is read back by idx
	settings.flags.ignore_permissions = True  # settings fix from a patch
	settings.save()
