# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""One programme offered through CLAT counselling (BA LLB, LLM, ...): its level, fee structure, its
verifier teams (used by every round of the programme unless a round lists its own), the mails that
differ per programme and their links. Every round belongs to one programme; a new
programme is a new record here, with no code change."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"


class CLATProgramme(Document):
	def validate(self):
		self.short_name = (self.short_name or "").strip()
		self.programme_name = (self.programme_name or "").strip()
		self._validate_fees()

	def _validate_fees(self):
		seen = set()
		for row in self.fee_structure:
			# one row per own category on each allotted seat (an empty seat: an older row, any seat)
			key = (row.fee_category, row.allotted_category or "")
			if key in seen:
				label = (
					_("{0} on a {1} seat").format(row.fee_category, row.allotted_category)
					if row.allotted_category
					else row.fee_category
				)
				frappe.throw(
					_("{0} row {1}: {2} appears twice.").format(
						_(self.meta.get_label("fee_structure")), row.idx, label
					)
				)
			seen.add(key)
			paid_to_clat = flt(row.counselling_registration_fee) + flt(row.confirmation_fee)
			row.net_tuition_fee = max(flt(row.tuition_fee) - paid_to_clat, 0)
			row.total_fee = (
				flt(row.admission_fee)
				+ flt(row.tuition_fee)
				+ flt(row.housing_fee)
				+ flt(row.refundable_deposit)
			)
			row.net_payable = max(row.total_fee - paid_to_clat, 0)

	def after_insert(self):
		# a new programme gets its own Helpdesk team ("CLAT <short name> Team"), as BA LLB and LLM have
		from slcm.admission.clat.helpdesk import ensure_programme_team

		ensure_programme_team(self.name)

	def on_update(self):
		from slcm.admission.clat.permissions import grant_reviewer_role

		grant_reviewer_role([r.user for r in self.get("correction_reviewer_team") or []])
		before = self.get_doc_before_save()
		if before and before.programme_level != self.programme_level:
			# rounds and candidates store the level (filters, document rules): keep them in step
			frappe.enqueue(sync_programme_level, programme=self.name, enqueue_after_commit=True)
		# candidate fees follow the programme's fee structure until they are paid
		if before and fee_fingerprint(before) != fee_fingerprint(self):
			frappe.enqueue(refresh_candidate_fees, programme=self.name, enqueue_after_commit=True)


def fee_fingerprint(doc) -> list:
	return sorted(
		(
			r.fee_category,
			r.allotted_category or "",
			flt(r.admission_fee),
			flt(r.tuition_fee),
			flt(r.housing_fee),
			flt(r.refundable_deposit),
			flt(r.counselling_registration_fee),
			flt(r.confirmation_fee),
		)
		for r in doc.get("fee_structure") or []
	)


def _resave_candidates(filters: dict, savepoint: str, title: str):
	for name in frappe.get_all(CANDIDATE, filters, pluck="name"):
		# one candidate that fails to save (bad data) must not stop the others
		frappe.db.savepoint(savepoint)
		try:
			cand = frappe.get_doc(CANDIDATE, name)
			cand.flags.ignore_permissions = True  # system recalculation triggered by a programme edit
			cand.save()
		except Exception:
			frappe.db.rollback(save_point=savepoint)
			frappe.log_error(title=f"{title}: {name}")


def refresh_candidate_fees(programme: str):
	"""Background job: recompute the fee of unpaid candidates in the programme's open rounds after
	its fee structure changed. Closed rounds keep the fees they had."""
	rounds = frappe.get_all(ROUND, {"clat_programme": programme, "status": ["!=", "Closed"]}, pluck="name")
	if rounds:
		_resave_candidates(
			{"admission_round": ["in", rounds], "university_fee_status": ["!=", "Paid"]},
			"clat_fee_refresh",
			"CLAT fee refresh failed",
		)


def sync_programme_level(programme: str):
	"""Background job: the programme's level changed; its rounds and their open candidates follow."""
	level = frappe.db.get_value("CLAT Programme", programme, "programme_level")
	rounds = frappe.get_all(ROUND, {"clat_programme": programme}, pluck="name")
	if not level or not rounds:
		return
	frappe.db.set_value(ROUND, {"name": ["in", rounds]}, "programme_level", level, update_modified=False)
	# a resave re-fetches the level from the round and re-applies the level's document rules
	_resave_candidates(
		{
			"admission_round": ["in", rounds],
			"status": ["not in", ["Withdrawn", "Cancelled", "Rejected", "Enrolled"]],
		},
		"clat_level_sync",
		"CLAT programme level sync failed",
	)
