# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""University Fee documents as PDFs, in the Finance team's formats, for the portal, the "Fee
received" mail and staff:

- e_receipt: Electronic Fee Receipt, one per payment: the online payment (or a payment Finance recorded),
  or each bank transfer the office accepts, part payments included (payment_receipt_pdf); it goes with
  the mail sent for that payment
- receipt: Fee Receipt with the fees paid to CLAT, after the full fee is paid
- certificate: Fee Structure (print format "CLAT Fee Certificate"), for every candidate whatever the payment status
"""

import frappe
from frappe import _
from frappe.utils import flt

from slcm.admission.clat import CANDIDATE, SETTINGS

PRINT_FORMAT = "CLAT Fee Receipt"
FORMATS = {
	"e_receipt": ("CLAT Electronic Fee Receipt", "Electronic-Fee-Receipt"),
	"receipt": ("CLAT Fee Receipt", "Fee-Receipt"),
	"certificate": ("CLAT Fee Certificate", "Fee-Structure"),
}


OFFLINE = "CLAT Offline Payment"
# paise rounding must not leave a balance of ₹0.004 (as CLAT Offline Payment's TOLERANCE)
TOLERANCE = 0.5


def next_receipt_number() -> str:
	"""The next number of Settings → Receipt Series (one counter for every CLAT payment receipt)."""
	from frappe.model.naming import make_autoname

	return make_autoname(frappe.get_cached_doc(SETTINGS).receipt_series or "NLS-RPT-.#####")


def receipt_file_name(candidate, kind: str = "e_receipt") -> str:
	return f"{FORMATS[kind][1]}-{candidate.admit_card_number or candidate.name}.pdf"


def accepted_transfers(candidate_name: str) -> list:
	"""The candidate's accepted bank transfers in the order they were accepted (internal: callers check
	access)."""
	return frappe.get_all(
		OFFLINE,
		filters={"candidate": candidate_name, "status": "Accepted"},
		fields=["name", "amount", "utr", "bank_name", "payment_date", "reviewed_on", "receipt_number"],
		order_by="reviewed_on asc, creation asc",
	)


def paid_by_transfers(candidate) -> bool:
	"""The fee was booked from accepted bank transfers alone: its receipt number is the first transfer's
	and each transfer has its own Electronic Fee Receipt (no receipt for the fee as a whole)."""
	if candidate.university_fee_status != "Paid" or candidate.payment_mode != "Offline":
		return False
	if not candidate.receipt_number:
		return False
	return bool(
		frappe.db.exists(
			OFFLINE,
			{"candidate": candidate.name, "status": "Accepted", "receipt_number": candidate.receipt_number},
		)
	)


def payment_context(candidate, payment) -> dict:
	"""What the Electronic Fee Receipt prints for one accepted bank transfer: its own receipt number and
	details, and where the fee stands with it (received so far, balance). `whole`: this transfer alone
	is the fee booked as paid, so the receipt lists the fee components as for an online payment."""
	parts = accepted_transfers(candidate.name)
	received, upto = 0.0, 0.0
	for r in parts:
		received += flt(r.amount)
		if r.name == payment.name:
			upto = received
	net = flt(candidate.net_fee_payable)
	whole = (
		candidate.university_fee_status == "Paid"
		and len(parts) == 1
		and abs(flt(payment.amount) - flt(candidate.fee_paid_amount)) <= TOLERANCE
	)
	return {
		"name": payment.name,
		"receipt_number": payment.receipt_number,
		"date": payment.reviewed_on,
		"mode": "Offline",
		"reference": payment.utr,
		"bank": payment.bank_name,
		"payment_date": payment.payment_date,
		"amount": flt(payment.amount),
		# the transfer's Fee Components (filled in, or set by the office) and its own remarks
		"components": [
			{"component": r.component, "amount": flt(r.amount)} for r in payment.get("fee_components") or []
		],
		"remarks": (payment.get("receipt_remarks") or "").strip(),
		"whole": whole,
		"net_fee_payable": net,
		"received": upto,
		"balance": max(net - upto, 0) if net - upto > TOLERANCE else 0,
	}


def clat_e_receipt_payment(doc):
	"""Jinja method for the Electronic Fee Receipt: the bank transfer it is printed for (payment_context),
	or None for the receipt of the fee as a whole (online payment, or a payment Finance recorded).
	Printed for a fee paid by bank transfers alone without naming one (desk print, Fee menu): the latest
	transfer, the one that completed the fee, so no receipt shows the fee as a whole under the first
	transfer's number."""
	flags = getattr(doc, "flags", None) or {}
	if flags.get("receipt_payment"):
		return flags["receipt_payment"]
	if getattr(doc, "doctype", None) == CANDIDATE and paid_by_transfers(doc):
		last = accepted_transfers(doc.name)[-1]
		return payment_context(doc, frappe.get_doc(OFFLINE, last.name))
	return None


