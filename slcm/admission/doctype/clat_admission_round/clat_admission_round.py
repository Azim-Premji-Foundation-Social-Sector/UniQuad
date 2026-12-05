# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""One Consortium allotment list for one programme (e.g. CLAT 2027 - BA LLB - First List)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime

CANDIDATE = "CLAT Admission Candidate"
ROUND_DOCTYPE = "CLAT Admission Round"


class CLATAdmissionRound(Document):
	def validate(self):
		self._validate_dates()
		self._validate_fees()
		self._validate_slots()
		if not self.certificate_reference_date and self.list_published_on:
			self.certificate_reference_date = get_datetime(self.list_published_on).date()

	def _validate_dates(self):
		pairs = [
			("list_published_on", "form_deadline"),
			("verification_from", "verification_to"),
			("fee_opens_on", "fee_deadline"),
		]
		for start, end in pairs:
			if (
				self.get(start)
				and self.get(end)
				and get_datetime(self.get(end)) < get_datetime(self.get(start))
			):
				frappe.throw(
					_("{0} cannot be before {1}.").format(
						_(self.meta.get_label(end)), _(self.meta.get_label(start))
					)
				)

	def _validate_fees(self):
		seen = set()
		for row in self.fees:
			if row.fee_category in seen:
				frappe.throw(_("Fee Table row {0}: {1} appears twice.").format(row.idx, row.fee_category))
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

	def _validate_slots(self):
		for row in self.interview_slots:
			if row.from_time and row.to_time and str(row.to_time) <= str(row.from_time):
				frappe.throw(_("Interview slot row {0}: 'To' must be after 'From'.").format(row.idx))
			if (row.capacity or 0) < 1:
				row.capacity = 1

	def on_update(self):
		# candidate fees follow the round's fee table until they are paid
		before = self.get_doc_before_save()
		if before and _fee_fingerprint(before) != _fee_fingerprint(self):
			frappe.enqueue(refresh_candidate_fees, round_name=self.name, enqueue_after_commit=True)

	# ------------------------------------------------------------------ summary
	@frappe.whitelist()
	def get_summary(self):
		self.check_permission("read")
		return get_round_summary(self.name)

	# ------------------------------------------------------------------ import
	@frappe.whitelist(methods=["POST"])
	def import_allotment(self, file_url: str, update_existing: int = 1):
		self.check_permission("write")
		frappe.has_permission(CANDIDATE, "create", throw=True)
		from slcm.admission.clat.importer import import_allotment_file

		return import_allotment_file(self, file_url, update_existing=bool(int(update_existing)))

	# ------------------------------------------------------------------ interview slots
	@frappe.whitelist(methods=["POST"])
	def assign_interview_slots(self, send_mail: int = 1, include_not_submitted: int = 0):
		"""Fill the slots in rank order with candidates who have no interview yet."""
		self.check_permission("write")
		frappe.has_permission(CANDIDATE, "write", throw=True)
		if not self.interview_slots:
			frappe.throw(_("Add interview slots on the Interview Slots tab first."))

		statuses = ["Form Submitted", "Documents Deficient"]
		if int(include_not_submitted):
			statuses.append("Form Sent")
		pending = frappe.get_all(
			CANDIDATE,
			filters={
				"admission_round": self.name,
				"status": ["in", statuses],
				"interview_date": ["is", "not set"],
			},
			fields=["name"],
			order_by="clat_rank asc, creation asc",
			pluck="name",
		)
		if not pending:
			return {"assigned": 0, "unassigned": 0, "failed": []}

		used = dict(
			frappe.db.sql(
				"""select concat(interview_date, ' ', interview_time), count(*) from `tabCLAT Admission Candidate`
			where admission_round=%s and interview_date is not null and status not in ('Withdrawn','Cancelled','Rejected')
			group by interview_date, interview_time""",
				self.name,
			)
		)
		queue = list(pending)
		assigned, failed = 0, []
		for slot in sorted(self.interview_slots, key=lambda s: (str(s.slot_date), str(s.from_time))):
			label = slot_label(slot)
			free = (slot.capacity or 0) - (used.get(f"{slot.slot_date} {label}") or 0)
			while free > 0 and queue:
				name = queue.pop(0)
				frappe.db.savepoint("clat_slot")
				try:
					cand = frappe.get_doc(CANDIDATE, name)
					cand.schedule_interview(
						slot.slot_date,
						label,
						slot.meeting_link,
						slot.meeting_id,
						slot.passcode,
						slot.verifier,
						send_mail=bool(int(send_mail)),
					)
					assigned += 1
					free -= 1
				except Exception as e:
					frappe.db.rollback(save_point="clat_slot")
					frappe.clear_last_message()
					failed.append({"name": name, "error": frappe.utils.strip_html(str(e))[:300]})
		self._refresh_slot_counts()
		return {"assigned": assigned, "unassigned": len(queue), "failed": failed}

	def _refresh_slot_counts(self):
		rows = frappe.db.sql(
			"""select interview_date, interview_time, count(*) from `tabCLAT Admission Candidate`
			where admission_round=%s and interview_date is not null and status not in ('Withdrawn','Cancelled','Rejected')
			group by interview_date, interview_time""",
			self.name,
		)
		counts = {(str(d), t): c for d, t, c in rows}
		for slot in self.interview_slots:
			slot.db_set(
				"assigned", counts.get((str(slot.slot_date), slot_label(slot)), 0), update_modified=False
			)

	# ------------------------------------------------------------------ round-wide stage actions
	@frappe.whitelist(methods=["POST"])
	def run_stage_action(self, action: str):
		"""Apply a bulk action to every candidate of this round who is at the right stage."""
		self.check_permission("write")
		from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import bulk_action

		filters = (STAGE_ACTIONS.get(action) or {}).get("filters") if action in BULK_STAGE_ACTIONS else None
		if filters is None:
			frappe.throw(_("Unknown action {0}").format(action))
		names = frappe.get_list(
			CANDIDATE, filters={"admission_round": self.name, **filters}, pluck="name", limit_page_length=0
		)
		if not names:
			return {"done": 0, "failed": [], "message": _("No candidate is at this stage.")}
		return bulk_action(names, action)

	# ------------------------------------------------------------------ master sheet
	@frappe.whitelist()
	def download_master_sheet(self):
		self.check_permission("read")
		from slcm.admission.clat.export import build_master_sheet

		build_master_sheet(self)


