"""Finance items (2026-12-13): the "Offline Payment Not Accepted" mail template, and the University
Financial Aid taken off the fee of unpaid candidates whose aid is already approved. Safe to run twice."""

import frappe

CANDIDATE = "CLAT Admission Candidate"


def execute():
	if not frappe.db.table_exists(CANDIDATE):
		return
	for dt in ("clat_admission_candidate", "clat_admission_settings", "clat_offline_payment"):
		frappe.reload_doc("admission", "doctype", dt)
	from slcm.admission.clat.defaults import apply_defaults

	apply_defaults()
	for name in frappe.get_all(
		CANDIDATE,
		filters={
			"financial_aid_status": "Approved",
			"university_fee_status": ["!=", "Paid"],
			"financial_aid_amount": [">", 0],
		},
		pluck="name",
	):
		doc = frappe.get_doc(CANDIDATE, name)
		doc.compute_fee(silent=True)
		doc.db_set(
			{"less_financial_aid": doc.less_financial_aid, "net_fee_payable": doc.net_fee_payable},
			update_modified=False,
		)
