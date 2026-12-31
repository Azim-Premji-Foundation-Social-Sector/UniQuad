"""Users who already have CLAT Admin become Helpdesk agents in the CLAT Admission Team, so they see every
CLAT ticket (new holders are handled by the User on_update hook). Idempotent; nothing without Helpdesk."""

import frappe

from slcm.admission.clat.helpdesk import ensure_clat_admin_agent


def execute():
	if not frappe.db.exists("DocType", "HD Agent"):
		return
	users = frappe.get_all(
		"Has Role", filters={"role": "CLAT Admin", "parenttype": "User"}, pluck="parent", distinct=True
	)
	for user in users:
		if frappe.db.get_value("User", user, "enabled"):
			ensure_clat_admin_agent(user)