def payment_receipt_file_name(candidate, payment) -> str:
	return f"Electronic-Fee-Receipt-{payment.receipt_number or payment.name}-{candidate.admit_card_number or candidate.name}.pdf"


# how much smaller a document that runs over one page is printed, tried in turn (1 = as designed)
PAGE_FITS = (1, 0.92, 0.84, 0.76, 0.68, 0.6, 0.5, 0.4)


def _one_page_pdf(candidate, kind: str) -> bytes:
	"""The fee document as a PDF of one page, always (NLSIU, 2026-12-31): one that runs over (many payments,
	long remarks, a long name) is printed again a little smaller until it fits. The print format reads
	`doc.flags.page_fit`: the text shrinks, the letterhead, width and footer stay as they are.
	Internal: callers check access; printing runs without Frappe's print permission check, because
	candidates are Guest users."""
	from io import BytesIO

	from pypdf import PdfReader

	previous = frappe.flags.ignore_print_permissions
	frappe.flags.ignore_print_permissions = True
	try:
		for fit in PAGE_FITS:
			candidate.flags.page_fit = fit
			pdf = frappe.get_print(
				CANDIDATE, candidate.name, FORMATS[kind][0], doc=candidate, as_pdf=True, no_letterhead=1
			)
			if len(PdfReader(BytesIO(pdf)).pages) == 1:
				break
		else:
			frappe.log_error(
				title="CLAT fee document over one page", message=f"{candidate.name}: {FORMATS[kind][0]}"
			)
		return pdf
	finally:
		frappe.flags.ignore_print_permissions = previous
		candidate.flags.pop("page_fit", None)


def payment_receipt_pdf(candidate, payment) -> bytes:
	"""The Electronic Fee Receipt of one accepted bank transfer (CLAT Offline Payment), part payments
	included. Callers check who may see it (as receipt_pdf)."""
	if payment.candidate != candidate.name or payment.status != "Accepted" or not payment.receipt_number:
		frappe.throw(_("This bank transfer has no receipt: only an approved transfer has one."))
	candidate.flags.receipt_payment = payment_context(candidate, payment)
	try:
		return _one_page_pdf(candidate, "e_receipt")
	finally:
		candidate.flags.pop("receipt_payment", None)


@frappe.whitelist(methods=["GET"])
def download_payment_receipt(payment: str):
	"""Staff (office app, desk): the Electronic Fee Receipt of one approved bank transfer."""
	if not isinstance(payment, str) or not payment:
		frappe.throw(_("Choose a bank transfer."))
	pay = frappe.get_doc(OFFLINE, payment)
	pay.check_permission("read")
	cand = frappe.get_doc(CANDIDATE, pay.candidate)
	cand.check_permission("read")
	frappe.response.filename = payment_receipt_file_name(cand, pay)
	frappe.response.filecontent = payment_receipt_pdf(cand, pay)
	frappe.response.type = "download"
	frappe.response.display_content_as = "attachment"


