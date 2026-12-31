# Copyright (c) 2026, TFSS and contributors
"""CLAT portal Helpdesk → Useful links (2026-12-22).

The Helpdesk now lists "Admission Notifications and FAQs" (Settings: faq_url) and "Financial Aid for
students" (Settings: financial_aid_policy_url) in place of the PM Vidyalaxmi loan link. This fills
the two NLSIU pages into CLAT Admission Settings where the field is still empty; a URL the office has
already set is kept. Safe to run again and on sites with no CLAT data (a new site gets them from the
defaults).
"""

import frappe

SETTINGS = "CLAT Admission Settings"
LINKS = {
	"faq_url": "https://www.nls.ac.in/programme/ba-llb-hons/#admission",
	"financial_aid_policy_url": "https://www.nls.ac.in/information/students/financial-aid-for-students/",
}


def execute():
	if not frappe.db.exists("DocType", SETTINGS):
		return
	for field, url in LINKS.items():
		if not (frappe.db.get_single_value(SETTINGS, field) or "").strip():
			frappe.db.set_single_value(SETTINGS, field, url)
