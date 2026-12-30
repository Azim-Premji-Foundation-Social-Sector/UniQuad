# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Offline University Fee payment details a CLAT candidate enters on the portal (Finance: date, UTR,
amount, account holder, bank, IFSC, proof). The office checks them against the bank statement:
Accept books the fee on the candidate (receipt + fee received mail), Reject tells the candidate why."""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, now_datetime, today

IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
OPEN = "Pending Verification"
# what the candidate entered; the office can correct them (permlevel 1) until the payment is rejected:
# corrections to an accepted transfer are carried to the fee booked on the candidate
DETAILS = ("payment_date", "utr", "amount", "account_holder_name", "bank_name", "ifsc", "proof")
CANDIDATE = "CLAT Admission Candidate"
# a fee is complete when the transfers reach it; paise rounding must not leave a balance of ₹0.004
TOLERANCE = 0.5
# Fee Component (office) -> the candidate's fee field: a transfer can be for one component only if the
# candidate is charged it; "University Fee" is the fee as a whole
COMPONENT_FIELDS = {
	"Admission Fee": "admission_fee",
	"Tuition and Facilities Fee": "tuition_fee",
	"Housing Fee": "housing_fee",
	"Refundable Deposit": "refundable_deposit",
}


def offline_totals(candidate: str, exclude: str | None = None) -> dict:
	"""Accepted and awaiting-approval bank transfers of one candidate (internal: callers check access)."""
	out = {"accepted": 0.0, "pending": 0.0}
	for r in frappe.get_all(
		"CLAT Offline Payment",
		filters={"candidate": candidate, "status": ["in", ["Accepted", OPEN]], "name": ["!=", exclude or ""]},
		fields=["status", "amount"],
	):
		out["accepted" if r.status == "Accepted" else "pending"] += flt(r.amount)
	return out


def _inr(v) -> str:
	return frappe.format_value(flt(v), {"fieldtype": "Currency", "options": "INR"})


def _join(values, limit=140) -> str:
	"""Distinct values in order, comma separated, cut to a Data field's 140 characters."""
	text = ", ".join(dict.fromkeys(v for v in values if v))
	return text if len(text) <= limit else text[: limit - 1] + "…"


