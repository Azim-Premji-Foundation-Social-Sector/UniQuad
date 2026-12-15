"""University Financial Aid by component (2026-12-15): the one approved amount becomes the waiver on the
Tuition and Facilities Fee, where every receipt and the Zoho journal already put it. Paid fees keep
their figures; unpaid ones are recomputed (a waiver now larger than the tuition left after the CLAT fees
is capped there and listed in the patch log for the office to split onto housing). Safe to run twice:
only candidates without a component waiver yet are touched."""

import frappe
from frappe.utils import flt

CANDIDATE = "CLAT Admission Candidate"


def execute():
	if not frappe.db.table_exists(CANDIDATE):
		return
	frappe.reload_doc("admission", "doctype", "clat_admission_candidate")
	rows = frappe.get_all(
		CANDIDATE,
		filters={"financial_aid_amount": [">", 0], "aid_tuition_fee": 0, "aid_housing_fee": 0},
		fields=["name", "financial_aid_amount", "less_financial_aid", "university_fee_status"],
	)
	for r in rows:
		values = {"aid_tuition_fee": flt(r.financial_aid_amount)}
		if r.university_fee_status == "Paid":
			# receipts are issued: the waiver taken off stays as it was, all on tuition
			values["less_aid_tuition_fee"] = flt(r.less_financial_aid)
			frappe.db.set_value(CANDIDATE, r.name, values, update_modified=False)
			continue
		frappe.db.set_value(CANDIDATE, r.name, values, update_modified=False)
		doc = frappe.get_doc(CANDIDATE, r.name)
		doc.compute_fee(silent=True)
		doc.db_set(
			{
				"less_aid_tuition_fee": doc.less_aid_tuition_fee,
				"less_aid_housing_fee": doc.less_aid_housing_fee,
				"less_financial_aid": doc.less_financial_aid,
				"net_fee_payable": doc.net_fee_payable,
			},
			update_modified=False,
		)
		if flt(doc.less_aid_tuition_fee) < flt(r.financial_aid_amount) - 0.005:
			print(f"CLAT aid capped at the tuition left for {r.name}: split it onto the Housing Fee waiver")
