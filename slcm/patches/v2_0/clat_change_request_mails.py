"""Mails for requests to change a locked portal field: the two Email Templates and their CLAT
Settings fields. apply_defaults only creates what is missing, so it is safe to run twice."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "CLAT Admission Settings"):
		return
	frappe.reload_doc("admission", "doctype", "clat_admission_settings")
	frappe.reload_doc("admission", "doctype", "clat_field_change_request")
	from slcm.admission.clat.defaults import apply_defaults

	apply_defaults()
