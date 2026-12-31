"""Finance's CLAT fee sheet (2026-12-18) as the Fee Structure of BA LLB and LLM: one row per own
category on each allotted seat (General, KA-Students, OBC/EWS, SC/ST).

Only a programme whose fee structure is empty or still in the older shape (no row has an Allotted
Category) is set; once set, the office's edits are kept, so the patch is safe to run again. Saving
the programme recalculates the fee of its unpaid candidates in open rounds, as any fee edit does."""

import frappe

from slcm.admission.clat.defaults import DEFAULT_PROGRAMMES, default_fee_rows

PROGRAMME = "CLAT Programme"


def execute():
	frappe.reload_doc("admission", "doctype", "clat_round_fee")
	frappe.reload_doc("admission", "doctype", "clat_programme")
	for name in DEFAULT_PROGRAMMES:
		if not frappe.db.exists(PROGRAMME, name):
			continue
		doc = frappe.get_doc(PROGRAMME, name)
		if any(r.allotted_category for r in doc.fee_structure):
			continue  # already by allotted seat: keep what the office set
		doc.set("fee_structure", default_fee_rows())
		doc.flags.ignore_permissions = True  # system setup from a patch
		doc.save()
