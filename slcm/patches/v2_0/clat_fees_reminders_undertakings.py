# Copyright (c) 2026, TFSS and contributors
"""CLAT: fee components and receipt numbers on existing candidates, the starter stage reminders
(off) and the five undertakings (hidden from candidates). Safe to run again."""

import frappe
from frappe.utils import flt

CANDIDATE = "CLAT Admission Candidate"


def execute():
	from slcm.admission.clat.defaults import apply_defaults, apply_undertaking_defaults

	apply_defaults()
	apply_undertaking_defaults()

	settings = frappe.get_single("CLAT Admission Settings")
	if not settings.receipt_series:
		settings.db_set("receipt_series", "NLS-RPT-.#####")

	rows = {}
	for c in frappe.get_all(
		CANDIDATE,
		filters={"total_fee": [">", 0], "admission_fee": ["in", [0, None]]},
		fields=["name", "admission_round", "fee_category_group"],
	):
		key = (c.admission_round, c.fee_category_group)
		if key not in rows:
			rows[key] = frappe.db.get_value(
				"CLAT Round Fee",
				{"parent": c.admission_round, "fee_category": c.fee_category_group},
				["admission_fee", "tuition_fee", "refundable_deposit"],
				as_dict=True,
			)
		r = rows[key]
		if r:
			frappe.db.set_value(
				CANDIDATE,
				c.name,
				{
					"admission_fee": flt(r.admission_fee),
					"tuition_fee": flt(r.tuition_fee),
					"refundable_deposit": flt(r.refundable_deposit),
				},
				update_modified=False,
			)

	from frappe.model.naming import make_autoname

	for name in frappe.get_all(
		CANDIDATE,
		filters={"university_fee_status": "Paid", "receipt_number": ["in", ["", None]]},
		order_by="fee_paid_on asc",
		pluck="name",
	):
		frappe.db.set_value(
			CANDIDATE,
			name,
			"receipt_number",
			make_autoname(settings.receipt_series or "NLS-RPT-.#####"),
			update_modified=False,
		)

	frappe.db.sql("update `tabCLAT Admission Candidate` set stage_since = modified where stage_since is null")
