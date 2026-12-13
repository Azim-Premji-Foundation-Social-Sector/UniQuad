"""Show the CLAT Admission dock entry on docks that a site or a user saved before it shipped.

Frappe v16.61 treats a saved dock layer as the whole rail, so the "CLAT Admission" entry added to
`slcm/dock/slcm/slcm.json` would never reach a site or user that already arranged the SLCM dock.
This adds only a reference to that sidebar, right after Admission (its neighbour in the app's
order). Nothing a site or user arranged is removed, reordered or unhidden. Safe to run twice and
on sites with no dock at all.
"""

import frappe

from slcm.patches.v2_0.add_area_sidebars_to_saved_docks import add_areas

SIDEBAR = "CLAT Admission"


def execute():
	if not (frappe.db.exists("DocType", "Dock") and frappe.db.exists("DocType", "Sidebar")):
		return
	if not frappe.db.exists("Sidebar", SIDEBAR):
		return

	shipped = frappe.get_all(
		"Dock Item",
		filters={"parenttype": "Dock", "parent": "slcm", "link_type": "Sidebar"},
		pluck="link_to",
		order_by="idx asc",
	)
	if SIDEBAR not in shipped:
		return

	for name in frappe.get_all("Dock", filters={"app": "slcm", "standard": 0}, pluck="name"):
		add_areas(frappe.get_doc("Dock", name), shipped, [SIDEBAR])
