# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""The round as the office's master sheet (same column order as the CLAT master sheets)."""

import frappe
from frappe.utils import format_date, format_datetime
from frappe.utils.xlsxutils import build_xlsx_response

from slcm.admission.clat import CANDIDATE

COLUMNS = [
	("Sl No", None),
	("Admit Card Number", "admit_card_number"),
	("Application No", "application_number"),
	("Name", "candidate_name"),
	("Gender", "gender"),
	("Mobile Number", "mobile"),
	("Alternate Number", "alternate_mobile"),
	("Email Id", "email"),
	("Counselling Fee Paid", "counselling_fee_paid"),
	("Rank", "clat_rank"),
	("Category", "category"),
	("Alloted Category", "allotted_category"),
	("Horizontal Category", "horizontal_category"),
	("Candidate Status (Consortium)", "consortium_status"),
	("Status", "status"),
	("Form Submitted On", "form_submitted_on"),
	("Date", "interview_date"),
	("Slot", "interview_time"),
	("Meeting Link", "meeting_link"),
	("Teams Meeting ID", "meeting_id"),
	("Passcode", "meeting_passcode"),
	("Person", "verifier"),
	("Document Verification Status", "document_verification_status"),
	("Interview Status", "interview_status"),
	("Second Verification", "second_verification_done"),
	("Remarks", "verification_remarks"),
	("Confirmation Fee", "confirmation_fee_paid"),
	("Provisional Confirmation Mail Sent", "acceptance_mail_sent_on"),
	("Net Fee Payable", "net_fee_payable"),
	("University Fee", "university_fee_status"),
	("Fee Paid On", "fee_paid_on"),
	("Payment Reference", "payment_reference"),
	("Registration Mail Sent", "reporting_mail_sent_on"),
	("Reported On", "reported_on"),
	("Class XII Compliance", "class_xii_compliance"),
	("Student", "student"),
	("Office Remarks", "remarks"),
]
DATE_FIELDS = {"interview_date", "reported_on"}
DATETIME_FIELDS = {"form_submitted_on", "acceptance_mail_sent_on", "fee_paid_on", "reporting_mail_sent_on"}
CHECK_FIELDS = {"second_verification_done", "confirmation_fee_paid"}


def build_master_sheet(round_doc):
	fields = [f for _, f in COLUMNS if f]
	rows = frappe.get_list(
		CANDIDATE,
		filters={"admission_round": round_doc.name},
		fields=fields,
		order_by="clat_rank asc, creation asc",
		limit_page_length=0,
	)
	data = [[label for label, _ in COLUMNS]]
	for i, r in enumerate(rows, start=1):
		line = []
		for _label, f in COLUMNS:
			if not f:
				line.append(i)
				continue
			v = r.get(f)
			if f in DATE_FIELDS and v:
				v = format_date(v)
			elif f in DATETIME_FIELDS and v:
				v = format_datetime(v)
			elif f in CHECK_FIELDS:
				v = "YES" if v else "NO"
			line.append(v if v is not None else "")
		data.append(line)
	build_xlsx_response(data, frappe.scrub(round_doc.name)[:60] + "_master_sheet")
