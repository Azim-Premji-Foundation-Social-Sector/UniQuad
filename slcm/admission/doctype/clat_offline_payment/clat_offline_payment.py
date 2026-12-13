# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Offline University Fee payment details a CLAT candidate enters on the portal (Finance: date, UTR,
amount, account holder, bank, IFSC, proof). The office checks them against the bank statement:
Accept books the fee on the candidate (receipt + fee received mail), Reject tells the candidate why."""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, now_datetime, today

IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
OPEN = "Pending Verification"


class CLATOfflinePayment(Document):
	def validate(self):
		self.utr = (self.utr or "").strip().upper()
		self.ifsc = (self.ifsc or "").strip().upper()
		for f in ("account_holder_name", "bank_name"):
			self.set(f, (self.get(f) or "").strip()[:140])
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

	@frappe.whitelist(methods=["POST"])
	def accept(self, send_mail: int = 1):
		"""The money is in the University's account: book the University Fee on the candidate."""
		self.check_permission("write")
		self._expect_open()
		cand = frappe.get_doc("CLAT Admission Candidate", self.candidate)
		cand.action_record_offline_payment(
			self.amount, self.utr, paid_on=str(self.payment_date), send_mail=send_mail, bank=self.bank_name
		)
		self._decide("Accepted", None)
		cand.add_comment("Info", _("Offline payment {0} accepted (UTR {1}).").format(self.name, self.utr))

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
