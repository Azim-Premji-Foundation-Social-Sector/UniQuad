# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""One Consortium allotment list for one programme (e.g. CLAT 2027 - BA LLB - First List)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_datetime, getdate, now_datetime

CANDIDATE = "CLAT Admission Candidate"
ROUND_DOCTYPE = "CLAT Admission Round"
# more candidates than this are scheduled (and mailed) in a background job
SLOT_SYNC_LIMIT = 40


class CLATAdmissionRound(Document):
	def validate(self):
		self._apply_programme()
		self._validate_dates()
		self._validate_slots()
		if not self.certificate_reference_date and self.list_published_on:
			self.certificate_reference_date = get_datetime(self.list_published_on).date()

	def _apply_programme(self):
		"""Level and SLCM Programme come from the CLAT Programme. A round saved with only a level
		(older callers) gets that level's first programme."""
		from slcm.admission.clat import default_programme, get_programme

		if not self.clat_programme:
			self.clat_programme = default_programme(self.programme_level)
		if not self.clat_programme:
			frappe.throw(_("Add the programme as a CLAT Programme first, then pick it on the round."))
		programme = get_programme(self.clat_programme)
		if not programme:
			frappe.throw(_("CLAT Programme {0} not found.").format(self.clat_programme))
		if self.is_new() and not programme.enabled:
			frappe.throw(
				_("CLAT Programme {0} is disabled: enable it to start a new round.").format(programme.name)
			)
		self.programme_level = programme.programme_level
		if not self.programme and programme.programme:
			self.programme = programme.programme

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

	def _validate_slots(self):
		from slcm.admission.clat.interview_slots import max_per_slot

		cap = max_per_slot()
		before = {
			r.name: r for r in (self.get_doc_before_save() or frappe._dict()).get("interview_slots") or []
		}
		for row in self.interview_slots:
			if not row.capacity:
				row.capacity = cap
			old = before.get(row.name)
			# new or changed slots keep to the limit (older slots made before the limit stay as they are)
			if row.capacity > cap and (not old or old.capacity != row.capacity):
				frappe.throw(
					_(
						"Interview slot row {0}: at most {1} candidates per slot (CLAT Admission Settings)."
					).format(row.idx, cap)
				)
			# whole minutes: the time picker fills in "now" with seconds (13:02:08)
			for f in ("from_time", "to_time"):
				if row.get(f):
					hh, mm = str(row.get(f)).split(":")[:2]
					row.set(f, f"{int(hh):02d}:{int(mm):02d}:00")
			if row.from_time and row.to_time:
				start = get_datetime(f"2000-01-01 {row.from_time}")
				end = get_datetime(f"2000-01-01 {row.to_time}")
				if end <= start:
					frappe.throw(_("Interview slot row {0}: 'To' must be after 'From'.").format(row.idx))
				if (end - start).total_seconds() < 5 * 60:
					frappe.throw(
						_("Interview slot row {0}: a slot must be at least 5 minutes long.").format(row.idx)
					)
			if row.verifier:
				from slcm.admission.clat import parse_verifiers

				# the slot's verifiers must be in this round's Interview Verifiers (as being saved now)
				row.verifier = ", ".join(parse_verifiers(row.verifier)) or None
				team = {r.user for r in self.get("interview_verifier_team") or []}
				outside = [v for v in parse_verifiers(row.verifier) if team and v not in team]
				if outside:
					frappe.throw(
						_("Interview slot row {0}: {1} is not in this round's Interview Verifiers.").format(
							row.idx, ", ".join(outside)
						)
					)
			if (row.capacity or 0) < 1:
				row.capacity = 1

	def on_update(self):
		# fees come from CLAT Admission Settings (Fee Structure); its save recalculates unpaid fees
		self.grant_reviewer_role()

	def grant_reviewer_role(self):
		"""The round's Correction Reviewers need the CLAT Correction Reviewer role to open and review
		candidates: give it to those who lack it."""
		from slcm.admission.clat.permissions import CORRECTION_REVIEWER_ROLE

		given = []
		for user in sorted({r.user for r in self.get("correction_reviewer_team") or [] if r.user}):
			if user in ("Administrator", "Guest") or CORRECTION_REVIEWER_ROLE in frappe.get_roles(user):
				continue
			u = frappe.get_doc("User", user)
			# system action: the role follows the reviewer list kept on the round
			u.flags.ignore_permissions = True
			u.add_roles(CORRECTION_REVIEWER_ROLE)
			given.append(user)
		if given:
			frappe.msgprint(
				_("Gave the {0} role to: {1}").format(CORRECTION_REVIEWER_ROLE, ", ".join(given)), alert=True
			)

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
	def assign_interview_slots(
		self,
		send_mail: int = 1,
		include_not_submitted: int = 0,
		reslot_missed: int = 0,
		only: list | None = None,
	):
		"""Fill the usable slots in rank order with candidates who need an interview.

		A slot is usable when it has not started yet and has a meeting link (pasted from Zoom) (the link, meeting ID and
		passcode on the slot are what the candidate receives). Skipped slots are reported back."""
		self.check_permission("write")
		frappe.has_permission(CANDIDATE, "write", throw=True)
		if not self.interview_slots:
			frappe.throw(_("Add interview slots on the Interview Slots tab first."))
		usable, skipped = self._usable_slots()
		if not usable:
			frappe.throw(
				_(
					"No usable interview slot. Add future slots with a meeting link and the Waiting Room on (Interview Slots tab or Slot Sheet)."
				)
				+ "<br>"
				+ "<br>".join(skipped),
				title=_("No usable slots"),
			)
		pending = self._pending_for_slots(include_not_submitted, reslot_missed, only)
		if len(pending) > SLOT_SYNC_LIMIT:
			# a whole round (~450 candidates): schedule and mail in the background, notify when done
			frappe.enqueue(
				run_slot_assignment,
				queue="long",
				timeout=3600,
				job_id=f"clat_slots::{self.name}",
				deduplicate=True,
				enqueue_after_commit=True,
				round_name=self.name,
				send_mail=cint(send_mail),
				include_not_submitted=cint(include_not_submitted),
				reslot_missed=cint(reslot_missed),
				only=only,
				notify_user=frappe.session.user,
			)
			return {"queued": True, "candidates": len(pending), "skipped_slots": skipped}
		return self._fill_slots(usable, skipped, pending, cint(send_mail))

	def _usable_slots(self):
		from slcm.admission.clat.interview_slots import max_per_slot

		cap = max_per_slot()
		now = now_datetime()
		usable, skipped = [], []
		for slot in sorted(self.interview_slots, key=lambda x: (str(x.slot_date), str(x.from_time))):
			when = f"{frappe.utils.format_date(slot.slot_date)} {slot_label(slot)}"
			if get_datetime(f"{slot.slot_date} {slot.from_time}") <= now:
				skipped.append(_("{0}: already started or over").format(when))
			elif not (slot.meeting_link or "").strip():
				skipped.append(_("{0}: no meeting link").format(when))
			elif not cint(slot.waiting_room):
				skipped.append(_("{0}: Waiting Room not confirmed").format(when))
			else:
				slot.capacity = min(cint(slot.capacity) or cap, cap)
				usable.append(slot)
		return usable, skipped

	def _pending_for_slots(self, include_not_submitted=0, reslot_missed=0, only=None):
		"""Candidates waiting for a slot in rank order; with `only`, just those of them (the
		candidates ticked on the list)."""
		now = now_datetime()
		statuses = ["Form Submitted", "Returned for Correction"]
		if int(include_not_submitted):
			statuses.append("Form Sent")
		pending = frappe.get_all(
			CANDIDATE,
			filters={
				"admission_round": self.name,
				"status": ["in", statuses],
				"interview_date": ["is", "not set"],
			},
			order_by="clat_rank asc, creation asc",
			pluck="name",
		)
		if int(reslot_missed):
			# scheduled for a day that has passed and no result recorded: give them a new slot
			pending += frappe.get_all(
				CANDIDATE,
				filters={
					"admission_round": self.name,
					"status": "Interview Scheduled",
					"interview_date": ["<", getdate(now)],
				},
				order_by="clat_rank asc, creation asc",
				pluck="name",
			)
		pending = list(dict.fromkeys(pending))
		if only is not None:
			chosen = set(only)
			pending = [n for n in pending if n in chosen]
		return pending

	def _fill_slots(self, usable, skipped, pending, send_mail=1, commit_each=False):
		"""Rank order into the usable slots, each up to its capacity; one mail per candidate with
		their own slot's link, Meeting ID and Passcode (queued in Email Queue)."""
		if not pending:
			return {"assigned": 0, "unassigned": 0, "failed": [], "skipped_slots": skipped}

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
		for slot in usable:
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
						send_mail=bool(send_mail),
						interview_start_time=slot.from_time,
						interview_end_time=slot.to_time,
					)
					assigned += 1
					free -= 1
					if commit_each and not frappe.flags.in_test:
						# background run over a whole round: a timeout keeps the candidates already scheduled
						frappe.db.commit()  # nosemgrep: frappe-manual-commit
				except Exception as e:
					frappe.db.rollback(save_point="clat_slot")
					frappe.clear_last_message()
					failed.append({"name": name, "error": frappe.utils.strip_html(str(e))[:300]})
		self._refresh_slot_counts()
		return {"assigned": assigned, "unassigned": len(queue), "failed": failed, "skipped_slots": skipped}

	@frappe.whitelist()
	def get_interview_schedule(self):
		"""Who is in which slot (rank order) and who is still waiting for one (rank order)."""
		self.check_permission("read")
		fields = [
			"name",
			"candidate_name",
			"clat_rank",
			"admit_card_number",
			"status",
			"interview_date",
			"interview_time",
			"interview_status",
			"verifier",
		]
		scheduled = frappe.get_list(
			CANDIDATE,
			filters={
				"admission_round": self.name,
				"interview_date": ["is", "set"],
				"status": ["not in", ["Withdrawn", "Cancelled", "Rejected"]],
			},
			fields=fields,
			order_by="interview_date asc, interview_time asc, clat_rank asc",
			limit_page_length=0,
		)
		waiting = frappe.get_list(
			CANDIDATE,
			filters={
				"admission_round": self.name,
				"interview_date": ["is", "not set"],
				"status": ["in", ["Form Submitted", "Returned for Correction"]],
			},
			fields=fields,
			order_by="clat_rank asc, creation asc",
			limit_page_length=0,
		)
		# every interview verifier (the candidate rows were read through get_list above)
		names = [c.name for c in scheduled]
		team = {}
		for r in frappe.get_all(
			"CLAT Verifier",
			filters={
				"parenttype": CANDIDATE,
				"parentfield": "interview_verifiers",
				"parent": ["in", names or [""]],
			},
			fields=["parent", "user"],
			order_by="idx asc",
		):
			team.setdefault(r.parent, []).append(r.user)
		for c in scheduled:
			c.verifiers = team.get(c.name) or ([c.verifier] if c.verifier else [])
		return {"scheduled": scheduled, "waiting": waiting}

	@frappe.whitelist()
	def get_reporting_day(self):
		"""Reporting Day desk: everyone who paid (expected), who has reported and who is still to come."""
		self.check_permission("read")
		rows = frappe.get_list(
			CANDIDATE,
			filters={
				"admission_round": self.name,
				"status": ["in", ["Fee Paid", "Admission Confirmed", "Enrolled"]],
			},
			fields=[
				"name",
				"candidate_name",
				"admit_card_number",
				"clat_rank",
				"seat_reservation",
				"status",
				"reported_on",
				"reporting_parent_name",
				"reporting_parent_relation",
				"hostel_required",
				"accommodation_eligible",
				"class_xii_compliance",
				"student",
				"reporting_mail_sent_on",
			],
			order_by="clat_rank asc, creation asc",
			limit_page_length=0,
		)
		reported = [r for r in rows if r.status != "Fee Paid"]
		return {
			"reporting_date": self.reporting_date,
			"reporting_venue": self.reporting_venue,
			"expected": len(rows),
			"reported": len(reported),
			"pending": len(rows) - len(reported),
			"students": sum(1 for r in rows if r.student),
			"rows": rows,
		}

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

		spec = (STAGE_ACTIONS.get(action) or {}) if action in BULK_STAGE_ACTIONS else {}
		filters = spec.get("filters")
		if filters is None:
			frappe.throw(_("Unknown action {0}").format(action))
		names = frappe.get_list(
			CANDIDATE, filters={"admission_round": self.name, **filters}, pluck="name", limit_page_length=0
		)
		if not names:
			return {"done": 0, "failed": [], "message": _("No candidate is at this stage.")}
		return bulk_action(names, spec.get("action", action))

	# ------------------------------------------------------------------ master sheet
	@frappe.whitelist()
	def download_master_sheet(self):
		self.check_permission("read")
		from slcm.admission.clat.export import build_master_sheet

		build_master_sheet(self)


