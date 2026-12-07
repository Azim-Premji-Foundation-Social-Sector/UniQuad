"""Refund Application Fee that an applicant paid above the fee for their current category.

The excess comes from a category change (or a payment captured after one). Open
Refund Requests always add up to the current excess, so a category that flips back
cancels its pending refund instead of charging the applicant again.
"""

import frappe
from frappe import _
from frappe.utils import flt, now_datetime

from slcm.api.service.application_fee_service import (
	get_application_fee_paid_amount,
	get_application_fee_receipts,
	sync_application_fee_assignment_for_applicant,
)

FINANCE_ROLES = ("Accounts Manager", "slcm_FINO Officer", "System Manager")
OPEN_STATUSES = ("Draft", "Under Review")
IN_FLIGHT_STATUSES = ("Approved", "Processing")
APPROVABLE_STATUSES = ("Under Review", "Failed")


class ApplicationFeeOverpayment:
	def __init__(self, applicant_name):
		self.applicant_name = applicant_name

	def reconcile(self, reason):
		"""Match open overpayment refunds to the current excess. Returns new Refund Request names."""
		needed = max(0.0, flt(self.excess() - self._total(IN_FLIGHT_STATUSES), 2))
		open_rows = self._refunds(OPEN_STATUSES)
		if flt(sum(flt(r.refund_amount) for r in open_rows), 2) == needed:
			return []
		self._supersede(open_rows)
		return self._create(needed, reason) if needed > 0 else []

	def excess(self):
		fee_status, fee = frappe.db.get_value(
			"Applicant", self.applicant_name, ["application_fee_status", "application_fee_amount"]
		)
		if (fee_status or "").strip() == "Waived" or flt(fee) <= 0:
			return 0.0
		return max(0.0, flt(get_application_fee_paid_amount(self.applicant_name) - flt(fee), 2))

	def _create(self, amount, reason):
		"""Refund from the newest receipts first; one Refund Request per receipt (Razorpay refunds per payment)."""
		names = []
		assignment = self._assignment()
		for receipt in reversed(get_application_fee_receipts(self.applicant_name)):
			if amount <= 0:
				break
			receipt_amount = flt(receipt.net_amount or receipt.total_amount, 2)
			take = min(amount, flt(receipt_amount - _refunded_on_receipt(receipt.name), 2))
			if take <= 0:
				continue
			names.append(self._insert(receipt, receipt_amount, take, assignment, reason))
			amount = flt(amount - take, 2)
		if amount > 0:
			frappe.log_error(
				f"{self.applicant_name}: {amount} excess not covered by any receipt.",
				"Application Fee Overpayment Refund",
			)
		return names

	def _insert(self, receipt, receipt_amount, refund_amount, assignment, reason):
		refund = frappe.new_doc("Refund Request")
		refund.update({
			"applicant": self.applicant_name,
			"is_overpayment_refund": 1,
			"status": "Under Review",
			"applicant_fee_assignment": assignment,
			"applicant_payment_receipt": receipt.name,
			"razorpay_payment_id": receipt.transaction_id,
			"amount_paid": receipt_amount,
			"refund_amount": refund_amount,
			"refund_type": "Full" if refund_amount >= receipt_amount else "Partial",
			"refund_reason": reason,
		})
		refund.insert(ignore_permissions=True)
		return refund.name

	def _supersede(self, rows):
		for row in rows:
			frappe.db.set_value(
				"Refund Request",
				row.name,
				{"status": "Rejected", "failure_message": _("Superseded: the excess changed after a category change.")},
			)

	def _refunds(self, statuses):
		return frappe.get_all(
			"Refund Request",
			filters={"applicant": self.applicant_name, "is_overpayment_refund": 1, "status": ["in", statuses]},
			fields=["name", "refund_amount"],
		)

	def _total(self, statuses):
		return flt(sum(flt(r.refund_amount) for r in self._refunds(statuses)), 2)

	def _assignment(self):
		return frappe.db.get_value(
			"Applicant Fee Assignment",
			{"applicant": self.applicant_name, "fee_type": "Application Fee", "status": ["!=", "Cancelled"]},
			"name",
		)


def refund_application_fee_surplus(applicant_name, payment_ref):
	"""After a payment is recorded: raise a refund if it took the applicant above the fee.

	A captured payment is never rejected; the surplus (e.g. the fee dropped while the
	checkout was open) is returned through the normal approval flow.
	"""
	return ApplicationFeeOverpayment(applicant_name).reconcile(
		_("Payment {0} was more than the Application Fee due.").format(payment_ref or "")
	)


