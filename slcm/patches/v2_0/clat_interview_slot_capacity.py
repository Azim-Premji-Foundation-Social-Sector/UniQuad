# Copyright (c) 2026, TFSS and contributors
"""CLAT interview slots (2026-12-13): at most 8 candidates share a slot and its Zoom link.

Fills the new Settings field "Candidates per Interview Slot (max)" with 8 when it is empty.
Existing slots keep their capacity (the limit applies to new or changed slots) and are taken as
having the Waiting Room on (the column default); the office can untick a slot to hold it back.
Safe to run again and on sites with no CLAT data.
"""

import frappe


def execute():
	if not frappe.db.table_exists("CLAT Admission Settings") and not frappe.db.exists(
		"DocType", "CLAT Admission Settings"
	):
		return
	if not frappe.db.get_single_value("CLAT Admission Settings", "interview_slot_capacity"):
		frappe.db.set_single_value("CLAT Admission Settings", "interview_slot_capacity", 8)
