# Copyright (c) 2026, TFSS and contributors
"""CLAT admit card undertaking (2026-12-11).

A candidate whose CLAT Admit Card is not signed by the invigilator signs and uploads an undertaking
(template linked from CLAT Admission Settings → Admit Card Undertaking Template URL). This adds the
optional document row "Undertaking: CLAT Admit Card not signed by the invigilator" right after the
admit card row, and gives candidates still filling the form (Allotted / Form Sent) the new row.

Safe to run again (adds the row only when no row of that name exists, even a disabled one) and on
sites with no CLAT data. A new site gets the row with the defaults (clat_admission_defaults).
"""

import frappe

SETTINGS = "CLAT Admission Settings"
CANDIDATE = "CLAT Admission Candidate"
ROW = "Undertaking: CLAT Admit Card not signed by the invigilator"
ADMIT_CARD = "CLAT Admit Card"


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
	at = next((i + 1 for i, r in enumerate(rows) if r.document_type.startswith(ADMIT_CARD)), len(rows))
	rows.insert(at, new)
	settings.set("document_requirements", rows)
	for idx, r in enumerate(settings.document_requirements, start=1):
		r.idx = idx  # rows keep their stored idx otherwise, and the list is read back by idx
	settings.flags.ignore_permissions = True  # settings fix from a patch
	settings.save()

	for name in frappe.get_all(
		CANDIDATE, filters={"status": ["in", ("Allotted", "Form Sent")]}, pluck="name"
	):
		doc = frappe.get_doc(CANDIDATE, name)
		doc.flags.ignore_permissions = True  # data fix from a patch
		doc.flags.ignore_mandatory = True
		doc.save()