@frappe.whitelist(methods=["POST"])
def approve_overpayment_refund(refund_request: str) -> dict:
	"""Accounts: approve an overpayment refund. Online receipts are refunded through Razorpay at once."""
	refund = _get_overpayment_refund(refund_request)
	if refund.status not in APPROVABLE_STATUSES:
		frappe.throw(_("Only a refund that is Under Review or Failed can be approved."))
	refund.status = "Approved"
	refund.save(ignore_permissions=True)

	if not is_gateway_refund(refund):
		return {"status": "Approved", "manual": True, "message": _("Approved. Refund the amount by bank transfer, then record the reference.")}

	from slcm.admission_cancel_api import process_refund

	return process_refund(refund.name)


@frappe.whitelist(methods=["POST"])
def mark_overpayment_refund_processed(refund_request: str, reference: str) -> dict:
	"""Accounts: record a refund paid outside Razorpay (cash, cheque, bank transfer)."""
	refund = _get_overpayment_refund(refund_request)
	reference = (reference or "").strip()
	if not reference:
		frappe.throw(_("Refund reference is required."))
	if refund.status not in ("Approved", "Failed"):
		frappe.throw(_("Approve the refund before recording it as paid."))
	refund.db_set({
		"status": "Processed",
		"refund_reference": reference,
		"refund_date": now_datetime(),
		"failure_message": "",
	})
	refund.create_refund_transaction(status="Processed")
	on_overpayment_refund_processed(refund)
	return {"status": "Success", "message": _("Refund recorded as processed.")}


def on_overpayment_refund_processed(refund):
	"""Refresh Applicant / Fee Assignment figures and log the refund. Safe to call twice."""
	sync_application_fee_assignment_for_applicant(refund.applicant)
	if frappe.db.exists("Admission Audit Log", {"reference_name": refund.applicant, "remarks": ["like", f"%{refund.name}%"]}):
		return
	frappe.get_doc({
		"doctype": "Admission Audit Log",
		"reference_doctype": "Applicant",
		"reference_name": refund.applicant,
		"applicant": refund.applicant,
		"action": "Application Fee Refunded",
		"action_type": "Category Correction",
		"field_changed": "application_fee_refunded",
		"new_value": str(flt(refund.refund_amount, 2)),
		"reason": refund.refund_reason,
		"remarks": f"Refund Request {refund.name} | Ref: {refund.razorpay_refund_id or refund.refund_reference or '-'}",
		"performed_by": frappe.session.user,
		"performed_on": frappe.utils.now(),
		"user": frappe.session.user,
		"timestamp": frappe.utils.now(),
		"legal_relevance": "Fee",
	}).insert(ignore_permissions=True)


def cancel_open_application_fee_orders(applicant_name):
	"""Cancel unpaid application-fee Payment Requests so a stale checkout can't be paid."""
	from slcm.api.service.razorpay_utils import cancel_payment_request_for_retry

	names = frappe.get_all(
		"SLCM Payment Request",
		filters={
			"reference_doctype": "Applicant",
			"reference_name": applicant_name,
			"status": ["not in", ["Paid", "Cancelled"]],
			"docstatus": ["!=", 2],
		},
		pluck="name",
	)
	for name in names:
		cancel_payment_request_for_retry(frappe.get_doc("SLCM Payment Request", name))


def is_gateway_refund(refund):
	payment_id = (refund.razorpay_payment_id or "").strip()
	mode = frappe.db.get_value("Applicant Payment Receipt", refund.applicant_payment_receipt, "payment_mode")
	return payment_id.startswith("pay_") and (mode or "Online") == "Online"


def is_finance_user(user=None):
	return bool(set(FINANCE_ROLES) & set(frappe.get_roles(user)))


def _get_overpayment_refund(name):
	if not is_finance_user():
		frappe.throw(_("Only Accounts Manager or FINO Officer can action this refund."), frappe.PermissionError)
	refund = frappe.get_doc("Refund Request", name)
	if not refund.is_overpayment_refund:
		frappe.throw(_("{0} is not an Application Fee overpayment refund.").format(name))
	return refund


def _refunded_on_receipt(receipt_name):
	"""Refunds already taken (or pending) against one receipt, from any source."""
	rows = frappe.get_all(
		"Refund Request",
		filters={"applicant_payment_receipt": receipt_name, "status": ["not in", ["Rejected", "Failed"]]},
		pluck="refund_amount",
	)
	return flt(sum(flt(r) for r in rows), 2)
