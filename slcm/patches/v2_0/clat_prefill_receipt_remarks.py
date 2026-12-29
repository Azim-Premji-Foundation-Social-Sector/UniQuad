"""CLAT receipt remarks (2026-12-29): fill CLAT Admission Settings → E-Receipt Remarks and Fee Receipt
Remarks with Finance's default wording when they are empty, so the office edits the sentence that
prints instead of an empty box. The receipts print the same text as before. Fills only empty fields;
idempotent; safe on a new site."""

import frappe

from slcm.admission.clat.receipt import REMARKS

SETTINGS = "CLAT Admission Settings"


def execute():
	if not frappe.db.exists("DocType", SETTINGS):
		return
	for kind in ("e_receipt", "receipt"):
		field, default = REMARKS[kind]
		if not (frappe.db.get_single_value(SETTINGS, field) or "").strip():
			frappe.db.set_single_value(SETTINGS, field, default)
