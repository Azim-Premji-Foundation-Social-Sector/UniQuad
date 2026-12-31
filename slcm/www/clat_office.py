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
ROUTE = "/clat-office"


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=" + quote(
			frappe.request.full_path if frappe.request else "/clat-office", safe=""
		)
		raise frappe.Redirect(302)

	_leave_unless_office_route()

	context.no_cache = 1
	context.allowed = bool(frappe.has_permission("CLAT Admission Candidate", "read"))
	context.assets = get_entry_assets(ENTRY) if context.allowed else None
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.title = "CLAT Admissions Office"
	return context


def _leave_unless_office_route():
	"""Frappe also serves this page at / for a user one of whose roles has Role → Home Page
	/clat-office (CLAT Finance), even when they have other desk work. The app only runs under
	/clat-office, so send them where sign-in would: /clat-office, or /desk for mixed roles."""
	path = (frappe.request.path if frappe.request else ROUTE).rstrip("/") or "/"
	if path == ROUTE or path.startswith(ROUTE + "/"):
		return
	from slcm.utils.login_page import staff_home

	frappe.local.flags.redirect_location = staff_home(frappe.session.user)
	raise frappe.Redirect(302)
