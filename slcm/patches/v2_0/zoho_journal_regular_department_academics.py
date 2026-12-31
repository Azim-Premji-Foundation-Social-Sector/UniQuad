import frappe

SETTINGS = "Zoho Journal Settings"
OLD_DEPARTMENT = "AAD"
NEW_DEPARTMENT = "ACADEMICS - TEACHING"


def execute():
	"""Zoho journals for regular application and admission fees go to ACADEMICS - TEACHING, not AAD."""
	if not frappe.db.exists("DocType", SETTINGS):
		return
	if frappe.db.get_single_value(SETTINGS, "regular_department") == OLD_DEPARTMENT:
		frappe.db.set_single_value(SETTINGS, "regular_department", NEW_DEPARTMENT)