def receipt_pdf(candidate, kind: str = "e_receipt") -> bytes:
	"""One of the fee PDFs, on one page. Callers check who may see it (the portal session, or read
	permission for staff)."""
	if kind not in FORMATS:
		frappe.throw(_("Unknown fee document."))
	if kind == "certificate":
		if not candidate.total_fee:
			frappe.throw(_("The fee is not worked out yet for this candidate."))
	elif candidate.university_fee_status != "Paid":
		frappe.throw(_("The University Fee has not been paid yet."))
	return _one_page_pdf(candidate, kind)


@frappe.whitelist(methods=["GET"])
def download_fee_document(candidate: str, kind: str = "receipt"):
	"""Staff (office app, desk): one of the candidate's fee PDFs, opened in the browser. Not Frappe's own
	download_pdf, which prints what runs over on a second page."""
	if not isinstance(candidate, str) or not candidate:
		frappe.throw(_("Choose a candidate."))
	doc = frappe.get_doc(CANDIDATE, candidate)
	doc.check_permission("read")
	frappe.response.filecontent = receipt_pdf(doc, kind)
	frappe.response.filename = receipt_file_name(doc, kind)
	frappe.response.type = "pdf"


def _amt(v) -> str:
	return frappe.utils.fmt_money(v or 0, precision=0, currency=None)


def remarks_context(candidate) -> dict:
	"""What the remarks template can use (listed in the Settings field's description)."""
	r = frappe.get_cached_doc("CLAT Admission Round", candidate.admission_round)
	yr = frappe.utils.cint(r.clat_year) or 2027
	return {
		"doc": candidate,
		"candidate_name": candidate.candidate_name,
		"clat_year": yr,
		"academic_year": f"{yr}-{(yr + 1) % 100:02d}",
		"allotment_list": r.allotment_list or "",
		"round": r.name,
		"clat_fees": frappe.utils.flt(candidate.less_counselling_fee)
		+ frappe.utils.flt(candidate.less_confirmation_fee),
		"financial_aid": frappe.utils.flt(candidate.less_financial_aid),
		# University Financial Aid by component (fee waiver on Tuition and Facilities / Housing)
		"aid_tuition": frappe.utils.flt(candidate.less_aid_tuition_fee),
		"aid_housing": frappe.utils.flt(candidate.less_aid_housing_fee),
		"programme": "One year LL.M"
		if candidate.programme_level == "PG"
		else "five years B.A., LL.B (Hons.)",
		"amount_paid": frappe.utils.flt(candidate.fee_paid_amount),
		"payment_mode": candidate.payment_mode or "",
		"amt": _amt,
	}


def render_remarks(template: str, candidate) -> str:
	# the template is written by the Admissions Office in CLAT Admission Settings (like the mail templates)
	return frappe.render_template(template, remarks_context(candidate)).strip()  # nosemgrep: frappe-ssti


# Fee Receipt remarks when Settings → Fee Receipt Remarks is empty (Finance's wording)
DEFAULT_FEE_RECEIPT_REMARKS = (
	"{% if clat_fees %}The Confirmation fee and Counselling registration fee are paid to CLAT directly."
	" These amounts will be transferred to the University from CLAT once the admission process is"
	" completed.{% endif %}"
)
# Fee Structure: the paragraph under "For Education Loan Purpose" and the line above the bank account
# (Finance sends the final wording; until then, the wording the Fee Structure always had)
DEFAULT_FEE_STRUCTURE_INTRO = (
	"This is to certify that {{ candidate_name }} (admit card number : {{ doc.admit_card_number }},"
	" application number : {{ doc.application_number or '-' }}) has applied for {{ programme }} programme"
	" for the Academic Year (AY) {{ academic_year }} in this University and is required to pay following fee."
)
DEFAULT_FEE_STRUCTURE_BANK_NOTE = (
	"The amount sanctioned towards fees may be remitted to the University bank account provided below:"
)
# Fee Structure: the note above the bank account, Finance's wording on the SLCM Fee Certificate
DEFAULT_FEE_STRUCTURE_NOTE = (
	"Note: The fees / charges are provisional and subject to ratification & revision by the governing"
	" authorities of the University."
)
# template kind → (Settings field, default template)
REMARKS = {
	"receipt": ("fee_receipt_remarks", DEFAULT_FEE_RECEIPT_REMARKS),
	"structure_intro": ("fee_structure_intro", DEFAULT_FEE_STRUCTURE_INTRO),
	"structure_bank": ("fee_structure_bank_note", DEFAULT_FEE_STRUCTURE_BANK_NOTE),
	"structure_note": ("fee_structure_note", DEFAULT_FEE_STRUCTURE_NOTE),
}

