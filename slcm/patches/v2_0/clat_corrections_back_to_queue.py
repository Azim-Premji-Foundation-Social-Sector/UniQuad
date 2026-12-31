# Copyright (c) 2026, TFSS and contributors
"""CLAT: candidates who already sent their corrections back (portal closed, documents waiting for the
office's check) leave "Documents Deficient" and return to the verification queue, as new submissions do."""

import frappe


def execute():
	for c in frappe.get_all(
		"CLAT Admission Candidate",
		filters={
			"status": "Documents Deficient",
			"portal_open_for_corrections": 0,
			"document_verification_status": "Pending",
			"form_submitted_on": ["is", "set"],
		},
		fields=["name", "interview_date"],
	):
		frappe.db.set_value(
			"CLAT Admission Candidate",
			c.name,
			"status",
			"Interview Scheduled" if c.interview_date else "Form Submitted",
			update_modified=False,
		)