def run_slot_assignment(
	round_name, send_mail=1, include_not_submitted=0, reslot_missed=0, notify_user=None, only=None
):
	"""Background: assign every waiting candidate of the round a slot and mail them."""
	# frappe.enqueue runs the job as the office user who started it
	doc = frappe.get_doc(ROUND_DOCTYPE, round_name)
	usable, skipped = doc._usable_slots()
	pending = doc._pending_for_slots(include_not_submitted, reslot_missed, only)
	result = doc._fill_slots(usable, skipped, pending, send_mail, commit_each=True)
	if notify_user:
		from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

		errs = "".join(
			f"<li>{frappe.utils.escape_html(f['name'])}: {frappe.utils.escape_html(f['error'])}</li>"
			for f in result["failed"][:100]
		)
		enqueue_create_notification(
			[notify_user],
			{
				"subject": (
					_("Interview slots for {0}: {1} scheduled and mailed, {2} still waiting, {3} failed")
					if send_mail
					else _("Interview slots for {0}: {1} scheduled (no mail), {2} still waiting, {3} failed")
				).format(round_name, result["assigned"], result["unassigned"], len(result["failed"])),
				"email_content": f"<ul>{errs}</ul>" if errs else "",
				"document_type": ROUND_DOCTYPE,
				"document_name": round_name,
				"type": "Alert",
			},
		)
		frappe.publish_realtime("clat_slots_done", {"round": round_name, **result}, user=notify_user)
	return result