# Finance's SLCM fee certificate set-up (CFO signature, seal, University bank account): the CLAT fee
# documents use it wherever CLAT Admission Settings leaves the value empty, so it is kept in one place
FEE_CERTIFICATE_SETTINGS = "Fee Certificate Settings"


def _fee_certificate_settings():
	return frappe.get_cached_doc(FEE_CERTIFICATE_SETTINGS)


def _image_uri(file_url) -> str:
	"""An attached image as a data URI, its blank border cropped (as on the SLCM fee certificate), so a
	signature lines up on the right margin. Empty when the file is missing."""
	if not file_url:
		return ""
	from slcm.slcm.doctype.fee_certificate_request.fee_certificate_request import _trimmed_image_b64

	b64 = _trimmed_image_b64(file_url)
	return f"data:image/png;base64,{b64}" if b64 else ""


def clat_pdf_true_scale() -> bool:
	"""Jinja method: True when this server's wkhtmltopdf prints CSS at true size (the patched-Qt build of
	Frappe Cloud and the official packages); the unpatched build (e.g. Ubuntu's package) shrinks it to
	about 0.765. The fee documents size their one-A4 page box for the build in use, so the footer lands
	at the foot of the page on both (as the SLCM Fee Certificate does)."""
	from slcm.slcm.doctype.fee_certificate_request.fee_certificate_request import pdf_true_scale

	return pdf_true_scale()


def clat_fee_signatory() -> dict:
	"""Jinja method: the signature block of the Fee Structure and the Fee Receipt.

	CLAT Admission Settings → Signature and seal when set (the image carries the designation);
	otherwise the CFO signature and seal in Fee Certificate Settings. The designation is printed as
	text when no image carries it; with no signature anywhere it stands alone, to be signed by hand.
	"""
	s = frappe.get_cached_doc(SETTINGS)
	fc = _fee_certificate_settings()
	designation = fc.cfo_designation or "Chief Finance Officer"
	if s.fee_doc_signature:
		signature, seal, carries_designation = s.fee_doc_signature, None, True
	else:
		signature, seal = fc.cfo_signature, fc.seal_image
		carries_designation = bool(signature and fc.signature_includes_designation)
	return {
		"signature": _image_uri(signature),
		"seal": _image_uri(seal),
		"designation": "" if carries_designation else designation,
		"university": "" if carries_designation else (s.university_name or fc.institute_name or ""),
	}


def clat_fee_bank_rows() -> list[list[str]]:
	"""Jinja method: the University bank account on the Fee Structure, as (label, value) rows, blank
	values left out. CLAT Admission Settings → Bank when its account number is set, otherwise the
	account in Fee Certificate Settings."""
	s = frappe.get_cached_doc(SETTINGS)
	if s.bank_account_number:
		values = (
			s.bank_account_holder or s.university_name,
			s.bank_account_number,
			s.bank_ifsc,
			s.bank_name,
			s.bank_branch,
			s.bank_account_type,
		)
	else:
		fc = _fee_certificate_settings()
		values = (
			fc.bank_account_name or fc.institute_name,
			fc.bank_account_no,
			fc.bank_ifsc_code,
			fc.bank_name,
			fc.bank_branch,
			fc.bank_account_type,
		)
	labels = ("Account Holder Name", "Account Number", "IFSC", "Bank Name", "Branch", "Account Type")
	if not values[1]:
		return []  # no account number: no bank details at all
	return [[label, value] for label, value in zip(labels, values, strict=True) if value]