def _fee_fingerprint(doc) -> list:
	return sorted(
		(r.fee_category, flt(r.total_fee), flt(r.counselling_registration_fee), flt(r.confirmation_fee))
		for r in doc.fees
	)


def refresh_candidate_fees(round_name: str):
	"""Background job: recompute unpaid candidates' fees after the round's fee table changed."""
	for name in frappe.get_all(
		CANDIDATE, {"admission_round": round_name, "university_fee_status": ["!=", "Paid"]}, pluck="name"
	):
		cand = frappe.get_doc(CANDIDATE, name)
		cand.flags.ignore_permissions = True  # system recalculation triggered by a round edit
		cand.save()


def slot_label(slot) -> str:
	return f"{str(slot.from_time)[:5]} - {str(slot.to_time)[:5]}"


# One row per stage of the process flow: who is waiting there, and the action that moves them on.
# The round's "Next steps" cards and run_stage_action both read this, so counts and actions agree.
STAGE_ACTIONS = {
	"send_form": {
		"title": "Send admission forms",
		"hint": "Imported candidates who have not had the form mail",
		"filters": {"status": "Allotted"},
		"button": "Send Admission Forms",
	},
	"await_form": {
		"title": "Waiting for the form",
		"hint": "Form mail sent; the candidate has not submitted",
		"filters": {"status": "Form Sent"},
	},
	"assign_slots": {
		"title": "Assign interview slots",
		"hint": "Submitted, no interview yet",
		"filters": {
			"status": ["in", ["Form Submitted", "Documents Deficient"]],
			"interview_date": ["is", "not set"],
		},
		"button": "Assign Interview Slots",
	},
	"verify": {
		"title": "Record verification",
		"hint": "Interview scheduled: open each and record the result",
		"filters": {"status": "Interview Scheduled"},
	},
	"deficient": {
		"title": "Waiting for corrections",
		"hint": "Deficiency mail sent",
		"filters": {"status": "Documents Deficient"},
	},
	"send_fee_link": {
		"title": "Send fee payment links",
		"hint": "Provisionally accepted",
		"filters": {"status": "Provisionally Accepted"},
		"button": "Send Fee Payment Links",
	},
	"await_fee": {
		"title": "Waiting for the University Fee",
		"hint": "Fee link sent; not paid",
		"filters": {"status": "Fee Pending"},
	},
	"send_reporting_mail": {
		"title": "Send reporting day mail",
		"hint": "Fee paid, reporting mail not sent",
		"filters": {
			"status": ["in", ["Fee Paid", "Admission Confirmed"]],
			"reporting_mail_sent_on": ["is", "not set"],
		},
		"button": "Send Reporting Day Mails",
	},
	"report": {
		"title": "Mark reported on campus",
		"hint": "Fee paid: verify originals on the Reporting Day",
		"filters": {"status": "Fee Paid"},
	},
	"create_student": {
		"title": "Create students",
		"hint": "Admission confirmed, no Student Master yet",
		"filters": {"status": "Admission Confirmed", "student": ["is", "not set"]},
		"button": "Create Students",
	},
}
BULK_STAGE_ACTIONS = ("send_form", "send_fee_link", "send_reporting_mail", "create_student")

