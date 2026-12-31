# Copyright (c) 2026, TFSS and contributors
"""CLAT form changes (2026-12-07):

- the Class XII Appearing document is now "Class XII Declaration and Signed Undertaking (Annexure-I)"
  (Settings requirement row and every candidate's document row are renamed; files are kept);
- Class XII status defaults to Passed, so the Class XII Marksheet becomes mandatory for candidates
  who have not answered yet;
- the University Fee leaves out the Housing Fee unless the candidate opts for accommodation, so
  every unpaid candidate's fee is recalculated.

Safe to run again and on sites with no CLAT data.
"""

import frappe

OLD = "Class XII Declaration (Annexure-I)"
NEW = "Class XII Declaration and Signed Undertaking (Annexure-I)"
GUIDANCE = (
	"Only if Class XII is Appearing: the Annexure-I declaration with your signed undertaking, as one file. "
	"Admission stays provisional until the marksheet is submitted by the Class XII deadline."
)
CANDIDATE = "CLAT Admission Candidate"


def execute():
	if not frappe.db.table_exists("CLAT Admission Candidate") or not frappe.db.has_column(
		CANDIDATE, "housing_fee"
	):
		return
	frappe.db.set_value(
		"CLAT Document Requirement",
		{"parent": "CLAT Admission Settings", "document_type": OLD},
		{"document_type": NEW, "guidance": GUIDANCE},
	)
	frappe.db.set_value("CLAT Candidate Document", {"document_type": OLD}, "document_type", NEW)

	# default Class XII to Passed (rebuilds the document list) and recalculate unpaid fees
	names = frappe.get_all(
		CANDIDATE,
		filters={"university_fee_status": ["!=", "Paid"]},
		pluck="name",
	)
	names += frappe.get_all(
		CANDIDATE,
		filters={"class_xii_status": ["in", ["", None]], "university_fee_status": "Paid"},
		pluck="name",
	)
	for name in dict.fromkeys(names):
		doc = frappe.get_doc(CANDIDATE, name)
		doc.flags.ignore_permissions = True  # data fix from a patch
		doc.flags.ignore_mandatory = True  # older imports may miss fields the form asks later
		doc.save()