def clat_receipt_remarks(candidate, kind: str = "e_receipt") -> str:
	"""Jinja method for the CLAT fee documents: the Settings template of this kind (REMARKS) rendered for
	this candidate.
	A template that fails never breaks the receipt (or the fee received mail): the default is used."""
	if kind == "e_receipt":
		# no general remarks on the Electronic Fee Receipt any more (2026-12-31): only the transfer's own
		# Receipt Remarks. A print format cached during a deploy, or a custom one, may still ask for them.
		return ""
	field, default = REMARKS[kind]
	template = (frappe.db.get_single_value("CLAT Admission Settings", field) or "").strip()
	if template:
		try:
			return render_remarks(template, candidate)
		except Exception:
			frappe.log_error(title=f"CLAT {kind} remarks", message=frappe.get_traceback())
	return render_remarks(default, candidate)


def clat_e_receipt_remarks(candidate) -> str:
	"""Old name of clat_receipt_remarks(candidate, "e_receipt"), kept so a print format still cached by a
	running worker during a deploy (or copied into a custom format) keeps printing. Always empty."""
	return clat_receipt_remarks(candidate, "e_receipt")


def clat_fee_payment_rows(candidate) -> list[dict]:
	"""Jinja method for the Fee Receipt: one row per payment that makes up the University Fee booked as
	paid (Finance), oldest first, each a dict of date, mode, reference, bank and amount.
	- Offline: every bank transfer the office accepted (CLAT Offline Payment), then the balance Finance
	  recorded directly, if any (its reference and bank are the ones not taken by a transfer).
	- Online: the one gateway payment (online payment is refused once a transfer was accepted).
	The rows add up to fee_paid_amount."""
	from slcm.admission.doctype.clat_offline_payment.clat_offline_payment import TOLERANCE, _join

	paid = flt(candidate.fee_paid_amount)
	if candidate.university_fee_status != "Paid" or paid <= 0:
		return []
	if candidate.payment_mode != "Offline":
		pr = (
			frappe.db.get_value(
				"SLCM Payment Request",
				candidate.payment_request,
				["gateway_payment_id", "razorpay_payment_id", "payment_gateway"],
				as_dict=True,
			)
			if candidate.payment_request
			else None
		)
		reference = (
			(pr.gateway_payment_id or pr.razorpay_payment_id) if pr else ""
		) or candidate.payment_reference
		gateway = (pr.payment_gateway if pr else "") or "Razorpay"
		return [
			_payment_row(
				candidate.fee_paid_on,
				candidate.payment_mode or "Online",
				reference,
				gateway,
				paid,
				candidate.receipt_number,
			)
		]
	parts = frappe.get_all(
		"CLAT Offline Payment",
		filters={"candidate": candidate.name, "status": "Accepted"},
		fields=["amount", "utr", "bank_name", "payment_date", "receipt_number"],
		order_by="payment_date asc, creation asc",
	)
	# each accepted transfer has its own receipt number (its Electronic Fee Receipt)
	rows = [
		_payment_row(p.payment_date, "Offline", p.utr, p.bank_name, p.amount, p.receipt_number) for p in parts
	]
	direct = paid - sum(flt(p.amount) for p in parts)
	if direct > TOLERANCE or not rows:
		utrs, banks = {p.utr for p in parts}, {p.bank_name for p in parts}

		def split(text):
			return [t for t in (text or "").split(", ") if t]

		rows.append(
			_payment_row(
				candidate.fee_paid_on,
				"Offline",
				_join(t for t in split(candidate.payment_reference) if t not in utrs),
				_join(t for t in split(candidate.payment_bank) if t not in banks),
				direct if parts else paid,
				candidate.receipt_number,
			)
		)
	return rows


def _payment_row(date, mode, reference, bank, amount, receipt=None) -> dict:
	return {
		"receipt": receipt or "-",
		"date": frappe.utils.format_date(date, "dd-MM-yyyy") if date else "-",
		"mode": mode,
		"reference": reference or "-",
		"bank": bank or "-",
		"amount": flt(amount),
	}
