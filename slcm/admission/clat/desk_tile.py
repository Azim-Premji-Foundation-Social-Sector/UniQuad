# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""The CLAT Office tile on the desk's apps screen (/desk) and in its app switcher.

`add_to_apps_screen` gives an app one tile, and SLCM's is the SLCM desk. The CLAT office is a
separate Vue app (/clat-office), so its tile is added here, in the boot, the way Frappe lists a
Studio App: `get_apps_screen_apps` (frappe/public/js/frappe/utils/utils.js) turns each
`bootinfo.studio_apps` row into a tile that opens `/<route>`. It is shown only to users who may
open the office (read on CLAT Admission Candidate, the same check as www/clat_office.py), so staff
with a CLAT role and other desk work can reach it without typing the URL.
"""

import frappe

TILE = {
	"name": "clat-office",
	"app_title": "CLAT Office",
	"route": "clat-office",
	"favicon": "/assets/slcm/icons/desktop_icons/subtle/clat_office.svg",
}


def can_open_office(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Guest":
		return False
	return bool(frappe.has_permission("CLAT Admission Candidate", "read", user=user))


def add_desk_tile(bootinfo) -> None:
	"""boot_session hook."""
	if not can_open_office():
		return
	apps = bootinfo.get("studio_apps")
	apps = list(apps) if apps else []
	if any(a.get("route", "").strip("/") == TILE["route"] for a in apps):
		return
	apps.append(dict(TILE, app_title=frappe._(TILE["app_title"])))
	bootinfo.studio_apps = apps
