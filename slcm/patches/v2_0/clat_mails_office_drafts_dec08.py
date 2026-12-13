# Copyright (c) 2026, TFSS and contributors
"""CLAT mails (2026-12-08): the "Returned for Correction" mail follows the Admissions Office draft
"Email Template - Document Returned for correction" (document list, re-upload steps, correction
deadline), and the Welcome / Admission Form mails link the programme's own financial aid form.

A saved template is replaced only when it is still the previous default (fingerprint below), so
office edits are kept and reported in the log. Safe to run again.
"""

import hashlib

import frappe

PREVIOUS = {
	"CLAT - Returned for Correction": (
		"d0a229f756155712",
		"CLAT {{ round.clat_year }}: Documents returned for correction",
	),
	"CLAT - Admission Form (BA LLB)": (
		"b46a559c0e07cddc",
		"CLAT {{ round.clat_year }}: Provisional Allotment to B.A., LL.B. (Hons.) Programme at {{ settings.university_short_name }}",
	),
	"CLAT - Admission Form (LLM)": (
		"fd5d5b2bc3bf3553",
		"CLAT {{ round.clat_year }}: Provisional Allotment to LL.M. Programme at {{ settings.university_short_name }}",
	),
}


def _fp(html):
	return hashlib.sha256((html or "").strip().encode()).hexdigest()[:16]


def execute():
	from slcm.admission.clat.defaults import TEMPLATES

	new = {name: (subject, body.strip()) for name, subject, body in TEMPLATES.values()}
	kept = []
	for name, (old_fp, old_subject) in PREVIOUS.items():
		if name not in new or not frappe.db.exists("Email Template", name):
			continue
		subject, html = frappe.db.get_value("Email Template", name, ["subject", "response_html"])
		new_subject, new_html = new[name]
		updates = {}
		if _fp(html) == old_fp:
			updates["response_html"] = new_html
		elif _fp(html) != _fp(new_html):
			kept.append(name)
		if subject == old_subject and subject != new_subject:
			updates["subject"] = new_subject
		if updates:
			frappe.db.set_value("Email Template", name, updates)
	if kept:
		print("CLAT mails: edited by the office, left unchanged (update by hand):", ", ".join(kept))
