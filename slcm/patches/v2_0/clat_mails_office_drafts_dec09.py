# Copyright (c) 2026, TFSS and contributors
"""CLAT mails (2026-12-09): the Admissions Office's 2027 drafts ("Draft Email Templates for CLAT
Admissions"):

- new "CLAT - Form Reminder" mail (draft "Reminder to fill the details"), linked in CLAT Admission
  Settings > Mail Templates;
- Form Received / Corrections Received follow the acknowledgement drafts;
- Interview: Admission Notification link, bold labels, the 5-minute line in bold + underline;
- Returned for Correction: re-upload steps as bullets;
- Provisional Acceptance and University Fee (BA LLB and LLM): the drafts' bold text, the
  notification's date, the deadlines' formats, bullets.

A saved template is replaced only when it is still the previous default (fingerprint below), so
office edits are kept and reported in the log. Safe to run again.
"""

import hashlib

import frappe

# template -> (fingerprint of the previous default body, previous default subject)
PREVIOUS = {
	"CLAT - Interview Schedule": (
		"6232770cce001fde",
		"CLAT {{ round.clat_year }}: Online Document Verification Interview{{ ' - ' ~ fmt_date(doc.interview_date) if doc.interview_date }}",
	),
	"CLAT - Returned for Correction": (
		"0152650fb2f58f4e",
		"CLAT {{ round.clat_year }}: Document Verification Status \u2013 Action Required",
	),
	"CLAT - Provisional Acceptance (BA LLB)": (
		"0cf04eb28e962962",
		"Provisional Verification of Documents for Admission into the B.A., LL.B. (Hons.) Programme",
	),
	"CLAT - Provisional Acceptance (LLM)": (
		"d2a499e0e9338dbb",
		"Provisional Verification of Documents for Admission into the LL.M. Programme",
	),
	"CLAT - University Fee Payment (BA LLB)": (
		"285bdf9d4a3e3009",
		"CLAT {{ round.clat_year }}: Payment of University Fee - B.A., LL.B. (Hons.)",
	),
	"CLAT - University Fee Payment (LLM)": (
		"b9d8769e737309e7",
		"CLAT {{ round.clat_year }}: Payment of University Fee - LL.M.",
	),
	"CLAT - Form Received": (
		"ffe7d665a5ebb75b",
		"CLAT {{ round.clat_year }}: Application form received",
	),
	"CLAT - Corrections Received": (
		"59cbedb5a82d6509",
		"CLAT {{ round.clat_year }}: Corrected documents received",
	),
}


def fingerprint(html):
	return hashlib.sha256((html or "").strip().encode()).hexdigest()[:16]


def execute():
	from slcm.admission.clat.defaults import TEMPLATES, apply_defaults, with_buttons

	frappe.reload_doc("admission", "doctype", "clat_admission_settings")
	frappe.reload_doc("admission", "doctype", "clat_admission_candidate")
	frappe.reload_doc("admission", "doctype", "clat_admission_round")

	new = {name: (subject, with_buttons(body.strip())) for name, subject, body in TEMPLATES.values()}
	kept = []
	for name, (old_fp, old_subject) in PREVIOUS.items():
		if name not in new or not frappe.db.exists("Email Template", name):
			continue
		subject, html = frappe.db.get_value("Email Template", name, ["subject", "response_html"])
		new_subject, new_html = new[name]
		updates = {}
		if fingerprint(html) == old_fp:
			updates["response_html"] = new_html
		elif fingerprint(html) != fingerprint(new_html):
			kept.append(name)
		if subject == old_subject and subject != new_subject:
			updates["subject"] = new_subject
		if updates:
			frappe.db.set_value("Email Template", name, updates)

	# creates "CLAT - Form Reminder" and fills the empty Form Reminder Mail setting (keeps office choices)
	apply_defaults()
	frappe.clear_cache(doctype="CLAT Admission Settings")

	if kept:
		print("CLAT mails: edited by the office, left unchanged (update by hand):", ", ".join(kept))