def refresh_candidate_fees(round_name: str):
	"""Background job: recompute unpaid candidates' fees of one round. Kept for jobs queued before
	the fee table moved to CLAT Admission Settings (see its refresh_candidate_fees)."""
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
		"button": "Send Reminders",
		# the candidate bulk action this step runs (default: the step key itself)
		"action": "send_form_reminder",
	},
	"assign_slots": {
		"title": "Assign interview slots",
		"hint": "Submitted, no interview yet",
		"filters": {
			"status": ["in", ["Form Submitted", "Returned for Correction"]],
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
		"hint": "Correction mail sent",
		"filters": {"status": "Returned for Correction"},
	},
	"check_consortium": {
		"title": "Check the Consortium fee",
		"hint": "Provisionally verified: mark Provisionally Accepted once the Consortium confirmation fee is paid",
		"filters": {"status": "Provisionally Verified"},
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
BULK_STAGE_ACTIONS = ("send_form", "await_form", "send_fee_link", "send_reporting_mail", "create_student")


@frappe.whitelist(methods=["POST"])
def import_allotment_list(admission_round: str, file_url: str, update_existing: int = 1):
	"""Import an allotment list from the candidate list; same checks as the round's own button."""
	if not admission_round or not isinstance(admission_round, str):
		frappe.throw(_("Choose the round to import into."))
	if not frappe.db.exists(ROUND_DOCTYPE, admission_round):
		frappe.throw(_("CLAT Admission Round {0} not found.").format(admission_round))
	return frappe.get_doc(ROUND_DOCTYPE, admission_round).import_allotment(file_url, update_existing)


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
	from slcm.admission.clat import fee_structure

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
		"fee_rows": len(fee_structure(round_doc.clat_programme)),
	}
