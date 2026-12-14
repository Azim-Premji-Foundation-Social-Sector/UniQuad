# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""/clat-admission and every page under it: the CLAT candidate portal Vue app (frontend/src/clat_portal).

hooks.website_route_rules sends /clat-admission/<anything> here; the app's router picks the page.
Candidates are Guests: they log in with their admit card and password, and every call after that
goes to slcm.admission.clat.portal with the session token (each endpoint checks it again).
"""

import frappe

from slcm.utils.vite_assets import get_entry_assets

no_cache = 1
sitemap = 0

ENTRY = "src/clat_portal/main.js"


def get_context(context):
	settings = frappe.get_cached_doc("CLAT Admission Settings")
	short_name = settings.university_short_name or "NLSIU"
	context.no_cache = 1
	context.title = f"{short_name} - CLAT Admission"
	# public values only: the page is served to anyone
	context.boot = {
		"university_name": settings.university_name or "National Law School of India University",
		"short_name": short_name,
		"admissions_email": settings.admissions_email or "",
	}
	context.assets = get_entry_assets(ENTRY)
	context.csrf_token = frappe.sessions.get_csrf_token() if frappe.session.user != "Guest" else ""
	return context
