"""The Admissions Office's first form reminder: same day at 20:00 to candidates still at Form Sent
(login mail ~12:00, form deadline 12:00 the next day). Added once; safe to run twice."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "CLAT Admission Settings"):
		return
	frappe.reload_doc("admission", "doctype", "clat_reminder_rule")
	from slcm.admission.clat.defaults import add_form_evening_reminder

	settings = frappe.get_single("CLAT Admission Settings")
	if add_form_evening_reminder(settings):
		settings.flags.ignore_permissions = True  # setup: runs from a patch
		settings.save()
