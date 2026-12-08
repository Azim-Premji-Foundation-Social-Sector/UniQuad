# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT candidate portal. Candidates log in (admit card + password); data is loaded through slcm.admission.clat.portal (session-checked)."""

import frappe

no_cache = 1


def get_context(context):
	settings = frappe.get_cached_doc("CLAT Admission Settings")
	context.no_breadcrumbs = 1
	context.no_header = 1
	context.title = f"{settings.university_short_name or 'NLSIU'} - CLAT Admission"
	context.university_name = settings.university_name or "National Law School of India University"
	context.short_name = settings.university_short_name or "NLSIU"
	context.admissions_email = settings.admissions_email or ""
	context.csrf_token = frappe.sessions.get_csrf_token() if frappe.session.user != "Guest" else ""
	return context
