"""Take the Razorpay gateway charge out of Application Fee receipts (and their PDFs).

When the applicant bears the gateway fee, Razorpay's payment amount is the order amount
plus its fee (with GST). Receipts recorded that gross amount, so the fee showed as excess
and raised an overpayment refund. Fix the receipts, re-sync the applicant and fee
assignment, and withdraw open refunds that only existed because of the charge.
"""

import json

import frappe
from frappe.utils import flt

from slcm.api.service.razorpay_utils import credited_amount_rupees

REASON = "Withdrawn: the amount was the payment gateway charge, not excess Application Fee."


def execute():
	fixed = {}
	seen = set()
	for row in _gateway_receipts():
		if row.name in seen:
			continue
		credited = _credited(row)
		if credited is not None and flt(row.net_amount, 2) - credited > 0.01:
			seen.add(row.name)
			_fix_receipt(row.name, credited)
			fixed.setdefault(row.applicant, []).append(row.name)
	for applicant, receipts in fixed.items():
		_resync_applicant(applicant, receipts)
	print(f"Application Fee gateway charge removed from {sum(map(len, fixed.values()))} receipt(s): {fixed}")


def _gateway_receipts():
	return frappe.db.sql(
		"""SELECT r.name, r.applicant, r.net_amount, pr.amount AS order_amount, pr.gateway_response
		FROM `tabApplicant Payment Receipt` r
		JOIN `tabSLCM Payment Request` pr
		  ON pr.reference_doctype = 'Applicant' AND pr.reference_name = r.applicant
		 AND (pr.name = r.payment_reference OR pr.razorpay_payment_id = r.transaction_id
		      OR pr.transaction_id = r.transaction_id)
		WHERE r.docstatus < 2
		  AND IFNULL(r.offer_letter, '') = ''
		  AND IFNULL(r.fee_type, 'Application Fee') = 'Application Fee'
		  AND r.transaction_id LIKE 'pay\\_%%'
		  AND IFNULL(pr.gateway_response, '') LIKE '%%"fee"%%'""",
		as_dict=True,
	)


def _credited(row):
	"""Fee-only amount, or None when the stored response is not this receipt's gross payment."""
	try:
		payment = json.loads(row.gateway_response)
	except ValueError:
		return None
	if not isinstance(payment, dict) or abs(flt(payment.get("amount")) / 100 - flt(row.net_amount)) > 0.01:
		return None
	return credited_amount_rupees(payment, row.order_amount)


def _fix_receipt(name, amount):
	frappe.db.set_value("Applicant Payment Receipt", name, {"total_amount": amount, "net_amount": amount})
	frappe.db.sql(
		"""UPDATE `tabApplicant Receipt Component` SET amount = %(amt)s, total_amount = %(amt)s
		WHERE parent = %(name)s AND parenttype = 'Applicant Payment Receipt'""",
		{"amt": amount, "name": name},
	)
	_regenerate_pdf(name)


def _regenerate_pdf(name):
	"""The stored receipt PDF (mailed / bulk-downloaded) was printed with the gross amount.

	Drop it first: with no stored file, readers print the receipt live, so a failed
	regeneration still never serves the old amount.
	"""
	receipt = frappe.get_doc("Applicant Payment Receipt", name)
	if receipt.receipt_pdf:
		for file_name in frappe.get_all(
			"File",
			filters={"file_url": receipt.receipt_pdf, "attached_to_doctype": receipt.doctype, "attached_to_name": name},
			pluck="name",
		):
			frappe.delete_doc("File", file_name, ignore_permissions=True, force=True)
		receipt.db_set("receipt_pdf", None)
	receipt.generate_and_attach_pdf()


def _resync_applicant(applicant, receipts):
	from slcm.api.service.application_fee_refund_service import ApplicationFeeOverpayment
	from slcm.api.service.application_fee_service import sync_application_fee_assignment_for_applicant

	for refund in frappe.get_all(
		"Refund Request",
		filters={
			"applicant": applicant,
			"is_overpayment_refund": 1,
			"applicant_payment_receipt": ["in", receipts],
			"status": ["in", ("Draft", "Under Review", "Failed")],
		},
		pluck="name",
	):
		frappe.db.set_value("Refund Request", refund, {"status": "Rejected", "failure_message": REASON})
	sync_application_fee_assignment_for_applicant(applicant)
	ApplicationFeeOverpayment(applicant).reconcile(REASON)
