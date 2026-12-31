"""CLAT receipt remarks (2026-12-29): fill CLAT Admission Settings → Fee Receipt Remarks with Finance's
default wording when it is empty, so the office edits the sentence that prints instead of an empty box.
The receipt prints the same text as before. Fills only an empty field; idempotent; safe on a new site.
(E-Receipt Remarks was filled here too, until that setting was removed on 2026-12-31.)"""

import frappe

from slcm.admission.clat.receipt import REMARKS

SETTINGS = "CLAT Admission Settings"


def execute():
	if not frappe.db.exists("DocType", SETTINGS):
		return
	field, default = REMARKS["receipt"]
	if not (frappe.db.get_single_value(SETTINGS, field) or "").strip():
		frappe.db.set_single_value(SETTINGS, field, default)
