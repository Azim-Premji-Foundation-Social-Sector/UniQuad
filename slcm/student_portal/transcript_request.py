"""Student Portal: Transcript Requests page data (pages/TranscriptRequest.vue).

Port of the old www/student-portal/transcript_request.py. Requests are created, paid, cancelled and
downloaded through the existing slcm.api.transcript_request endpoints.

Fix: the old page priced the request in the browser — ₹300 / 1000 / 500 / 500 / 150 when a fee was
left at 0 in Transcript Fee Settings, plus a tax line — while the server charges the configured fee
(0 when unset) and never adds tax. The fee shown now is the fee the request will carry.
"""

import frappe

from slcm.slcm.doctype.transcript_request.transcript_request import _get_fee_for_type

# (value stored, label shown, Transcript Fee Settings switch)
_TYPES = (
	("Interim Transcript", "Interim Transcript", "allow_interim"),
	("Final Transcript", "Provisional Transcript", "allow_final"),
	("Consolidated Marksheet", "Consolidated Marksheet — Graduation only", "allow_marksheet"),
	("Duplicate Transcript", "Duplicate Transcript", "allow_duplicate"),
	("Digital Transcript", "Digital Transcript (PDF)", "allow_digital"),
)
# Transcript Request stores "Final Transcript"; students see "Provisional Transcript"
TYPE_LABELS = {"Final Transcript": "Provisional Transcript"}

PENDING = {"Draft", "Payment Pending", "Submitted", "Under Review", "Approved"}
READY = {"Generated", "Delivered"}


def _settings():
	"""Transcript Fee Settings with the old page's defaults for anything unset."""
	out = frappe._dict({
		"enable_payment": 0,
		"allow_interim": 1, "allow_final": 1, "allow_marksheet": 1, "allow_duplicate": 1, "allow_digital": 1,
		"interim_fee": 0, "final_fee": 0, "marksheet_fee": 0, "duplicate_fee": 0, "digital_fee": 0,
		"restrict_final_to_graduates": 0, "max_processing_days": 5,
	})
	try:
		if frappe.db.exists("DocType", "Transcript Fee Settings"):
			doc = frappe.get_doc("Transcript Fee Settings", "Transcript Fee Settings")
			for key in out:
				val = getattr(doc, key, None)
				if val is not None:
					out[key] = val
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal: transcript settings")
	return out


def build(student: str) -> dict:
	s = _settings()
	payment = bool(frappe.utils.cint(s.enable_payment))
	types = []
	for value, label, switch in _TYPES:
		if not frappe.utils.cint(s.get(switch)):
			continue
		if value == "Final Transcript" and frappe.utils.cint(s.restrict_final_to_graduates):
			label = f"{label} — Graduation only"
		types.append({"value": value, "label": label, "fee": frappe.utils.flt(_get_fee_for_type(s, value)) if payment else 0})

	requests = frappe.get_all(
		"Transcript Request",
		filters={"student": student},
		fields=[
			"name", "transcript_type", "status", "payment_status", "razorpay_payment_status",
			"fee_amount", "payment_required", "requested_on", "purpose", "delivery_mode",
			"transcript_doc", "rejection_reason", "payment_reference",
		],
		order_by="requested_on desc, creation desc",
		ignore_permissions=True,  # the signed-in student's own requests only (filter above)
	)
	rows = [
		{
			"name": r.name,
			"transcript_type": r.transcript_type,
			"type_label": TYPE_LABELS.get(r.transcript_type, r.transcript_type),
			"status": r.status or "",
			"payment_status": r.payment_status or "",
			"gateway_status": r.razorpay_payment_status or "",
			"fee_amount": frappe.utils.flt(r.fee_amount),
			"payment_required": bool(r.payment_required),
			"requested_on": str(r.requested_on or ""),
			"purpose": r.purpose or "",
			"delivery_mode": r.delivery_mode or "",
			"rejection_reason": r.rejection_reason or "",
			"payment_reference": r.payment_reference or "",
			"can_download": bool(r.transcript_doc and r.status in READY),
			"can_pay": r.status == "Payment Pending" and bool(r.payment_required),
			"can_cancel": r.status in ("Draft", "Payment Pending"),
		}
		for r in requests
	]
	return {
		"payment_enabled": payment,
		"types": types,
		"delivery_modes": ["Soft Copy (PDF)", "Hard Copy (Physical)", "Both"],
		"max_processing_days": frappe.utils.cint(s.max_processing_days) or 5,
		"has_published_results": bool(
			frappe.db.count("Student Result Publish", {"student": student, "is_published": 1})
		),
		"requests": rows,
		"pending_count": sum(1 for r in requests if r.status in PENDING),
		"ready_count": sum(1 for r in requests if r.status in READY),
	}
