# Copyright (c) 2026, TFSS and contributors
"""Allotted Seat in the office's style (2026-12-10): "PWD-SC-Karnataka", "ST-Women", … instead of
"SC · PwD · Karnataka Student". Rewrites only the stored label; documents and fees do not change.

Safe to run again and on sites with no CLAT data.
"""

import frappe

from slcm.admission.clat import CANDIDATE, seat_reservation


def execute():
	if not frappe.db.table_exists(CANDIDATE) or not frappe.db.has_column(CANDIDATE, "seat_reservation"):
		return
	fields = ["name", "seat_reservation", "allotted_category", "horizontal_category", "category"]
	fields += ["is_karnataka_student", "is_pwd"]
	for row in frappe.get_all(CANDIDATE, fields=fields):
		label = seat_reservation(row)["label"]
		if label != row.seat_reservation:
			frappe.db.set_value(CANDIDATE, row.name, "seat_reservation", label, update_modified=False)
