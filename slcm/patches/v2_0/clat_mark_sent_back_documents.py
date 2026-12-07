# Copyright (c) 2026, TFSS and contributors
"""CLAT: mark the documents already sent back for correction (Deficient, or required and missing) on
candidates waiting for corrections, so the portal lets them re-upload only those. Safe to run twice."""

import frappe


def execute():
	if not frappe.db.has_column("CLAT Candidate Document", "correction_requested"):
		return
	for parent in frappe.get_all("CLAT Admission Candidate", {"status": "Documents Deficient"}, pluck="name"):
		rows = frappe.get_all(
			"CLAT Candidate Document",
			filters={"parent": parent, "parenttype": "CLAT Admission Candidate"},
			fields=["name", "verification_status", "is_mandatory", "file", "correction_requested"],
		)
		if any(r.correction_requested for r in rows):
			continue
		for r in rows:
			if r.verification_status == "Deficient" or (r.is_mandatory and not r.file):
				frappe.db.set_value(
					"CLAT Candidate Document", r.name, "correction_requested", 1, update_modified=False
				)
