"""/parent-portal and every page under it: the Parent Portal Vue app (frontend/src/parent_portal).

hooks.website_route_rules sends /parent-portal/<anything> to parent-portal.html (this is its controller); the app's router picks the page.
Guests never get here: slcm.utils.auth_routing.intercept_login sends them to /parent (sign-in),
and slcm.utils.portal_access.guard refuses accounts without a Parent Portal role.

The boot data (signed-in parent, wards, active ward, look and feel from Parent Portal Settings)
is put in the page, so the first paint needs no API call. All data after that comes from
slcm.api.parent_portal, which repeats every check.
"""

import json

import frappe

from slcm.api.parent_portal import build_boot
from slcm.parent_portal.pwa import head_tags
from slcm.utils.vite_assets import get_entry_assets

no_cache = 1
sitemap = 0

ENTRY = "src/parent_portal/main.js"


def get_context(context):
	if frappe.session.user == "Guest":
		# intercept_login normally redirects first; this keeps the page safe on its own
		from urllib.parse import quote

		frappe.local.flags.redirect_location = "/parent?redirect-to=" + quote(
			frappe.request.full_path if frappe.request else "/parent-portal", safe=""
		)
		raise frappe.Redirect(302)

	boot = build_boot(frappe.form_dict.get("ward"))
	settings = boot["settings"]

	context.no_cache = 1
	context.no_header = 1
	# Round-trip through frappe.as_json so dates etc. become plain JSON for the |tojson filter
	context.boot = json.loads(frappe.as_json(boot, indent=None))
	context.assets = get_entry_assets(ENTRY)
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.title = settings.get("portal_title") or "Parent Portal"
	context.favicon = settings.get("portal_favicon") or ""
	context.font_url = settings.get("font_google_url") or ""
	context.pwa = head_tags()
	return context
