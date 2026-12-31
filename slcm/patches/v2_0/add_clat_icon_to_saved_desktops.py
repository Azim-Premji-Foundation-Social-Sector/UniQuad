# Copyright (c) 2026, TFSS and contributors
"""Show the new "CLAT Admission" icon in the Admission folder of desktops users saved before it shipped.

Frappe v16 shows a saved Desktop Layout as-is, so an icon the app adds later never appears for a
user who has arranged their desktop. This adds only that icon, at the end of the Admission folder,
both inside the folder's child_icons and in the flat list. Nothing a user arranged is removed,
reordered or unhidden. Safe to run twice and on sites with no saved layouts.
"""

import json

import frappe

ICON = "CLAT Admission"
FOLDER = "Admission"
FIELDS = (
	"label",
	"bg_color",
	"link",
	"link_type",
	"app",
	"icon_type",
	"parent_icon",
	"icon",
	"link_to",
	"idx",
	"standard",
	"logo_url",
	"hidden",
	"name",
	"restrict_removal",
	"icon_image",
)


def execute():
	if not frappe.db.exists("DocType", "Desktop Layout") or not frappe.db.exists("Desktop Icon", ICON):
		return
	icon = frappe.get_doc("Desktop Icon", ICON)
	entry = {f: icon.get(f) for f in FIELDS}
	entry["child_icons"] = []

	for name in frappe.get_all("Desktop Layout", pluck="name"):
		raw = frappe.db.get_value("Desktop Layout", name, "layout")
		try:
			layout = json.loads(raw) if raw else None
		except ValueError:
			continue
		if not isinstance(layout, list) or _has_icon(layout):
			continue

		folder = next((x for x in layout if isinstance(x, dict) and x.get("name") == FOLDER), None)
		if not folder:
			continue  # the user removed the Admission folder: respect that
		folder.setdefault("child_icons", []).append(dict(entry))

		# flat list: right after the folder's last child, else at the end
		last = max(
			(i for i, x in enumerate(layout) if isinstance(x, dict) and x.get("parent_icon") == FOLDER),
			default=None,
		)
		layout.insert(last + 1 if last is not None else len(layout), dict(entry))

		frappe.db.set_value("Desktop Layout", name, "layout", json.dumps(layout), update_modified=False)
		frappe.cache.hdel("desktop_icons", name)
		frappe.cache.hdel("bootinfo", name)


def _has_icon(items) -> bool:
	for x in items:
		if isinstance(x, dict):
			if x.get("name") == ICON:
				return True
			if _has_icon(x.get("child_icons") or []):
				return True
	return False
