# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""University Fee for CLAT candidates through Razorpay (same plumbing as PACE / Offer Letter).

- create_order: SLCM Payment Request (reference = the candidate) + Razorpay order for checkout.js
- verify_payment: browser callback; checks the Razorpay signature and books the payment
- complete_from_gateway: used by the webhook and the 15-minute reconciler
  (slcm.api.service.razorpay_utils.complete_admission_payment_from_gateway)
"""

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, now_datetime

from slcm.admission.clat import CANDIDATE, ROUND

PR = "SLCM Payment Request"


def payment_window(candidate) -> tuple[bool, str]:
	"""(can pay now, reason if not)."""
	if candidate.university_fee_status == "Paid":
		return False, _("The University Fee is already paid.")
	if candidate.status != "Fee Pending":
		window = ""
		round_doc = frappe.get_cached_doc(ROUND, candidate.admission_round)
		if round_doc.fee_opens_on and round_doc.fee_deadline:
			window = " " + _("For this round, payment is open from {0} to {1}.").format(
				frappe.utils.format_date(round_doc.fee_opens_on, "dd MMMM yyyy"),
				frappe.utils.format_datetime(round_doc.fee_deadline, "dd MMMM yyyy, hh:mm a"),
			)
		return False, _(
			"You can pay after your documents are verified and the fee payment link is emailed to you."
		) + window
	if flt(candidate.net_fee_payable) <= 0:
		return False, _("The fee amount is not set yet. Please contact the Admissions Office.")
	round_doc = frappe.get_cached_doc(ROUND, candidate.admission_round)
	now = now_datetime()
	if round_doc.fee_opens_on and now.date() < get_datetime(round_doc.fee_opens_on).date():
		return False, _("Payment opens on {0}.").format(frappe.utils.format_date(round_doc.fee_opens_on))
	if round_doc.fee_deadline and now > get_datetime(round_doc.fee_deadline):
		return False, _("The fee deadline has passed. Please contact the Admissions Office.")
	return True, ""


def _latest_pr(candidate_name):
	return frappe.db.get_value(
		PR,
		{"reference_doctype": CANDIDATE, "reference_name": candidate_name, "docstatus": 1},
		"name",
		order_by="creation desc",
	)


def create_order(candidate) -> dict:
	ok, reason = payment_window(candidate)
	if not ok:
		frappe.throw(reason)
	amount = flt(candidate.net_fee_payable)
	gateway = frappe.db.get_value(ROUND, candidate.admission_round, "payment_gateway") or "Razorpay"

	pr = None
	pr_name = _latest_pr(candidate.name)
	if pr_name:
		pr = frappe.get_doc(PR, pr_name)
		if pr.status == "Paid":
			return {"already_paid": True}
		# a failed attempt or a changed amount needs a fresh request; a live "Requested" one is reused
		if pr.status == "Failed" or flt(pr.amount) != amount:
			from slcm.api.service.razorpay_utils import cancel_payment_request_for_retry

			cancel_payment_request_for_retry(pr)
			pr = None

	if not pr:
		pr = frappe.new_doc(PR)
		pr.payment_gateway = gateway
		pr.currency = "INR"
		pr.amount = amount
		pr.email_to = candidate.email
		pr.reference_doctype = CANDIDATE
		pr.reference_name = candidate.name
		pr.flags.ignore_permissions = True  # the candidate pays as Guest through their portal link
		pr.insert()
		pr.submit()

	from payments.utils import get_payment_gateway_controller

	from slcm.api.service.razorpay_utils import get_razorpay_client, prepare_checkout_order

	controller = get_payment_gateway_controller(gateway)
	description = _("University Fee - {0} - {1}").format(
		candidate.admit_card_number, candidate.candidate_name
	)
	order = prepare_checkout_order(
		get_razorpay_client(),
		controller,
		{"amount": amount, "currency": "INR", "receipt": pr.name[:40], "description": description[:255]},
		pr,
		amount,
	)
	order_id = (order or {}).get("id") or (order or {}).get("order_id") or ""
	if not order_id:
		frappe.throw(_("Could not start the payment. Please try again."))
	pr.db_set({"transaction_id": order_id, "razorpay_order_id": order_id})
	frappe.db.set_value(CANDIDATE, candidate.name, "payment_request", pr.name, update_modified=False)

	settings = frappe.get_single("Razorpay Settings")
	return {
		"order_id": order_id,
		"amount": round(amount * 100),
		"currency": "INR",
		"key_id": settings.api_key,
		"name": candidate.candidate_name,
		"email": candidate.email,
		"contact": candidate.mobile or "",
		"description": description,
	}


def verify_payment(
	candidate, razorpay_payment_id: str, razorpay_order_id: str, razorpay_signature: str
) -> dict:
	"""Browser callback after checkout. The signature proves Razorpay issued this payment for this order."""
	from slcm.api.service.razorpay_utils import get_razorpay_client

	pr_name = frappe.db.get_value(
		PR,
		{
			"reference_doctype": CANDIDATE,
			"reference_name": candidate.name,
			"docstatus": 1,
			"razorpay_order_id": razorpay_order_id,
		},
		"name",
	)
	if not pr_name:
		return {"status": "failed", "message": _("This payment does not belong to your admission record.")}

	client = get_razorpay_client()
	try:
		client.utility.verify_payment_signature(
			{
				"razorpay_order_id": razorpay_order_id,
				"razorpay_payment_id": razorpay_payment_id,
				"razorpay_signature": razorpay_signature,
			}
		)
	except Exception:
		frappe.log_error(
			title="CLAT payment signature mismatch", message=f"{candidate.name} {razorpay_order_id}"
		)
		return {
			"status": "failed",
			"message": _(
				"Payment could not be verified. If money was debited, it will be reconciled automatically."
			),
		}

	payment = client.payment.fetch(razorpay_payment_id)
	if payment.get("status") == "authorized":
		from slcm.api.service.razorpay_utils import capture_authorized_payment

		payment = (
			capture_authorized_payment(client, payment, round(flt(candidate.net_fee_payable) * 100))
			or payment
		)
	if payment.get("status") != "captured":
		return {
			"status": "pending",
			"message": _("Payment is being processed. This page will update once it is confirmed."),
		}

	done = complete_from_gateway(candidate.name, pr_name, razorpay_order_id, razorpay_payment_id, payment)
	return (
		{"status": "success"}
		if done
		else {
			"status": "failed",
			"message": _("Payment amount did not match. The Admissions Office will contact you."),
		}
	)


def complete_from_gateway(candidate_name, pr_name, order_id, payment_id, payment) -> bool:
	"""Idempotent: book a captured Razorpay payment on the PR and the candidate."""
	frappe.db.sql("SELECT name FROM `tabSLCM Payment Request` WHERE name = %s FOR UPDATE", pr_name)
	pr = frappe.get_doc(PR, pr_name)
	if pr.razorpay_order_id and pr.razorpay_order_id != order_id:
		return False
	# anti-replay: the same payment id must not settle a second request
	other = frappe.db.get_value(
		PR, {"razorpay_payment_id": payment_id, "name": ["!=", pr_name], "status": "Paid"}, "name"
	)
	if other:
		frappe.log_error(title="CLAT payment replay", message=f"{payment_id} already settles {other}")
		return False
	if (
		int(payment.get("amount") or 0) < round(flt(pr.amount) * 100)
		or payment.get("currency", "INR") != "INR"
	):
		frappe.log_error(
			title="CLAT payment amount mismatch",
			message=f"{pr_name}: {payment.get('amount')} {payment.get('currency')}",
		)
		return False

	if pr.status != "Paid":
		frappe.flags.payment_request_status_from_backend = True
		pr.db_set(
			{
				"status": "Paid",
				"gateway_status": "captured",
				"razorpay_payment_id": payment_id,
				"transaction_id": payment_id,
				"gateway_payment_id": payment_id,
				"payment_method": payment.get("method"),
				"paid_on": now_datetime(),
				"failure_message": None,
				"gateway_response": frappe.as_json(payment),
			}
		)
		frappe.flags.payment_request_status_from_backend = False

	frappe.db.sql("SELECT name FROM `tabCLAT Admission Candidate` WHERE name = %s FOR UPDATE", candidate_name)
	candidate = frappe.get_doc(CANDIDATE, candidate_name)
	if candidate.university_fee_status != "Paid":
		candidate.record_fee_payment(
			flt(payment.get("amount")) / 100, "Online", payment_id, payment_request=pr_name
		)
	return True


def sync_after_webhook(pr_name: str):
	"""Webhook marked the PR captured: book it on the candidate (polls Razorpay for the payment)."""
	if frappe.db.get_value(PR, pr_name, "reference_doctype") != CANDIDATE:
		return
	from slcm.api.service.razorpay_utils import reconcile_payment_request_record

	pr = frappe.get_doc(PR, pr_name)
	if (
		pr.status == "Paid"
		and frappe.db.get_value(CANDIDATE, pr.reference_name, "university_fee_status") == "Paid"
	):
		return
	reconcile_payment_request_record(pr.as_dict())
