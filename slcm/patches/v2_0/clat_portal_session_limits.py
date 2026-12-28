"""CLAT Admission Settings: fill the new Candidate portal login limits (24 hours idle, 7 days) where they
were never saved, so the Settings page shows the values the portal uses. Safe to run again."""

import frappe

from slcm.admission.clat.portal import SESSION_IDLE_HOURS, SESSION_MAX_DAYS

SETTINGS = "CLAT Admission Settings"


def execute():
	for field, (default, _low, _high) in (
		("portal_session_idle_hours", SESSION_IDLE_HOURS),
		("portal_session_max_days", SESSION_MAX_DAYS),
	):
		stored = frappe.db.sql(
			"select 1 from `tabSingles` where doctype=%s and field=%s and ifnull(value, '') not in ('', '0')",
			(SETTINGS, field),
		)
		if not stored:
			frappe.db.set_single_value(SETTINGS, field, default)
