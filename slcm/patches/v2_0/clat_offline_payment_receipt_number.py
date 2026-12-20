"""CLAT Offline Payment.receipt_number (new): approved bank transfers of a candidate whose University Fee
is paid show the candidate's fee receipt number. Recomputed from the candidate, so safe to run again."""

import frappe


def execute():
	if not frappe.db.table_exists("CLAT Offline Payment") or not frappe.db.has_column(
		"CLAT Offline Payment", "receipt_number"
	):
		return
	from slcm.admission.doctype.clat_offline_payment.clat_offline_payment import sync_receipt_numbers

	# internal data fix: every transfer, whoever runs migrate
	for candidate in frappe.get_all("CLAT Offline Payment", distinct=True, pluck="candidate"):
		if candidate:
			sync_receipt_numbers(candidate)
