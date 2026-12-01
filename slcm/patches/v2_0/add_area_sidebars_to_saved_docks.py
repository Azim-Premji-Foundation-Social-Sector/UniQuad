"""Show the SLCM area sidebars on docks that a site or a user saved before they shipped.

Frappe v16.61 treats a saved dock layer as the whole rail (`resolve_app_dock` uses
`keep_unnamed=False`), so an entry the app ships later never reaches a site or user that has
already arranged the SLCM dock. Frappe's own `convert_custom_sidebars` patch saves such a site
layer whenever a site made its own sidebars. Without this, those sites would never see the
area entries added to `slcm/dock/slcm/slcm.json`.

Only references to the new areas are added, after their neighbour in the app's order. Nothing
a site or user arranged is removed, reordered or unhidden. Safe to run twice and on sites with
no dock at all.
"""

import frappe

AREA_SIDEBARS = (
	"Attendance",
	"Examinations",
	"Faculty Management",
	"Student Services",
	"Campus & Support",
	"Master",
)


def execute():
	if not (frappe.db.exists("DocType", "Dock") and frappe.db.exists("DocType", "Sidebar")):
		return

	shipped = frappe.get_all(
		"Dock Item",
		filters={"parenttype": "Dock", "parent": "slcm", "link_type": "Sidebar"},
		pluck="link_to",
		order_by="idx asc",
	)
	areas = [name for name in AREA_SIDEBARS if name in shipped and frappe.db.exists("Sidebar", name)]
	if not areas:
		return

	for name in frappe.get_all("Dock", filters={"app": "slcm", "standard": 0}, pluck="name"):
		add_areas(frappe.get_doc("Dock", name), shipped, areas)


def add_areas(doc, shipped: list[str], areas: list[str]) -> None:
	named = [row.link_to if row.link_type == "Sidebar" else None for row in doc.items]
	rows = [row.as_dict() for row in doc.items]
	changed = False

	for area in areas:
		if area in named:
			continue

		# right after the nearest entry that comes before it in the app's own dock
		position = len(rows)
		for earlier in reversed(shipped[: shipped.index(area)]):
			if earlier in named:
				position = named.index(earlier) + 1
				break

		# a reference row: no icon or title, so it inherits them from the app's dock
		rows.insert(position, {"link_type": "Sidebar", "link_to": area, "added": 0, "hidden": 0})
		named.insert(position, area)
		changed = True

	if not changed:
		return

	doc.set("items", [])
	for row in rows:
		doc.append(
			"items",
			{
				field: row.get(field)
				for field in ("link_type", "link_to", "url", "icon", "title", "added", "hidden")
			},
		)
	# system patch: site and user layers are written for everyone, not by a session user
	doc.save(ignore_permissions=True)
