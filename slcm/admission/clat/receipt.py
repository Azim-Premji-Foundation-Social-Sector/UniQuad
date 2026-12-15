# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""University Fee documents as PDFs, in the Finance team's formats, for the portal, the "Fee
received" mail and staff:

- e_receipt: Electronic Fee Receipt, made as soon as the fee is paid (goes with the mail)
- receipt: Fee Receipt with the fees paid to CLAT, after the full fee is paid
- certificate: Fee Structure (print format "CLAT Fee Certificate"), for every candidate whatever the payment status
"""

import frappe
from frappe import _

from slcm.admission.clat import CANDIDATE

PRINT_FORMAT = "CLAT Fee Receipt"
FORMATS = {
	"e_receipt": ("CLAT Electronic Fee Receipt", "Electronic-Fee-Receipt"),
	"receipt": ("CLAT Fee Receipt", "Fee-Receipt"),
	"certificate": ("CLAT Fee Certificate", "Fee-Structure"),
}


def receipt_file_name(candidate, kind: str = "e_receipt") -> str:
	return f"{FORMATS[kind][1]}-{candidate.admit_card_number or candidate.name}.pdf"


def receipt_pdf(candidate, kind: str = "e_receipt") -> bytes:
	"""One of the fee PDFs. Callers check who may see it (the portal session, or read permission
	for staff); printing then runs without Frappe's print permission check, because candidates are
	Guest users."""
	if kind not in FORMATS:
		frappe.throw(_("Unknown fee document."))
	if kind == "certificate":
		if not candidate.total_fee:
			frappe.throw(_("The fee is not worked out yet for this candidate."))
	elif candidate.university_fee_status != "Paid":
		frappe.throw(_("The University Fee has not been paid yet."))
	previous = frappe.flags.ignore_print_permissions
	frappe.flags.ignore_print_permissions = True
	try:
		return frappe.get_print(
			CANDIDATE, candidate.name, FORMATS[kind][0], doc=candidate, as_pdf=True, no_letterhead=1
		)
	finally:
		frappe.flags.ignore_print_permissions = previous


# Electronic Fee Receipt remarks when Settings → E-Receipt Remarks is empty (Finance's wording)
DEFAULT_E_RECEIPT_REMARKS = (
	"University Fee, CLAT {{ clat_year }} counselling ({{ allotment_list }} Allotment List), AY {{ academic_year }}."
	"{% if clat_fees %} Confirmation Fee and Counselling Registration Fee paid to CLAT ({{ amt(clat_fees) }})"
	" are adjusted against the Tuition and Facilities fee.{% endif %}"
	"{% if aid_tuition %} University Financial Aid Fee Waiver ({{ amt(aid_tuition) }}) is adjusted against"
	" the Tuition and Facilities fee.{% endif %}"
	"{% if aid_housing %} University Financial Aid Fee Waiver ({{ amt(aid_housing) }}) is adjusted against"
	" the Housing fee.{% endif %}"
)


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
# template kind → (Settings field, default template)
REMARKS = {
	"e_receipt": ("e_receipt_remarks", DEFAULT_E_RECEIPT_REMARKS),
	"receipt": ("fee_receipt_remarks", DEFAULT_FEE_RECEIPT_REMARKS),
	"structure_intro": ("fee_structure_intro", DEFAULT_FEE_STRUCTURE_INTRO),
	"structure_bank": ("fee_structure_bank_note", DEFAULT_FEE_STRUCTURE_BANK_NOTE),
}


def clat_receipt_remarks(candidate, kind: str = "e_receipt") -> str:
	"""Jinja method for the CLAT fee documents: the Settings template of this kind (REMARKS) rendered for
	this candidate.
	A template that fails never breaks the receipt (or the fee received mail): the default is used."""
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
	running worker during a deploy (or copied into a custom format) keeps printing."""
	return clat_receipt_remarks(candidate, "e_receipt")
