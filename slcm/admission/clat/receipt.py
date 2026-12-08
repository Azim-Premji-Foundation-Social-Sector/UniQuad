# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""University Fee receipt (print format "CLAT Fee Receipt") as a PDF, for the portal download,
the "Fee received" mail and staff."""

import frappe
from frappe import _

from slcm.admission.clat import CANDIDATE

PRINT_FORMAT = "CLAT Fee Receipt"


def receipt_file_name(candidate) -> str:
	return f"University-Fee-Receipt-{candidate.admit_card_number or candidate.name}.pdf"


def receipt_pdf(candidate) -> bytes:
	"""The receipt of a paid University Fee. Callers check who may see it (the portal session, or
	read permission for staff); printing then runs without Frappe's print permission check, because
	candidates are Guest users."""
	if candidate.university_fee_status != "Paid":
		frappe.throw(_("The University Fee has not been paid yet."))
	previous = frappe.flags.ignore_print_permissions
	frappe.flags.ignore_print_permissions = True
	try:
		return frappe.get_print(
			CANDIDATE, candidate.name, PRINT_FORMAT, doc=candidate, as_pdf=True, no_letterhead=1
		)
	finally:
		frappe.flags.ignore_print_permissions = previous
