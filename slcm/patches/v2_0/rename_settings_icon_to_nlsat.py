"""Rename the "Settings" icon in the Admission folder to "NLSAT".

A Desktop Icon is named after its label, so the icon is renamed rather than relabelled: the
shipped desktop_icon/nlsat.json then updates it instead of adding a second icon. Saved Desktop
Layouts keep their own copy of each icon by name, so the entry is renamed there too. Safe to run
twice and on sites without the icon.
"""

import json

import frappe

OLD = "Settings"
NEW = "NLSAT"
FOLDER = "Admission"


def execute():
	if not frappe.db.exists("DocType", "Desktop Icon"):
		return
	if frappe.db.get_value("Desktop Icon", OLD, "parent_icon") == FOLDER and not frappe.db.exists(
		"Desktop Icon", NEW
	):
		frappe.rename_doc("Desktop Icon", OLD, NEW, force=True)
		frappe.db.set_value("Desktop Icon", NEW, "label", NEW, update_modified=False)
	if frappe.db.table_exists("Desktop Layout"):
		rename_in_layouts()


def rename_in_layouts():
	for name, raw in frappe.get_all("Desktop Layout", fields=["name", "layout"], as_list=True):
		try:
			layout = json.loads(raw or "[]")
		except ValueError:
			continue
		if isinstance(layout, list) and _rename(layout):
			frappe.db.set_value("Desktop Layout", name, "layout", json.dumps(layout), update_modified=False)
			frappe.cache.hdel("desktop_icons", name)
			frappe.cache.hdel("bootinfo", name)


def _rename(items) -> bool:
	changed = False
	for x in items:
		if not isinstance(x, dict):
			continue
		if x.get("name") == OLD and x.get("parent_icon") == FOLDER:
			x["name"] = x["label"] = NEW
			changed = True
		changed = _rename(x.get("child_icons") or []) or changed
	return changed
