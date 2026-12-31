"""CLAT Offline Payments from before the University Bank Account field get the default account
(HDFC Bank General). Rejected payments never reached the University, so they stay empty.
Idempotent: only empty values are filled."""

import frappe

DOCTYPE = "CLAT Offline Payment"


def execute():
	if not frappe.db.table_exists(DOCTYPE) or not frappe.db.has_column(DOCTYPE, "university_bank_account"):
		return
	default = frappe.get_meta(DOCTYPE).get_field("university_bank_account").default
	if not default:
		return
	# internal data fix: no user context, so frappe.db directly (keeps modified as it is)
	frappe.db.set_value(
		DOCTYPE,
		{"university_bank_account": ["is", "not set"], "status": ["!=", "Rejected"]},
		"university_bank_account",
		default,
		update_modified=False,
	)