ROUND_DATES = [
	("list_published_on", "Form released (D)"),
	("form_deadline", "Form and upload deadline"),
	("verification_from", "Verification from"),
	("verification_to", "Verification to"),
	("confirmation_fee_deadline", "Consortium Confirmation Fee"),
	("fee_opens_on", "University Fee opens"),
	("fee_deadline", "University Fee deadline"),
	("fa_deadline", "Financial aid deadline"),
	("reporting_date", "Reporting Day"),
	("orientation_date", "Orientation"),
	("class_xii_deadline", "Class XII marksheet deadline"),
]


def _count(filters) -> int:
	rows = frappe.get_list(CANDIDATE, filters=filters, fields=[{"COUNT": "name", "as": "n"}])
	return int(rows[0].n or 0) if rows else 0


def get_round_summary(round_name: str) -> dict:
	"""Counts for the round's control panel and the dashboard (permission-aware)."""
	base = {"admission_round": round_name}
	by_status = frappe.get_list(
		CANDIDATE,
		filters=base,
		fields=["status", {"COUNT": "name", "as": "count"}],
		group_by="status",
		order_by="status asc",
	)
	fee = frappe.get_list(
		CANDIDATE,
		filters={**base, "university_fee_status": "Paid"},
		fields=[{"COUNT": "name", "as": "count"}, {"SUM": "fee_paid_amount", "as": "amount"}],
	)
	due = frappe.get_list(
		CANDIDATE,
		filters={**base, "status": "Fee Pending"},
		fields=[{"COUNT": "name", "as": "count"}, {"SUM": "net_fee_payable", "as": "amount"}],
	)
	steps = []
	for key, spec in STAGE_ACTIONS.items():
		steps.append(
			{
				"key": key,
				"title": _(spec["title"]),
				"hint": _(spec["hint"]),
				"count": _count({**base, **spec["filters"]}),
				"filters": {**base, **spec["filters"]},
				"button": _(spec["button"]) if spec.get("button") else None,
			}
		)
	round_doc = frappe.get_cached_doc(ROUND_DOCTYPE, round_name)
	return {
		"by_status": {r.status: r.count for r in by_status},
		"total": sum(r.count for r in by_status),
		"fee_paid_count": (fee[0].count if fee else 0) or 0,
		"fee_paid_amount": flt(fee[0].amount if fee else 0),
		"fee_due_count": (due[0].count if due else 0) or 0,
		"fee_due_amount": flt(due[0].amount if due else 0),
		"fee_overdue_count": _count({**base, "status": "Fee Pending", "university_fee_status": "Overdue"}),
		"steps": steps,
		"dates": [
			{
				"label": _(label),
				"value": round_doc.get(field),
				"is_datetime": round_doc.meta.get_field(field).fieldtype == "Datetime",
			}
			for field, label in ROUND_DATES
			if round_doc.get(field)
		],
		"slots": {
			"count": len(round_doc.interview_slots),
			"capacity": sum(r.capacity or 0 for r in round_doc.interview_slots),
		},
		"fee_rows": len(round_doc.fees),
	}
