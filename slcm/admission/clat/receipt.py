# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""University Fee documents as PDFs, in the Finance team's formats, for the portal, the "Fee
received" mail and staff:

- e_receipt: Electronic Fee Receipt, made as soon as the fee is paid (goes with the mail)
- receipt: Fee Receipt with the fees paid to CLAT, after the full fee is paid
- certificate: Fee Certificate (fee structure), for every candidate whatever the payment status
"""

import frappe
from frappe import _

from slcm.admission.clat import CANDIDATE

PRINT_FORMAT = "CLAT Fee Receipt"
FORMATS = {
	"e_receipt": ("CLAT Electronic Fee Receipt", "Electronic-Fee-Receipt"),
	"receipt": ("CLAT Fee Receipt", "Fee-Receipt"),
	"certificate": ("CLAT Fee Certificate", "Fee-Certificate"),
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
