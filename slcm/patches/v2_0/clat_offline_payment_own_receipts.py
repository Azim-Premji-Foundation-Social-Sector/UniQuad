"""Each approved bank transfer (CLAT Offline Payment) is a payment with its own receipt number and
Electronic Fee Receipt, part payments included (Finance, 2026-12-20).

- A fee booked from accepted transfers alone keeps its receipt number on its first transfer; every other
  approved transfer without a number of its own (empty, or the copy of the candidate's number the earlier
  patch put there) gets the next number of the receipt series. Pending and rejected transfers have none.
- The "Part Payment Received" mail template and its Settings field (apply_defaults).
Safe to run again: a transfer that already has a number of its own is left as it is."""

import frappe
from frappe.utils import flt

OFFLINE = "CLAT Offline Payment"
CANDIDATE = "CLAT Admission Candidate"
TOLERANCE = 0.5


def execute():
	if not frappe.db.table_exists(OFFLINE) or not frappe.db.has_column(OFFLINE, "receipt_number"):
		return
	from slcm.admission.clat.receipt import next_receipt_number

	# internal data fix (no user context): frappe.db directly, modified kept as it is
	frappe.db.set_value(
		OFFLINE,
		{"status": ["!=", "Accepted"], "receipt_number": ["is", "set"]},
		"receipt_number",
		None,
		update_modified=False,
	)
	for candidate in frappe.get_all(
		OFFLINE, filters={"status": "Accepted"}, distinct=True, pluck="candidate"
	):
		c = frappe.db.get_value(
			CANDIDATE,
			candidate,
			["receipt_number", "university_fee_status", "payment_mode", "fee_paid_amount"],
			as_dict=True,
		)
		parts = frappe.get_all(
			OFFLINE,
			filters={"candidate": candidate, "status": "Accepted"},
			fields=["name", "amount", "receipt_number"],
			order_by="reviewed_on asc, creation asc",
		)
		by_transfers = bool(
			c
			and c.receipt_number
			and c.university_fee_status == "Paid"
			and c.payment_mode == "Offline"
			and sum(flt(p.amount) for p in parts) >= flt(c.fee_paid_amount) - TOLERANCE
		)
		used = set()
		for i, p in enumerate(parts):
			want = p.receipt_number
			own = (
				want and want not in used and (want != (c and c.receipt_number) or (i == 0 and by_transfers))
			)
			if not own:
				want = c.receipt_number if i == 0 and by_transfers else next_receipt_number()
			used.add(want)
			if want != p.receipt_number:
				frappe.db.set_value(OFFLINE, p.name, "receipt_number", want, update_modified=False)

	from slcm.admission.clat.defaults import apply_defaults

	apply_defaults()
