# Copyright (c) 2026, TFSS and contributors
"""CLAT Class XII Marksheet per programme (2026-12-21).

The Class XII Marksheet guidance "Candidates who took Class XII in the previous year or earlier must
upload the marksheet. DigiLocker copy accepted." is about BA LLB admission and does not apply to LL.M.
The one row for both programmes becomes a BA LLB row (same guidance) and an LL.M. row without
guidance right after it. LL.M. candidates' Class XII Marksheet rows lose the guidance too.

Only a row still on the default guidance is split (an admin's own wording is left as it is). Safe to
run again (no "Both" row is left after the first run) and on sites with no CLAT data.
"""

import frappe

SETTINGS = "CLAT Admission Settings"
CANDIDATE = "CLAT Admission Candidate"
DOC = "Class XII Marksheet"
OLD = (
	"Candidates who took Class XII in the previous year or earlier must upload the marksheet. "
	"DigiLocker copy accepted."
)


def execute():
	split(DOC, OLD)


def split(doc: str, old: str):
	"""Turn the one "Both" row of `doc` still on the default guidance `old` into a UG row (same
	guidance) and a PG row right after it with the PG defaults; PG candidates' rows take the PG
	guidance. Also used by clat_class_x_marksheet_per_programme."""
	if not frappe.db.table_exists(CANDIDATE):
		return
	from slcm.admission.clat.defaults import DOCUMENT_REQUIREMENTS

	settings = frappe.get_single(SETTINGS)
	rows = list(settings.document_requirements)
	at = next(
		(
			i
			for i, r in enumerate(rows)
			if r.document_type == doc and r.applies_to == "Both" and r.guidance == old
		),
		None,
	)
	if at is None:
		return
	_doc, _level, when, mandatory, guidance = next(
		r for r in DOCUMENT_REQUIREMENTS if r[0] == doc and r[1] == "PG"
	)
	rows[at].applies_to = "UG"
	rows.insert(
		at + 1,
		frappe._dict(
			doctype="CLAT Document Requirement",
			enabled=rows[at].enabled,
			document_type=doc,
			applies_to="PG",
			applies_when=when,
			is_mandatory=mandatory,
			guidance=guidance,
		),
	)
	settings.set("document_requirements", rows)
	for idx, r in enumerate(settings.document_requirements, start=1):
		r.idx = idx  # rows keep their stored idx otherwise, and the list is read back by idx
	settings.flags.ignore_permissions = True  # settings fix from a patch
	settings.save()

	# LL.M. candidates: the copy of the guidance on their own row of this document
	pg = frappe.get_all(CANDIDATE, filters={"programme_level": "PG"}, pluck="name")
	if pg:
		t = frappe.qb.DocType("CLAT Candidate Document")
		(
			frappe.qb.update(t)
			.set(t.guidance, guidance)
			.where((t.parent.isin(pg)) & (t.document_type == doc) & (t.guidance == old))
			.run()
		)
