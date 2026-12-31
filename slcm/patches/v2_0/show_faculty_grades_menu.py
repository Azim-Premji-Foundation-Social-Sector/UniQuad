"""Turn on Faculty Portal Settings > Navigation Menus > Grades where it was never saved.

A new Check on a Single reads as 0 on existing sites (no tabSingles row), not its default 1, so
saving the settings form would hide Grades. A value an admin already saved is left alone.
"""

import frappe

DOCTYPE = "Faculty Portal Settings"
FIELD = "menu_grades"


def execute():
	saved = frappe.db.sql(
		"select 1 from `tabSingles` where doctype=%s and field=%s",
		(DOCTYPE, FIELD),
	)
	if not saved:
		frappe.db.set_single_value(DOCTYPE, FIELD, 1)
