"""/clat-office and every page under it: the CLAT staff app (frontend/src/clat_office).

hooks.website_route_rules sends /clat-office/<anything> to clat-office.html (this is its
controller); the app's router picks the page. Guests are sent to the login page; signed-in users
without read access to CLAT Admission Candidate get a "no access" page. Everything after that goes
through permission-checked calls (slcm.admission.clat.office and the candidate / round actions).
"""

from urllib.parse import quote

import frappe

from slcm.utils.vite_assets import get_entry_assets

no_cache = 1
sitemap = 0

ENTRY = "src/clat_office/main.js"


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=" + quote(
			frappe.request.full_path if frappe.request else "/clat-office", safe=""
		)
		raise frappe.Redirect(302)

	context.no_cache = 1
	context.allowed = bool(frappe.has_permission("CLAT Admission Candidate", "read"))
	context.assets = get_entry_assets(ENTRY) if context.allowed else None
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.title = "CLAT Admissions Office"
	return context
