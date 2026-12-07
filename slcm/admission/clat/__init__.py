# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT counselling admission: the University's side of the CLAT Consortium allotment.

Flow (see spec/admission/clat-admission.md):
  Allotted -> Form Sent -> Form Submitted -> Interview Scheduled
    -> Provisionally Accepted | Documents Deficient | Rejected
    -> Fee Pending -> Fee Paid -> Admission Confirmed -> Enrolled
  Withdrawn / Cancelled / Rejected close a candidate.
"""

import frappe
from frappe.utils import get_url

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"
SETTINGS = "CLAT Admission Settings"

CLOSED_STATUSES = ("Withdrawn", "Cancelled", "Rejected")
FINAL_STATUSES = (*CLOSED_STATUSES, "Enrolled")

# Each mail: the settings field(s) holding its Email Template (UG, PG) and the candidate
# field stamped when it goes out.
MAIL_TYPES = {
	"form": {
		"label": "Admission Form",
		"template": ("tpl_form_ug", "tpl_form_pg"),
		"stamp": "form_mail_sent_on",
	},
	"interview": {
		"label": "Interview Schedule",
		"template": "tpl_interview",
		"stamp": "interview_mail_sent_on",
	},
	"deficiency": {
		"label": "Document Deficiency",
		"template": "tpl_deficiency",
		"stamp": "deficiency_mail_sent_on",
	},
	"acceptance": {
		"label": "Provisional Acceptance",
		"template": ("tpl_acceptance_ug", "tpl_acceptance_pg"),
		"stamp": "acceptance_mail_sent_on",
	},
	"fee": {
		"label": "University Fee Payment",
		"template": ("tpl_fee_ug", "tpl_fee_pg"),
		"stamp": "fee_mail_sent_on",
	},
	"fee_reminder": {
		"label": "Fee Reminder",
		"template": "tpl_fee_reminder",
		"stamp": "fee_reminder_sent_on",
	},
	"fee_received": {
		"label": "Fee Received",
		"template": "tpl_fee_received",
		"stamp": "fee_received_mail_sent_on",
	},
	"cancellation": {
		"label": "Admission Cancelled",
		"template": "tpl_cancellation",
		"stamp": "cancellation_mail_sent_on",
	},
	"form_received": {
		"label": "Application Form Received",
		"template": "tpl_form_received",
		"stamp": "form_received_mail_sent_on",
	},
	"corrections_received": {
		"label": "Corrected Documents Received",
		"template": "tpl_corrections_received",
		"stamp": "corrections_received_mail_sent_on",
	},
	"reporting": {"label": "Reporting Day", "template": "tpl_reporting", "stamp": "reporting_mail_sent_on"},
	"xii_reminder": {
		"label": "Class XII Reminder",
		"template": "tpl_xii_reminder",
		"stamp": "xii_reminder_sent_on",
	},
}

FEE_GROUP_SC_ST = "SC/ST"
FEE_GROUP_RESERVED = "OBC/BC/EWS/PwD"
FEE_GROUP_GENERAL = "General"


def get_settings():
	return frappe.get_cached_doc(SETTINGS)


def fee_category_group(doc) -> str:
	"""Fee column of the notification's fee table that applies to this candidate.

	Uses the candidate's own category and the allotted category: either one being SC/ST
	puts them in SC/ST; OBC, EWS or PwD puts them in the reserved column.
	"""
	cats = {doc.get("category") or "", doc.get("allotted_category") or ""}
	if cats & {"SC", "ST"}:
		return FEE_GROUP_SC_ST
	if cats & {"OBC", "EWS"} or doc.get("is_pwd"):
		return FEE_GROUP_RESERVED
	return FEE_GROUP_GENERAL


def portal_url(token: str) -> str:
	base = (get_settings().portal_base_url or "").strip().rstrip("/")
	path = f"/clat-admission?token={token}"
	return f"{base}{path}" if base else get_url(path)
