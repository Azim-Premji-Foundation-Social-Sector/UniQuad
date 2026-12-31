"""Remove the "Admission Eligibility" icon from the desk.

Frappe generates it from the public "Admission Eligibility" workspace. The workspace stays (the
Eligibility sidebar links to it), so the icon is hidden instead of deleted: a missing icon would
be generated again. desktop_icon/admission_eligibility.json ships it hidden for new sites.

Saved Desktop Layouts keep their own copy of each icon, so the entry is removed there too.
Safe to run twice and on sites without the icon.
"""

import json

import frappe

ICON = "Admission Eligibility"


def execute():
	if not frappe.db.exists("DocType", "Desktop Icon"):
		return
	if frappe.db.exists("Desktop Icon", ICON):
		frappe.db.set_value("Desktop Icon", ICON, "hidden", 1, update_modified=False)
	if frappe.db.table_exists("Desktop Layout"):
		remove_from_layouts()
	frappe.cache.delete_key("desktop_icons")
	frappe.cache.delete_key("bootinfo")


def remove_from_layouts():
	for name, raw in frappe.get_all("Desktop Layout", fields=["name", "layout"], as_list=True):
		try:
			layout = json.loads(raw or "[]")
		except ValueError:
			continue
		if not isinstance(layout, list):
			continue
		kept = _without_icon(layout)
		if kept != layout:
			frappe.db.set_value("Desktop Layout", name, "layout", json.dumps(kept), update_modified=False)


def _without_icon(items):
	kept = []
	for x in items:
		if isinstance(x, dict) and x.get("name") == ICON:
			continue
		if isinstance(x, dict) and x.get("child_icons"):
			x = {**x, "child_icons": _without_icon(x["child_icons"])}
		kept.append(x)
	return kept
