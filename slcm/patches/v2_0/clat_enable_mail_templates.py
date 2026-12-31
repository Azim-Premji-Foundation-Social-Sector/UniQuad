# Copyright (c) 2026, TFSS and contributors
"""The CLAT mail templates showed as "Disabled" in the Email Template list: the CRM app adds a
custom "Enabled" check (default 0) to Email Template, and the templates were created without it.
The CLAT mailer never read the field, but CRM / Helpdesk pickers hide disabled templates.

Switches the field on for the CLAT templates. Safe to run again and on sites without the field.
"""

import frappe

from slcm.admission.clat.defaults import TEMPLATES


def execute():
	if not frappe.get_meta("Email Template").has_field("enabled"):
		return
	names = [name for name, _subject, _body in TEMPLATES.values()]
	for name in frappe.get_all("Email Template", filters={"name": ["in", names], "enabled": 0}, pluck="name"):
		frappe.db.set_value("Email Template", name, "enabled", 1, update_modified=False)
