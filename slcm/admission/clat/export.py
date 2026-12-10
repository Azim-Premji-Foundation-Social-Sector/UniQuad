# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""The round as the office's master sheet (same column order as the CLAT master sheets)."""

import io

import frappe
from frappe.desk.utils import provide_binary_file
from frappe.utils import format_date, format_datetime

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
	("Allotted Seat", "seat_reservation"),  # both columns read together, e.g. PWD-SC-Karnataka
	("Candidate Status (Consortium)", "consortium_status"),
	("Status", "status"),
	("Form Submitted On", "form_submitted_on"),
	("Date", "interview_date"),
	("Slot", "interview_time"),
	("Meeting Link", "meeting_link"),
	("Meeting ID", "meeting_id"),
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
	send_office_xlsx(data, frappe.scrub(round_doc.name)[:60] + "_master_sheet", sheet_title="Master Sheet")


NLS = "920C24"
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _safe(v):
	"""Text that Excel would run as a formula (a name or remark typed as =..., +..., @...) stays text."""
	if isinstance(v, str) and v.startswith(FORMULA_START):
		return "'" + v
	return v


def office_xlsx(rows: list[list], sheet_title: str = "Sheet1", freeze_cols: int = 4) -> bytes:
	"""Excel like the office's master sheet: bold maroon header that stays on top, the first
	`freeze_cols` columns (Sl No, Admit Card Number, Application No, Name) fixed while scrolling right,
	filter arrows and readable column widths."""
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
	from openpyxl.utils import get_column_letter

	wb = Workbook()
	ws = wb.active
	ws.title = sheet_title[:31]
	for row in rows:
		ws.append([_safe(v) for v in row])

	thin = Side(style="thin", color="BFBFBF")
	header_fill = PatternFill("solid", fgColor=NLS)
	for cell in ws[1]:
		cell.font = Font(bold=True, color="FFFFFF")
		cell.fill = header_fill
		cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
		cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
	ws.row_dimensions[1].height = 32

	for idx, header in enumerate(rows[0] if rows else [], start=1):
		longest = max(
			(len(str(r[idx - 1])) for r in rows[1:200] if idx - 1 < len(r) and r[idx - 1] is not None),
			default=0,
		)
		ws.column_dimensions[get_column_letter(idx)].width = max(
			10, min(45, max(len(str(header)) * 0.9, longest) + 2)
		)

	# header row + first columns stay visible while scrolling
	ws.freeze_panes = ws.cell(row=2, column=freeze_cols + 1)
	if rows and len(rows) > 1:
		ws.auto_filter.ref = f"A1:{get_column_letter(len(rows[0]))}{len(rows)}"

	buf = io.BytesIO()
	wb.save(buf)
	return buf.getvalue()


def send_office_xlsx(rows, filename, sheet_title="Sheet1", freeze_cols=4):
	provide_binary_file(filename, "xlsx", office_xlsx(rows, sheet_title, freeze_cols))