class CLATOfflinePayment(Document):
	def validate(self):
		self.utr = (self.utr or "").strip().upper()
		self.ifsc = (self.ifsc or "").strip().upper()
		for f in ("account_holder_name", "bank_name"):
			self.set(f, (self.get(f) or "").strip()[:140])
		if not self.university_bank_account:
			# records from before the field (or cleared) get the default account: HDFC Bank General
			self.university_bank_account = self.meta.get_field("university_bank_account").default
		if flt(self.amount) <= 0:
			frappe.throw(_("Enter the amount paid."))
		if not IFSC_RE.match(self.ifsc):
			frappe.throw(_("Enter a valid IFSC code (11 characters, e.g. HDFC0000361)."))
		if not re.match(r"^[A-Z0-9/-]{6,40}$", self.utr):
			frappe.throw(
				_("Enter the Transaction ID / UTR number as shown by your bank (6 to 40 letters or digits).")
			)
		if self.payment_date and getdate(self.payment_date) > getdate(today()):
			frappe.throw(_("The date of payment cannot be in the future."))
		dup = frappe.db.get_value(
			self.doctype,
			{"utr": self.utr, "status": ["!=", "Rejected"], "name": ["!=", self.name or ""]},
			"candidate",
		)
		if dup:
			frappe.throw(_("This Transaction ID / UTR number has already been submitted."))
		if not self.submitted_on:
			self.submitted_on = now_datetime()
		self._validate_component()
		self._guard_decided_details()
		self._guard_accepted_amount()
		if self.status == "Accepted" and not self.receipt_number:
			# every accepted transfer is a payment with its own receipt (Electronic Fee Receipt), part
			# payments included; the number is kept whatever happens to the fee later
			from slcm.admission.clat.receipt import next_receipt_number

			self.receipt_number = next_receipt_number()

	def _validate_component(self):
		self.fee_component = self.fee_component or "University Fee"
		self.receipt_remarks = (self.receipt_remarks or "").strip()
		field = COMPONENT_FIELDS.get(self.fee_component)
		if not field or not self.candidate or not (self.is_new() or self.has_value_changed("fee_component")):
			return
		if flt(frappe.db.get_value(CANDIDATE, self.candidate, field)) <= 0:
			frappe.throw(
				_("{0} is not charged to this candidate: pick another Fee Component.").format(
					_(self.fee_component)
				)
			)

	def on_update(self):
		# a new proof file is linked to this payment by Frappe (attach_files_to_document)
		changed = self._changed_details()
		if changed:
			self.add_comment(
				"Info",
				_("Payment details corrected by the office: {0}.").format(
					", ".join(_(self.meta.get_label(f)) for f in changed)
				),
			)
			before = self.get_doc_before_save()
			if before.status == "Accepted" and self.status == "Accepted":
				frappe.get_doc(CANDIDATE, self.candidate).resync_offline_transfers(self, before)

	def _changed_details(self) -> list[str]:
		if self.is_new() or self.flags.in_insert or not self.get_doc_before_save():
			return []
		return [f for f in DETAILS if self.has_value_changed(f)]

	def _guard_decided_details(self):
		"""A rejected payment was answered on these details: the candidate sends new ones instead."""
		before = None if self.is_new() else self.get_doc_before_save()
		if before and before.status == "Rejected" and self._changed_details():
			frappe.throw(
				_("The payment details can't be changed: this payment is already {0}.").format(
					_(before.status)
				)
			)

	def _guard_accepted_amount(self):
		"""Correcting an accepted transfer down below the fee un-books a paid fee (the balance is due
		again); that is only possible while the candidate is still at Fee Paid."""
		before = None if self.is_new() else self.get_doc_before_save()
		if not before or before.status != "Accepted" or not self.has_value_changed("amount"):
			return
		cand = frappe.db.get_value(
			CANDIDATE,
			self.candidate,
			["status", "net_fee_payable", "university_fee_status", "payment_mode", "fee_paid_amount"],
			as_dict=True,
		)
		if (
			cand.university_fee_status != "Paid"
			or cand.payment_mode != "Offline"
			or cand.status == "Fee Paid"
		):
			return
		others = offline_totals(self.candidate, exclude=self.name)["accepted"]
		# a balance Finance recorded directly (Record Offline Payment) is part of the booked amount
		direct = max(flt(cand.fee_paid_amount) - others - flt(before.amount), 0)
		total = others + flt(self.amount) + direct
		if total < flt(cand.net_fee_payable) - TOLERANCE:
			frappe.throw(
				_(
					"With this amount the payments received come to {0}, less than the Net Fee Payable {1}. The fee can't be set back to unpaid: the candidate is already {2}."
				).format(_inr(total), _inr(cand.net_fee_payable), _(cand.status))
			)

	@frappe.whitelist(methods=["GET"])
	def fee_position(self) -> dict:
		"""For the office's Accept dialog: the candidate's fee and what accepting this transfer does."""
		self.check_permission("read")
		cand = frappe.db.get_value(
			CANDIDATE, self.candidate, ["net_fee_payable", "university_fee_status"], as_dict=True
		)
		accepted = offline_totals(self.candidate, exclude=self.name)["accepted"]
		after = accepted + flt(self.amount)
		net = flt(cand.net_fee_payable)
		return {
			"net_fee_payable": net,
			"accepted": accepted,
			"after": after,
			"balance_after": max(net - after, 0),
			"completes": after >= net - TOLERANCE,
			"already_paid": cand.university_fee_status == "Paid",
		}

	@frappe.whitelist(methods=["POST"])
	def accept(self, send_mail: int = 1) -> dict:
		"""The money is in the University's account. Each accepted transfer counts towards the fee; when
		they reach the Net Fee Payable the University Fee is booked as paid (receipt and fee received
		mail), before that it is a part payment and the balance stays due."""
		self.check_permission("write")
		self._expect_open()
		cand = frappe.get_doc(CANDIDATE, self.candidate)
		cand.check_permission("write")
		if cand.university_fee_status == "Paid":
			frappe.throw(
				_(
					"The University Fee of this candidate is already paid. Reject these details (say the amount will be refunded) instead."
				)
			)
		self._decide("Accepted", None)
		return cand.book_offline_transfers(send_mail=cint(send_mail), accepted=self)

	@frappe.whitelist(methods=["POST"])
	def reject(self, remarks: str, send_mail: int = 1):
		"""Not found in the bank statement / wrong details: the candidate is told why and can submit again."""
		self.check_permission("write")
		self._expect_open()
		remarks = (remarks or "").strip()[:1000]
		if not remarks:
			frappe.throw(_("Say why: the candidate sees this."))
		self._decide("Rejected", remarks)
		cand = frappe.get_doc("CLAT Admission Candidate", self.candidate)
		from slcm.admission.clat import mailer

		mailer.maybe_send(cand, "offline_payment_rejected", send_mail, extra={"offline_payment": self})

	def _expect_open(self):
		if self.status != OPEN:
			frappe.throw(_("This payment is already {0}.").format(_(self.status)))

	def _decide(self, status, remarks):
		self.status = status
		if remarks is not None:
			self.office_remarks = remarks
		self.reviewed_by = frappe.session.user
		self.reviewed_on = now_datetime()
		self.save()
