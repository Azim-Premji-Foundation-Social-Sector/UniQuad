"""Turn on "Email portal notifications" in the three portal settings where it was never saved.

A new Check on a Single reads as 0 on existing sites (no tabSingles row), not its default 1.
Safe to run twice: a value an admin already saved (on or off) is left alone.
"""

import frappe

from slcm.notifications.constants import PORTAL_SETTINGS

FIELD = "email_portal_notifications"


def execute():
	for doctype in PORTAL_SETTINGS.values():
		saved = frappe.db.sql(
			"select 1 from `tabSingles` where doctype=%s and field=%s",
			(doctype, FIELD),
		)
		if not saved:
			frappe.db.set_single_value(doctype, FIELD, 1)
