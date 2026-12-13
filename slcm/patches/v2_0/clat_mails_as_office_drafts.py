# Copyright (c) 2026, TFSS and contributors
"""CLAT mails reworded to the Admissions Office drafts (Welcome Message, Teams interview cover mail,
Provisional Verification letter, Payment Gateway mail) with login guidance, and fixes for empty
values ("None", "stands form sent").

A saved Email Template is replaced only when it is still one of the versions shipped before (its
fingerprint is listed below), so a template the office has edited is left alone and reported in the
log. Safe to run again: a template already on the new text no longer matches an old fingerprint.
"""

import hashlib

import frappe

# Email Template name -> fingerprints (sha256[:16] of the stripped HTML) of every earlier default:
# as first created, after the button patch, and after the login-help patch.
OLD_DEFAULTS = {
	"CLAT - Admission Form (BA LLB)": {
		"subject": "CLAT {{ round.clat_year }}: Provisional Allotment to B.A., LL.B. (Hons.) Programme at {{ settings.university_short_name }}",
		"bodies": ("4ee7a0aa3ff96351", "b4329286a12b3e57", "c32350a490cbfcc5"),
	},
	"CLAT - Admission Form (LLM)": {
		"subject": "CLAT {{ round.clat_year }}: Provisional Allotment to LL.M. Programme at {{ settings.university_short_name }}",
		"bodies": ("1db3053402cf0192", "dd2657fc20289715", "f9d0b89deeea64f8"),
	},
	"CLAT - Interview Schedule": {
		"subject": "CLAT {{ round.clat_year }}: Online Document Verification Interview - {{ fmt_date(doc.interview_date) }}",
		"bodies": ("187dfe0e75469aae", "49154e3a2db36706", "ba185bb91f580631"),
	},
	"CLAT - Document Deficiency": {
		"subject": "CLAT {{ round.clat_year }}: Documents required for your admission verification",
		"bodies": ("0d5beaca78569678", "66c56b38b967df5d", "aaed7af3cfc96726"),
	},
	"CLAT - Provisional Acceptance (BA LLB)": {
		"subject": "Provisional Verification of Documents for Admission into the B.A., LL.B. (Hons.) Programme",
		"bodies": ("0cd4b079a883ccd8",),
	},
	"CLAT - Provisional Acceptance (LLM)": {
		"subject": "Provisional Verification of Documents for Admission into the LL.M. Programme",
		"bodies": ("1d23f18276049c97",),
	},
	"CLAT - University Fee Payment (BA LLB)": {
		"subject": "CLAT {{ round.clat_year }}: Payment of University Fee - B.A., LL.B. (Hons.)",
		"bodies": ("01c44f2961101b17", "0d75bde43af13121", "cc99f82de742a370"),
	},
	"CLAT - University Fee Payment (LLM)": {
		"subject": "CLAT {{ round.clat_year }}: Payment of University Fee - LL.M.",
		"bodies": ("51f6167e05871f39", "ca8220a6c43c8407", "fff41878ef672a77"),
	},
	"CLAT - Fee Payment Reminder": {
		"subject": "Reminder: University Fee due by {{ fmt_datetime(round.fee_deadline) }}",
		"bodies": ("00d0d618ac98281e", "c7cc74c79d7a05e3", "fae6ff9778577de5"),
	},
	"CLAT - Fee Received": {
		"subject": "CLAT {{ round.clat_year }}: University Fee received",
		"bodies": ("c8531b7b5b14a544",),
	},
	"CLAT - Admission Cancelled": {
		"subject": "CLAT {{ round.clat_year }}: Your provisional admission to {{ settings.university_short_name }}",
		"bodies": ("4cc1deeedfa006e5",),
	},
	"CLAT - Reporting Day": {
		"subject": "CLAT {{ round.clat_year }}: Reporting for admission registration on {{ fmt_date(round.reporting_date) }}",
		"bodies": ("61daef5c89e0e90f",),
	},
	"CLAT - Form Received": {
		"subject": "CLAT {{ round.clat_year }}: Application form received",
		"bodies": ("afcde686927b76f0",),
	},
	"CLAT - Corrections Received": {
		"subject": "CLAT {{ round.clat_year }}: Corrected documents received",
		"bodies": ("4201aa060e3eea9c",),
	},
	"CLAT - Class XII Marksheet Reminder": {
		"subject": "Reminder: submit your Class XII marksheet by {{ fmt_date(round.class_xii_deadline) }}",
		"bodies": ("004c25d78bfd31ff", "5647f4de23acd18e", "71e277cb0f6912d9"),
	},
}


def _fp(html: str) -> str:
	return hashlib.sha256((html or "").strip().encode()).hexdigest()[:16]


def execute():
	from slcm.admission.clat.defaults import TEMPLATES

	new_by_name = {name: (subject, body.strip()) for name, subject, body in TEMPLATES.values()}
	# renamed later (clat_returned_for_correction); on a site that still has the old name, use the new text
	new_by_name["CLAT - Document Deficiency"] = new_by_name.get("CLAT - Returned for Correction")
	kept = []
	for name, old in OLD_DEFAULTS.items():
		if name not in new_by_name or not frappe.db.exists("Email Template", name):
			continue
		subject, html = frappe.db.get_value("Email Template", name, ["subject", "response_html"])
		new_subject, new_html = new_by_name[name]
		updates = {}
		if _fp(html) in old["bodies"]:
			updates["response_html"] = new_html
		elif _fp(html) != _fp(new_html):
			kept.append(name)
		if subject == old["subject"] and subject != new_subject:
			updates["subject"] = new_subject
		if updates:
			frappe.db.set_value("Email Template", name, updates)
	if kept:
		print("CLAT mails: edited by the office, left unchanged (update by hand):", ", ".join(kept))
