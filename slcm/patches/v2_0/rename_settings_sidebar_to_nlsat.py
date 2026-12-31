"""Rename the Admission "Settings" Workspace Sidebar to "NLSAT" and align the desktop icon.

On Frappe v16 sites using Workspace Sidebar, Desktop Icon visibility and routing resolve
by icon label ("NLSAT"), so the Workspace Sidebar must match that name. Also updates the
"NLSAT" Desktop Icon and saved Desktop Layout entries so they point to "NLSAT" with
app="slcm" (for nlsat.svg icon resolution). Safe to run twice and on sites without these
records.
"""

import json

import frappe

OLD = "Settings"
NEW = "NLSAT"
FOLDER = "Admission"
MODULE = "Admission"


def execute():
	if frappe.db.exists("DocType", "Workspace Sidebar") and frappe.db.table_exists("Workspace Sidebar"):
		if (
			frappe.db.get_value("Workspace Sidebar", OLD, "module") == MODULE
			and not frappe.db.exists("Workspace Sidebar", NEW)
		):
			frappe.rename_doc("Workspace Sidebar", OLD, NEW, force=True)
			frappe.db.set_value("Workspace Sidebar", NEW, "title", NEW, update_modified=False)

	if frappe.db.exists("DocType", "Desktop Icon"):
		if (
			frappe.db.get_value("Desktop Icon", OLD, "parent_icon") == FOLDER
			and not frappe.db.exists("Desktop Icon", NEW)
		):
			frappe.rename_doc("Desktop Icon", OLD, NEW, force=True)
		if frappe.db.exists("Desktop Icon", NEW):
			frappe.db.set_value(
				"Desktop Icon",
				NEW,
				{"label": NEW, "link_to": NEW, "sidebar": NEW, "app": "slcm"},
				update_modified=False,
			)

	if frappe.db.table_exists("Desktop Layout"):
		update_layouts()

	frappe.cache.delete_key("desktop_icons")
	frappe.cache.delete_key("bootinfo")


def update_layouts():
	for name, raw in frappe.get_all("Desktop Layout", fields=["name", "layout"], as_list=True):
		try:
			layout = json.loads(raw or "[]")
		except ValueError:
			continue
		if isinstance(layout, list) and _update_items(layout):
			frappe.db.set_value("Desktop Layout", name, "layout", json.dumps(layout), update_modified=False)
			frappe.cache.hdel("desktop_icons", name)
			frappe.cache.hdel("bootinfo", name)


def _update_items(items) -> bool:
	changed = False
	for entry in items:
		if not isinstance(entry, dict):
			continue
		if entry.get("name") in (OLD, NEW) and entry.get("parent_icon") == FOLDER:
			for key, value in (("name", NEW), ("label", NEW), ("link_to", NEW), ("app", "slcm")):
				if entry.get(key) != value:
					entry[key] = value
					changed = True
			if "sidebar" in entry:
				entry.pop("sidebar")
				changed = True
		if _update_items(entry.get("child_icons") or []):
			changed = True
	return changed
