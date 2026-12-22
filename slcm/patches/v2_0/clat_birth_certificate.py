# Copyright (c) 2026, TFSS and contributors
"""CLAT Birth Certificate (2026-12-21).

Some state boards do not print the date of birth on the Class X marks card. The form now asks every
candidate "Is your date of birth mentioned on your Class X marks card?"; a No makes the Birth
Certificate a required document. This adds the "Birth Certificate" document row (Required When:
DOB not on Class X Marksheet) right after the Class X Marksheet row.

Candidates are not re-saved: none has answered the new question yet, so the row applies to nobody
until they do. Safe to run again (adds the row only when no row of that name exists, even a
disabled one) and on sites with no CLAT data. A new site gets the row with the defaults.
"""

import frappe

SETTINGS = "CLAT Admission Settings"
CANDIDATE = "CLAT Admission Candidate"
ROW = "Birth Certificate"
AFTER = "Class X Marksheet"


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
	# after the last Class X Marksheet row (there is one per programme since 2026-12-22)
	at = max((i + 1 for i, r in enumerate(rows) if r.document_type == AFTER), default=len(rows))
	rows.insert(at, new)
	settings.set("document_requirements", rows)
	for idx, r in enumerate(settings.document_requirements, start=1):
		r.idx = idx  # rows keep their stored idx otherwise, and the list is read back by idx
	settings.flags.ignore_permissions = True  # settings fix from a patch
	settings.save()
