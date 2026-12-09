"""/student-portal and every page under it: the Student Portal Vue app (frontend/src/student_portal).

hooks.website_route_rules sends /student-portal/<anything> to student-portal.html (this is its
controller); the app's router picks the page. Guests never get here:
slcm.utils.auth_routing.intercept_login sends them to /student/login (sign-in), and
slcm.utils.portal_access.guard refuses accounts without a Student Portal role.

The boot data (signed-in student, look and feel from Student Portal Settings, menu) is put in the
page, so the first paint needs no API call. All data after that comes from slcm.api.student_portal_app
(and the existing payment / transcript / venue APIs), which repeat every check.
"""

import json
from urllib.parse import quote

import frappe

from slcm.portal_pwa.student import head_tags
from slcm.student_portal.boot import build_boot
from slcm.utils.vite_assets import get_entry_assets

no_cache = 1
sitemap = 0

ENTRY = "src/student_portal/main.js"


def get_context(context):
	if frappe.session.user == "Guest":
		# intercept_login normally redirects first; this keeps the page safe on its own
		frappe.local.flags.redirect_location = "/student/login?redirect-to=" + quote(
			frappe.request.full_path if frappe.request else "/student-portal", safe=""
		)
		raise frappe.Redirect(302)

	boot = build_boot()
	settings = boot["settings"]

	context.no_cache = 1
	context.no_header = 1
	# Round-trip through frappe.as_json so dates etc. become plain JSON for the |tojson filter
	context.boot = json.loads(frappe.as_json(boot, indent=None))
	context.assets = get_entry_assets(ENTRY)
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.title = settings.get("portal_title") or "Student Portal"
	context.favicon = settings.get("portal_favicon") or ""
	context.font_url = settings.get("font_google_url") or ""
	context.pwa = head_tags()
	return context
