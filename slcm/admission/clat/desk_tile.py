# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""The way from the desk to the CLAT office app (/clat-office, a separate Vue app).

Users who may open the office (read on CLAT Admission Candidate, the same check as
www/clat_office.py) get an **Open CLAT Office** link in the CLAT Admission sidebar of SLCM.

The link is added to the boot and not to `admission/sidebar/clat_admission/clat_admission.json`:
Frappe shows a URL sidebar row to everyone, so a shipped row would also reach users who can see the
sidebar but not the office.

Office users who cannot get to that sidebar from the apps screen (/desk), because they have no SLCM
tile (e.g. Admission Manager) or no CLAT Admission sidebar, get a **CLAT Office** tile there instead.
It is added the way Frappe lists a Studio App: `get_apps_screen_apps`
(frappe/public/js/frappe/utils/utils.js) turns each `bootinfo.studio_apps` row into a tile that
opens `/<route>`.
"""

import frappe

from slcm.permissions import has_slcm_app_permission

SIDEBAR = "CLAT Admission"

TILE = {
	"name": "clat-office",
	"app_title": "CLAT Office",
	"route": "clat-office",
	"favicon": "/assets/slcm/icons/desktop_icons/subtle/clat_office.svg",
}

LINK = {
	"key": "Link|URL||/clat-office",
	"type": "Link",
	"label": "Open CLAT Office",
	"link_type": "URL",
	"link_to": None,
	"url": "/clat-office",
	"icon": "external-link",
	"child": 0,
	"indent": 0,
	"collapsible": 1,
	"open_in_new_tab": 1,
	# no Sidebar document holds this row, so the desk's sidebar editor cannot arrange it
	"derived": 1,
}


def can_open_office(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Guest":
		return False
	return bool(frappe.has_permission("CLAT Admission Candidate", "read", user=user))


def add_office_entry(bootinfo) -> None:
	"""boot_session hook."""
	if not can_open_office():
		return
	in_sidebar = add_sidebar_link(bootinfo)
	if not (in_sidebar and has_slcm_app_permission()):
		add_desk_tile(bootinfo)


def add_sidebar_link(bootinfo) -> bool:
	"""Put the link second in the CLAT Admission sidebar. False when the user has no such sidebar."""
	sidebar = (bootinfo.get("module_sidebars") or {}).get(SIDEBAR)
	if not sidebar or not sidebar.get("items"):
		return False
	items = sidebar["items"]
	if not any(item.get("url") == LINK["url"] for item in items):
		# never first: a sidebar opens on its first link, and that has to be a desk page
		items.insert(1, dict(LINK, label=frappe._(LINK["label"])))
	return True


def add_desk_tile(bootinfo) -> None:
	apps = bootinfo.get("studio_apps")
	apps = list(apps) if apps else []
	if any(a.get("route", "").strip("/") == TILE["route"] for a in apps):
		return
	apps.append(dict(TILE, app_title=frappe._(TILE["app_title"])))
	bootinfo.studio_apps = apps
