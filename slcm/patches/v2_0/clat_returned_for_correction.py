# Copyright (c) 2026, TFSS and contributors
"""CLAT: "Deficient" is now "Returned for Correction" (2026-12-07).

- Candidate status "Documents Deficient", the candidate's document verification result "Deficient"
  and each document row's "Deficient" become "Returned for Correction".
- The mail template "CLAT - Document Deficiency" is renamed "CLAT - Returned for Correction"
  (CLAT Admission Settings follows the link); its subject and "deficiency" sentence are reworded
  where the office has not changed them.

Safe to run again and on sites with no CLAT data.
"""

import frappe

NEW = "Returned for Correction"
OLD_TEMPLATE = "CLAT - Document Deficiency"
NEW_TEMPLATE = "CLAT - Returned for Correction"
OLD_LINE = "The following deficiency was noted:"
NEW_LINE = "Your documents are returned for correction for the following reason(s):"
OLD_SUBJECT = "CLAT {{ round.clat_year }}: Documents required for your admission verification"
NEW_SUBJECT = "CLAT {{ round.clat_year }}: Documents returned for correction"


def execute():
	if frappe.db.table_exists("CLAT Admission Candidate"):
		frappe.db.set_value(
			"CLAT Admission Candidate",
			{"status": "Documents Deficient"},
			"status",
			NEW,
			update_modified=False,
		)
		frappe.db.set_value(
			"CLAT Admission Candidate",
			{"document_verification_status": "Deficient"},
			"document_verification_status",
			NEW,
			update_modified=False,
		)
	if frappe.db.table_exists("CLAT Candidate Document"):
		frappe.db.set_value(
			"CLAT Candidate Document",
			{"verification_status": "Deficient"},
			"verification_status",
			NEW,
			update_modified=False,
		)

	if frappe.db.exists("Email Template", OLD_TEMPLATE) and not frappe.db.exists(
		"Email Template", NEW_TEMPLATE
	):
		frappe.rename_doc("Email Template", OLD_TEMPLATE, NEW_TEMPLATE, force=True)
	if frappe.db.exists("Email Template", NEW_TEMPLATE):
		html = frappe.db.get_value("Email Template", NEW_TEMPLATE, "response_html") or ""
		if OLD_LINE in html:
			frappe.db.set_value(
				"Email Template", NEW_TEMPLATE, "response_html", html.replace(OLD_LINE, NEW_LINE)
			)
		if frappe.db.get_value("Email Template", NEW_TEMPLATE, "subject") == OLD_SUBJECT:
			frappe.db.set_value("Email Template", NEW_TEMPLATE, "subject", NEW_SUBJECT)
