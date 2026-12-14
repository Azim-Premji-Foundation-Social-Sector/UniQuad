# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from slcm.admission.clat import FEE_TABLES

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"


class CLATAdmissionSettings(Document):
	def validate(self):
		for field in FEE_TABLES.values():
			self._validate_fees(field)
		self._validate_gateway()

	def _validate_gateway(self):
		from slcm.slcm.fee.payment_gateway import EASEBUZZ, RAZORPAY, is_ready

		self.payment_gateway = self.payment_gateway or RAZORPAY
		# candidates get a Pay button for this gateway: refuse one that cannot take a payment yet
		if self.has_value_changed("payment_gateway") and not is_ready(self.payment_gateway):
			frappe.throw(
				_(
					"{0} is not set up for online payment yet: enable it and add its keys in {1} first."
				).format(
					self.payment_gateway,
					_("Easebuzz Settings") if self.payment_gateway == EASEBUZZ else _("Razorpay Settings"),
				)
			)

	def _validate_fees(self, field: str):
		seen = set()
		for row in self.get(field):
			if row.fee_category in seen:
				frappe.throw(
					_("{0} row {1}: {2} appears twice.").format(
						_(self.meta.get_label(field)), row.idx, row.fee_category
					)
				)
			seen.add(row.fee_category)
			row.total_fee = (
				flt(row.admission_fee)
				+ flt(row.tuition_fee)
				+ flt(row.housing_fee)
				+ flt(row.refundable_deposit)
			)
			row.net_payable = max(
				row.total_fee - flt(row.counselling_registration_fee) - flt(row.confirmation_fee), 0
			)

	def on_update(self):
		# candidate fees follow the programme's fee structure until they are paid
		before = self.get_doc_before_save()
		if not before:
			return
		for level, field in FEE_TABLES.items():
			if _fee_fingerprint(before, field) != _fee_fingerprint(self, field):
				frappe.enqueue(refresh_candidate_fees, programme_level=level, enqueue_after_commit=True)


def _fee_fingerprint(doc, field: str) -> list:
	return sorted(
		(
			r.fee_category,
			flt(r.admission_fee),
			flt(r.tuition_fee),
			flt(r.housing_fee),
			flt(r.refundable_deposit),
			flt(r.counselling_registration_fee),
			flt(r.confirmation_fee),
		)
		for r in doc.get(field) or []
	)


def refresh_candidate_fees(programme_level: str):
	"""Background job: recompute the fee of unpaid candidates in the programme's open rounds after
	its fee structure changed. Closed rounds keep the fees they had."""
	rounds = frappe.get_all(
		ROUND, {"programme_level": programme_level, "status": ["!=", "Closed"]}, pluck="name"
	)
	if not rounds:
		return
	for name in frappe.get_all(
		CANDIDATE,
		{"admission_round": ["in", rounds], "university_fee_status": ["!=", "Paid"]},
		pluck="name",
	):
		# one candidate that fails to save (bad data) must not stop the others
		frappe.db.savepoint("clat_fee_refresh")
		try:
			cand = frappe.get_doc(CANDIDATE, name)
			cand.flags.ignore_permissions = True  # system recalculation triggered by a settings edit
			cand.save()
		except Exception:
			frappe.db.rollback(save_point="clat_fee_refresh")
			frappe.log_error(title=f"CLAT fee refresh failed: {name}")
