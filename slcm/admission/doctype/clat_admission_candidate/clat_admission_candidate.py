# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""One candidate allotted to the University in a CLAT Consortium list (a row of the office master sheet).

Plain methods (send_form, record_verification, ...) hold the stage logic and are used by bulk actions and
the scheduler. The `action_*` methods are what the form calls: each checks write permission first.
"""

import re
import secrets

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_datetime, get_time, getdate, now_datetime, today

from slcm.admission.clat import (
	CLOSED_STATUSES,
	CONSORTIUM_FORM_FIELDS,
	FINAL_STATUSES,
	MAIL_TYPES,
	ROUND,
	XII_FINAL_LABEL,
	check_verifier,
	fee_category_group,
	get_settings,
	mailer,
	mark_consortium_fields,
	parse_verifiers,
	portal_url,
	seat_reservation,
	verifier_options,
)

XII_APPEARING = "Appearing (Declaration)"
LLB_AWAITING = "Awaiting Result (Undertaking)"

# Where each stage action may start from.
ALLOWED_FROM = {
	"send_form": ("Allotted", "Form Sent"),
	# a reminder only makes sense while the form is still unsubmitted
	"send_form_reminder": ("Form Sent",),
	"schedule_interview": ("Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction"),
	"record_verification": ("Form Submitted", "Interview Scheduled", "Returned for Correction"),
	# asking for missing / wrong documents is possible before submission too (the office checks uploads early)
	"request_documents": ("Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction"),
	# the admission team checks the Consortium confirmation fee by hand, then accepts
	"mark_provisionally_accepted": ("Provisionally Verified",),
	"send_fee_link": ("Provisionally Accepted", "Fee Pending"),
	"record_fee_payment": ("Provisionally Accepted", "Fee Pending"),
	"mark_reported": ("Fee Paid",),
	"create_student": ("Admission Confirmed",),
	"send_reporting_mail": ("Fee Paid", "Admission Confirmed", "Enrolled"),
}


def interview_times(start=None, end=None, legacy=None):
	"""Start and end time of an interview; the older "HH:MM - HH:MM" text is still accepted."""
	if (not start or not end) and legacy:
		m = re.match(r"^\s*(\d{1,2}[:.]\d{2})\s*(?:-|\u2013|to)\s*(\d{1,2}[:.]\d{2})\s*$", str(legacy))
		if m:
			start, end = m.group(1).replace(".", ":"), m.group(2).replace(".", ":")
	if not start or not end:
		frappe.throw(_("Interview start and end time are required."))
	try:
		start, end = get_time(start), get_time(end)
	except Exception:
		frappe.throw(_("Invalid interview time."))
	if end <= start:
		frappe.throw(_("The interview end time must be after the start time."))
	return start, end


def time_slot_label(start, end) -> str:
	return f"{str(get_time(start))[:5]} - {str(get_time(end))[:5]}"


def clean_meeting_link(link):
	"""The meeting is created in Zoom by the office; only its link is pasted here."""
	link = (link or "").strip()
	if not link:
		return None
	if len(link) > 500 or not re.match(r"^https://[^\s<>\"']+$", link):
		frappe.throw(_("Paste the full meeting link from Zoom, starting with https://"))
	return link


# condition names used before 2026-12-07 (renamed by patch clat_seat_based_documents)
LEGACY_CONDITIONS = {
	"Category SC/ST/OBC": "Allotted SC/ST/OBC",
	"EWS": "Allotted EWS",
	"PwD": "Horizontal: PwD",
	"Karnataka Student": "Horizontal: Karnataka Student",
}


class CLATAdmissionCandidate(Document):
	# ------------------------------------------------------------------ lifecycle
	def before_insert(self):
		if not self.portal_token:
			self.portal_token = secrets.token_urlsafe(32)
		# candidates are created only from the Consortium list (import or office): what it gives is locked on the portal
		mark_consortium_fields(self, CONSORTIUM_FORM_FIELDS)

	def validate(self):
		if not self.is_new():
			# set only by the portal (frappe.db.set_value): a form opened earlier must not wipe them
			self.portal_password_set_on, self.portal_last_login = frappe.db.get_value(
				self.doctype, self.name, ["portal_password_set_on", "portal_last_login"]
			)
		self._keep_replaced_files()
		if self.is_new() or self.has_value_changed("status"):
			self.stage_since = now_datetime()  # stage reminders count "days after reaching the stage" from here
		self.email = (self.email or "").strip().lower()
		self.admit_card_number = str(self.admit_card_number or "").strip()
		self._validate_unique_in_round()
		self._derive_flags()
		self.seat_reservation = seat_reservation(self)["label"]
		self.karnataka_years_total = sum(
			max(cint(r.year_of_leaving) - cint(r.year_of_joining), 0) for r in self.schooling
		)
		if self.programme_level == "PG":
			# LLM admission needs a completed law undergraduate degree
			self.llb_status = "Completed"
		if self.get("interview_verifiers"):
			self.verifier = self.interview_verifiers[0].user
		if self.interview_start_time and self.interview_end_time:
			self.interview_time = time_slot_label(self.interview_start_time, self.interview_end_time)
		if not self.class_xii_status:
			self.class_xii_status = "Passed"  # default; Appearing is the exception (Annexure-I)
		if self.class_xii_status == XII_APPEARING:
			if self.class_xii_compliance in (None, "", "Not Required"):
				self.class_xii_compliance = "Pending"
		elif self.class_xii_status == "Passed" and not self.class_xii_compliance:
			self.class_xii_compliance = "Not Required"
		self.accommodation_eligible = 0 if self.is_bengaluru_resident == "Yes" else 1
		if not self.accommodation_eligible and self.hostel_required == "Yes":
			self.hostel_required = "No"  # Bengaluru residents are not given University accommodation
		# interview cleared by hand: back to the "waiting for a slot" queue
		if self.status == "Interview Scheduled" and not self.interview_date:
			self.status = "Form Submitted" if self.form_submitted_on else "Form Sent"
			self.interview_status = ""
		self.sync_required_documents()
		if self.university_fee_status != "Paid":
			self.compute_fee(silent=True)
		self.portal_link = portal_url()

	def onload(self):
		self.set_onload("checklist", get_settings().verifier_checklist)
		self.set_onload("mail_types", {k: v["label"] for k, v in MAIL_TYPES.items()})
		self.set_onload("meeting_platform", get_settings().meeting_platform or "Zoom")
		self.set_onload("verifier_team", verifier_options(self.programme_level))
		from slcm.admission.clat.permissions import is_verifier_scoped

		self.set_onload("can_assign_verifiers", not is_verifier_scoped() and self.has_permission("write"))

	def _validate_unique_in_round(self):
		dup = frappe.db.get_value(
			self.doctype,
			{
				"admission_round": self.admission_round,
				"admit_card_number": self.admit_card_number,
				"name": ["!=", self.name],
			},
			"name",
		)
		if dup:
			frappe.throw(
				_("Admit Card {0} is already in this round as {1}.").format(self.admit_card_number, dup)
			)

	def _derive_flags(self):
		"""Fill PwD / Karnataka from the Consortium's horizontal category (never clears what staff set)."""
		hc = (self.horizontal_category or "").upper()
		if "PWD" in hc:
			self.is_pwd = 1
		if "-KA" in hc or hc.startswith("KA") or self.allotted_category == "KA-Students":
			self.is_karnataka_student = 1

	# ------------------------------------------------------------------ documents
	def _condition_met(self, when: str) -> bool:
		"""Document conditions follow the allotted seat (vertical + horizontal reservation)."""
		seat = seat_reservation(self)
		vertical, horizontal = seat["vertical"], set(seat["horizontal"])
		when = LEGACY_CONDITIONS.get(when, when)
		return {
			"Always": True,
			"Class XII Passed": self.class_xii_status != XII_APPEARING,
			"Class XII Appearing": self.class_xii_status == XII_APPEARING,
			"LLB Completed": self.llb_status != LLB_AWAITING,
			"LLB Awaiting Result": self.llb_status == LLB_AWAITING,
			"LLB Degree Certificate": self.llb_certificate_type == "Degree Certificate",
			"LLB Provisional Degree Certificate": self.llb_certificate_type
			== "Provisional Degree Certificate",
			"Allotted SC/ST/OBC": vertical in ("SC", "ST", "OBC"),
			"Allotted SC/ST": vertical in ("SC", "ST"),
			"Allotted OBC": vertical == "OBC",
			"Allotted EWS": vertical == "EWS",
			"Horizontal: Karnataka Student": "Karnataka Student" in horizontal,
			"Horizontal: PwD": "PwD" in horizontal,
			"Horizontal: Women": "Women" in horizontal,
		}.get(when, False)

	def applicable_requirements(self):
		level = self.programme_level or "UG"
		return [
			req
			for req in get_settings().document_requirements
			if req.enabled and req.applies_to in ("Both", level) and self._condition_met(req.applies_when)
		]

	def _keep_replaced_files(self):
		"""Audit trail: a document's file is never overwritten. When a new file replaces one (a
		re-upload after Returned for Correction, or a change on the desk), the earlier file goes to
		Earlier Uploads with its date, status and remarks; the File itself is kept (see
		slcm.admission.clat.documents.protect_candidate_files)."""
		before = self.get_doc_before_save()
		if not before:
			return
		old_rows = {d.name: d for d in before.get("documents") or []}
		changed = [
			(old_rows[d.name], d)
			for d in self.documents
			if d.name in old_rows and old_rows[d.name].file and old_rows[d.name].file != d.file
		]
		if (
			before.class_xii_final_marksheet
			and before.class_xii_final_marksheet != self.class_xii_final_marksheet
		):
			changed.append(
				(
					frappe._dict(
						document_type=XII_FINAL_LABEL,
						file=before.class_xii_final_marksheet,
						uploaded_on=None,
						verification_status=before.class_xii_compliance,
						remarks=None,
					),
					None,
				)
			)
		now = now_datetime()
		for old, _new in changed:
			version = 1 + sum(1 for h in self.document_history if h.document_type == old.document_type)
			self.append(
				"document_history",
				{
					"document_type": old.document_type,
					"version": version,
					"file": old.file,
					"uploaded_on": old.uploaded_on,
					"replaced_on": now,
					"verification_status": old.verification_status,
					"remarks": old.remarks,
				},
			)
		# rows are only ever added: an earlier upload cannot be edited or removed
		kept = {h.name: h for h in before.get("document_history") or []}
		current = {h.name for h in self.document_history}
		lost = [h for name, h in kept.items() if name not in current]
		for h in self.document_history:
			if h.name in kept and h.file != kept[h.name].file:
				h.file = kept[h.name].file
		for h in lost:
			self.append("document_history", h.as_dict(no_default_fields=True))

	def sync_required_documents(self):
		"""Keep the Documents table in line with the settings and the candidate's category/answers."""
		reqs = {r.document_type: r for r in self.applicable_requirements()}
		keep = []
		for row in self.documents:
			req = reqs.pop(row.document_type, None)
			if req:
				row.is_mandatory = req.is_mandatory
				row.guidance = req.guidance
				keep.append(row)
			elif row.file:
				# no longer required, but keep what the candidate uploaded
				row.is_mandatory = 0
				keep.append(row)
		self.documents = keep
		for req in reqs.values():
			self.append(
				"documents",
				{
					"document_type": req.document_type,
					"is_mandatory": req.is_mandatory,
					"guidance": req.guidance,
					"verification_status": "Pending",
				},
			)
		# settings order (an answer switched later must not push its document to the end);
		# uploads that are no longer required go last
		order = {d.document_type: i for i, d in enumerate(get_settings().document_requirements)}
		self.documents = sorted(self.documents, key=lambda r: order.get(r.document_type, len(order)))
		for idx, row in enumerate(self.documents, start=1):
			row.idx = idx

	def missing_mandatory_documents(self) -> list[str]:
		return [d.document_type for d in self.documents if d.is_mandatory and not d.file]

	# ------------------------------------------------------------------ fee
	def compute_fee(self, silent: bool = False):
		group = fee_category_group(self)
		self.fee_category_group = group
		row = None
		if self.admission_round:
			round_doc = frappe.get_cached_doc(ROUND, self.admission_round)
			row = next((r for r in round_doc.fees if r.fee_category == group), None)
		if not row:
			if not silent:
				frappe.throw(
					_("Round {0} has no fee row for {1}. Add it on the round's Fee Table.").format(
						self.admission_round, group
					)
				)
			self.total_fee = self.housing_fee = 0
			self.admission_fee = self.tuition_fee = self.refundable_deposit = 0
			self.less_counselling_fee = self.less_confirmation_fee = self.net_fee_payable = 0
			return
		# the round's Total includes the Housing Fee; it is charged only to candidates who opt for
		# University accommodation and are eligible for it
		opted = self.hostel_required == "Yes" and self.accommodation_eligible
		self.housing_fee = flt(row.housing_fee) if opted else 0
		# components for the receipts and the fee certificate (Finance: one Zoho ledger each)
		self.admission_fee = flt(row.admission_fee)
		self.tuition_fee = flt(row.tuition_fee)
		self.refundable_deposit = flt(row.refundable_deposit)
		self.total_fee = flt(row.total_fee) - (0 if opted else flt(row.housing_fee))
		self.less_counselling_fee = flt(self.counselling_fee_paid) or flt(row.counselling_registration_fee)
		self.less_confirmation_fee = flt(row.confirmation_fee)
		self.net_fee_payable = max(self.total_fee - self.less_counselling_fee - self.less_confirmation_fee, 0)

	# ------------------------------------------------------------------ helpers
	def _expect(self, action: str):
		allowed = ALLOWED_FROM[action]
		if self.status not in allowed:
			frappe.throw(
				_("This step is not possible while the candidate is {0}. It needs: {1}.").format(
					frappe.bold(_(self.status)), ", ".join(_(s) for s in allowed)
				),
				title=_("Not allowed"),
			)

	def _round(self):
		return frappe.get_cached_doc(ROUND, self.admission_round)

	def save_as_system(self):
		# Stage methods also run from the scheduler, bulk jobs and the candidate portal (Guest);
		# the action_* wrappers have already checked the user's permission.
		self.flags.ignore_permissions = True
		self.save()

	# ------------------------------------------------------------------ stage logic
	def send_form(self, send_mail=None):
		self._expect("send_form")
		if self.status == "Allotted":
			self.status = "Form Sent"
		self.save_as_system()
		mailer.maybe_send(self, "form", send_mail)

	def send_form_reminder(self):
		"""Remind a candidate who has the form mail but has not submitted (an explicit office action,
		so it always sends, whatever 'Send automatically' says)."""
		self._expect("send_form_reminder")
		mailer.send_mail(self, "form_reminder")

	def submit_form(self):
		"""Candidate submitted the application form from the portal."""
		missing = self.missing_mandatory_documents()
		if missing:
			frappe.throw(_("Please upload: {0}").format(", ".join(missing)))
		self.form_submitted_on = now_datetime()
		# a submitted form is read-only again, also after a late submission or corrections the office allowed
		self.portal_open_for_corrections = 0
		corrections = self.status == "Returned for Correction"
		corrected = [d.document_type for d in self.documents if d.correction_requested]
		if self.status in ("Allotted", "Form Sent"):
			self.status = "Form Submitted"
		elif corrections:
			still = [
				d.document_type
				for d in self.documents
				if d.correction_requested
				and (not d.file or d.verification_status == "Returned for Correction")
			]
			if still:
				frappe.throw(_("Please upload a corrected copy of: {0}").format(", ".join(still)))
			self.document_verification_status = "Pending"
			# back in the verification queue: the office records the result again
			self.status = "Interview Scheduled" if self.interview_date else "Form Submitted"
			self.add_comment("Info", _("Candidate re-submitted documents after the correction mail."))
		self.save_as_system()
		self._send_receipt_mails(corrections, corrected)

	def _send_receipt_mails(self, corrections, corrected):
		"""Confirmation to the candidate (form / corrections received) and, for corrections, a heads-up
		to the Admissions Email. A mail problem never blocks the submission itself."""
		try:
			if corrections:
				mailer.maybe_send(self, "corrections_received", extra={"corrected_documents": corrected})
			else:
				mailer.maybe_send(self, "form_received")
		except Exception:
			frappe.log_error(title=f"CLAT receipt mail failed: {self.name}")
		settings = get_settings()
		office = [
			e.strip()
			for e in (settings.office_notification_emails or "")
			.replace(";", ",")
			.replace("\n", ",")
			.split(",")
			if frappe.utils.validate_email_address(e.strip())
		] or ([settings.admissions_email] if settings.admissions_email else [])
		if corrections and settings.notify_office_on_corrections and office:
			try:
				link = frappe.utils.get_url_to_form(self.doctype, self.name)
				docs = "".join(f"<li>{frappe.utils.escape_html(d)}</li>" for d in corrected)
				frappe.sendmail(
					recipients=office,
					subject=_("CLAT: corrected documents received from {0} ({1})").format(
						self.candidate_name, self.admit_card_number
					),
					message=_("{0} ({1}, {2}) has re-uploaded:").format(
						frappe.utils.escape_html(self.candidate_name),
						frappe.utils.escape_html(self.admit_card_number),
						frappe.utils.escape_html(self.admission_round),
					)
					+ f"<ul>{docs}</ul>"
					+ _('Open the candidate and use Record Verification: <a href="{0}">{0}</a>').format(link),
					reference_doctype=self.doctype,
					reference_name=self.name,
				)
			except Exception:
				frappe.log_error(title=f"CLAT office notification failed: {self.name}")

	def schedule_interview(
		self,
		interview_date,
		interview_time=None,
		meeting_link=None,
		meeting_id=None,
		meeting_passcode=None,
		verifier=None,
		send_mail=None,
		interview_start_time=None,
		interview_end_time=None,
	):
		"""Date + start and end time (or the older "HH:MM - HH:MM" text) and the meeting details
		pasted from Zoom (the meeting is created in Zoom, never here). The interview mail with the
		meeting details goes to the candidate."""
		self._expect("schedule_interview")
		if not interview_date:
			frappe.throw(_("Interview date is required."))
		start, end = interview_times(interview_start_time, interview_end_time, interview_time)
		if getdate(interview_date) < getdate(today()):
			frappe.throw(_("The interview date cannot be in the past."))
		rescheduled = bool(self.interview_date)
		self.interview_date = getdate(interview_date)
		self.interview_start_time, self.interview_end_time = start, end
		self.interview_time = time_slot_label(start, end)
		self.meeting_link = clean_meeting_link(meeting_link)
		self.meeting_id = (meeting_id or "").strip()[:140] or None
		self.meeting_passcode = (meeting_passcode or "").strip()[:140] or None
		# verifiers picked here replace the assignment; none picked = keep the assigned verifiers
		from slcm.admission.clat.verifiers import current_verifiers, sync_todos

		before = current_verifiers(self)
		verifiers = parse_verifiers(verifier)
		if verifiers:
			check_verifier(self.programme_level, verifiers)
			self.set("interview_verifiers", [{"user": v} for v in verifiers])
			self.verifier = verifiers[0]
		self.interview_status = "Rescheduled" if rescheduled else "Scheduled"
		self.status = "Interview Scheduled"
		self.save_as_system()
		sync_todos(self, before)
		mailer.maybe_send(self, "interview", send_mail)

	def cancel_interview(self, reason=None):
		"""Call off a scheduled interview: clear the slot and put the candidate back in the queue."""
		if self.status != "Interview Scheduled":
			frappe.throw(_("Only a scheduled interview can be cancelled."))
		when = f"{frappe.utils.format_date(self.interview_date)} {self.interview_time or ''}".strip()
		for f in (
			"interview_date",
			"interview_start_time",
			"interview_end_time",
			"interview_time",
			"meeting_link",
			"meeting_id",
			"meeting_passcode",
		):
			self.set(f, None)
		# the assigned verifiers stay: assignment is separate from the slot
		self.interview_status = ""
		self.status = "Form Submitted" if self.form_submitted_on else "Form Sent"
		self.save_as_system()
		self.add_comment(
			"Info",
			_("Interview on {0} cancelled{1}.").format(
				when, f": {reason.strip()}" if (reason or "").strip() else ""
			),
		)

	def record_verification(
		self,
		result,
		remarks=None,
		deficiency_details=None,
		mark_documents_verified=1,
		send_mail=None,
		correction_deadline=None,
	):
		self._expect("record_verification")
		if result not in ("Verified", "Returned for Correction", "Rejected"):
			frappe.throw(_("Result must be Verified, Returned for Correction or Rejected."))
		if remarks:
			self.verification_remarks = remarks
		self.interview_status = "Completed"
		self.verified_by = frappe.session.user
		self.verified_on = now_datetime()
		self.document_verification_status = result

		if result == "Verified":
			if not self.form_submitted_on:
				frappe.throw(_("The candidate has not submitted the admission form yet."))
			if cint(mark_documents_verified):
				for d in self.documents:
					if d.file and d.verification_status == "Pending":
						d.verification_status = "Verified"
			open_docs = [
				d.document_type
				for d in self.documents
				if d.is_mandatory and d.verification_status != "Verified"
			]
			if open_docs:
				frappe.throw(
					_("Mark these mandatory documents as Verified first: {0}").format(", ".join(open_docs))
				)
			for d in self.documents:
				d.correction_requested = 0
			# Provisionally Accepted comes later, once the team has checked the Consortium fee
			self.status = "Provisionally Verified"
			self.portal_open_for_corrections = 0
			self.save_as_system()
			# the official "Provisional Verification of Documents" mail (asks for the Consortium fee)
			mailer.maybe_send(self, "acceptance", send_mail)
		elif result == "Returned for Correction":
			self.request_documents(
				deficiency_details,
				send_mail=send_mail,
				from_verification=True,
				correction_deadline=correction_deadline,
			)
		else:
			self._close("Rejected", remarks or deficiency_details or _("Documents not in order"), send_mail)

	def mark_provisionally_accepted(self, paid_on=None):
		"""After Provisionally Verified: the admission team has checked on the Consortium portal that
		the candidate paid the confirmation fee. Records that and accepts the candidate."""
		self._expect("mark_provisionally_accepted")
		paid_on = getdate(paid_on) if paid_on else (self.confirmation_fee_paid_on or getdate())
		if getdate(paid_on) > getdate():
			frappe.throw(_("The Consortium fee payment date cannot be in the future."))
		self.confirmation_fee_paid = 1
		self.confirmation_fee_paid_on = paid_on
		self.status = "Provisionally Accepted"
		self.save_as_system()
		self.add_comment(
			"Info",
			_("Consortium confirmation fee checked (paid on {0}): Provisionally Accepted.").format(
				frappe.utils.format_date(paid_on)
			),
		)

	def deficiency_suggestion(self) -> str:
		"""Draft text for the correction mail: rows returned for correction (with their remarks) and
		mandatory documents not uploaded yet."""
		lines = []
		for d in self.documents:
			if d.verification_status == "Returned for Correction":
				lines.append(
					f"- {d.document_type}: {(d.remarks or '').strip() or _('please upload a correct, clear copy')}"
				)
		for d in self.documents:
			if d.is_mandatory and not d.file and d.verification_status != "Returned for Correction":
				lines.append(f"- {d.document_type}: {_('not uploaded yet')}")
		return "\n".join(lines)

	def request_documents(
		self, deficiency_details=None, send_mail=None, from_verification=False, correction_deadline=None
	):
		"""Ask the candidate for missing documents or documents returned for correction: the portal reopens for corrections
		and the correction mail goes out."""
		self._expect("record_verification" if from_verification else "request_documents")
		details = (deficiency_details or "").strip() or self.deficiency_suggestion()
		if not details:
			frappe.throw(
				_(
					"Describe what is missing or wrong, or mark the documents as Returned for Correction with a remark."
				)
			)
		self.deficiency_details = details
		# by when the corrected documents are due (in the mail and on the portal)
		deadline = correction_deadline or self._round().verification_closes_on
		if deadline and get_datetime(deadline) <= now_datetime():
			frappe.throw(_("The correction deadline must be in the future."))
		self.correction_deadline = get_datetime(deadline) if deadline else None
		# the rows the candidate may re-upload in correction mode: sent back, or required and still missing
		for d in self.documents:
			d.correction_requested = int(
				d.verification_status == "Returned for Correction" or bool(d.is_mandatory and not d.file)
			)
		self.document_verification_status = "Returned for Correction"
		self.verified_by = frappe.session.user
		self.verified_on = now_datetime()
		self.status = "Returned for Correction"
		self.portal_open_for_corrections = 1
		self.save_as_system()
		mailer.maybe_send(self, "deficiency", send_mail)

	def send_fee_link(self, send_mail=None):
		self._expect("send_fee_link")
		if self.consortium_status in ("Exit", "Withdrawn"):
			frappe.throw(_("The candidate has chosen {0} at the Consortium.").format(self.consortium_status))
		self.compute_fee()
		if flt(self.net_fee_payable) <= 0:
			money = lambda v: frappe.format_value(flt(v), {"fieldtype": "Currency", "options": "INR"})  # noqa: E731
			frappe.throw(
				_(
					"Net Fee Payable is zero: Total Fee {0} minus Counselling Registration Fee {1} minus Confirmation Fee {2}. "
					"Check the {3} row of the round's Fee Table (the counselling fee is what the candidate paid "
					"the Consortium, from the allotment list)."
				).format(
					money(self.total_fee),
					money(self.less_counselling_fee),
					money(self.less_confirmation_fee),
					self.fee_category_group,
				),
				title=_("Fee not set"),
			)
		self.university_fee_status = "Pending"
		self.status = "Fee Pending"
		self.save_as_system()
		mailer.maybe_send(self, "fee", send_mail)

	def record_fee_payment(self, amount, mode, reference, paid_on=None, payment_request=None, send_mail=None):
		"""Book the University Fee (online capture or an offline receipt entered by Finance)."""
		if self.university_fee_status == "Paid":
			return
		if self.status in FINAL_STATUSES:
			# a late payment on a closed candidate: keep the money trail, leave the status to the office
			self.add_comment(
				"Info",
				_("University Fee {0} received ({1}) after the candidate was {2}. Review needed.").format(
					frappe.format_value(amount, {"fieldtype": "Currency", "options": "INR"}),
					reference,
					self.status,
				),
			)
		else:
			self._expect("record_fee_payment")
			self.status = "Fee Paid"
		self.university_fee_status = "Paid"
		if not self.receipt_number:
			from frappe.model.naming import make_autoname

			self.receipt_number = make_autoname(get_settings().receipt_series or "NLS-RPT-.#####")
		self.fee_paid_amount = flt(amount)
		self.fee_paid_on = get_datetime(paid_on) if paid_on else now_datetime()
		self.payment_mode = mode
		self.payment_reference = reference
		if payment_request:
			self.payment_request = payment_request
		self.save_as_system()
		if self.status == "Fee Paid":
			mailer.maybe_send(self, "fee_received", send_mail)

	def send_reporting_mail(self):
		self._expect("send_reporting_mail")
		if not self._round().reporting_date:
			frappe.throw(_("Set the Reporting Day on round {0} first.").format(self.admission_round))
		mailer.send_mail(self, "reporting")

	def mark_reported(
		self,
		originals_verified,
		parent_accompanied,
		remarks=None,
		documents=None,
		parent_name=None,
		parent_relation=None,
	):
		"""Reporting Day: the candidate came with a parent / guardian and the originals were seen.
		documents = the document rows whose original was seen; every uploaded mandatory one must be."""
		self._expect("mark_reported")
		if not cint(originals_verified):
			frappe.throw(_("Admission is confirmed only after the original documents are verified."))
		if documents is not None:
			seen = set(frappe.parse_json(documents) if isinstance(documents, str) else documents or [])
			missing = [
				d.document_type for d in self.documents if d.file and d.is_mandatory and d.name not in seen
			]
			if missing:
				frappe.throw(
					_("Tick the original of every mandatory document: {0}").format(", ".join(missing)),
					title=_("Originals not verified"),
				)
			for d in self.documents:
				d.original_verified = 1 if d.name in seen and d.file else 0
		if cint(parent_accompanied) and not (parent_name or "").strip():
			frappe.throw(_("Enter the name of the parent or guardian who came."))
		if parent_relation and parent_relation not in ("Father", "Mother", "Guardian"):
			frappe.throw(_("Relation must be Father, Mother or Guardian."))
		self.reported_on = getdate(today())
		self.originals_verified = 1
		self.parent_accompanied = cint(parent_accompanied)
		self.reporting_parent_name = (parent_name or "").strip()[:140] or None
		self.reporting_parent_relation = parent_relation or None
		self.reported_by = frappe.session.user
		if remarks:
			self.reporting_remarks = remarks
		self.status = "Admission Confirmed"
		self.save_as_system()
		if get_settings().create_student_on_confirmation:
			self.create_student()

	def create_student(self):
		self._expect("create_student")
		from slcm.admission.clat.student import create_student_from_candidate

		student = create_student_from_candidate(self)
		self.student = student
		self.status = "Enrolled"
		self.save_as_system()
		return student

	def mark_class_xii(self, outcome):
		if outcome not in ("Received", "Not Met"):
			frappe.throw(_("Outcome must be Received or Not Met."))
		self.class_xii_compliance = outcome
		if outcome == "Received":
			self.class_xii_received_on = getdate(today())
		self.save_as_system()

	def _close(self, outcome, reason, send_mail=None):
		self.status = outcome
		self.cancellation_reason = reason
		self.cancelled_on = now_datetime()
		self.portal_open_for_corrections = 0
		if self.university_fee_status in ("Pending", "Overdue"):
			self.university_fee_status = "Not Due"
		self.save_as_system()
		# a withdrawal is the candidate's own choice: no cancellation mail unless asked
		if outcome != "Withdrawn" or send_mail:
			mailer.maybe_send(self, "cancellation", send_mail)

	def close(self, outcome, reason, send_mail=None):
		if outcome not in CLOSED_STATUSES:
			frappe.throw(_("Outcome must be one of {0}.").format(", ".join(CLOSED_STATUSES)))
		if self.status in FINAL_STATUSES:
			frappe.throw(_("The candidate is already {0}.").format(self.status))
		if not (reason or "").strip():
			frappe.throw(_("A reason is required."))
		self._close(outcome, reason, send_mail)

	# ------------------------------------------------------------------ form actions (permission-checked)
	@frappe.whitelist()
	def action_send_form(self, send_mail: int = 1):
		self.check_permission("write")
		self.send_form(send_mail=cint(send_mail))

	@frappe.whitelist(methods=["POST"])
	def action_send_form_reminder(self):
		self.check_permission("write")
		self.send_form_reminder()

	@frappe.whitelist()
	def action_schedule_interview(
		self,
		interview_date: str,
		interview_start_time: str | None = None,
		interview_end_time: str | None = None,
		interview_time: str | None = None,
		meeting_link: str | None = None,
		meeting_id: str | None = None,
		meeting_passcode: str | None = None,
		verifier: str | list | None = None,
		send_mail: int = 1,
	):
		self.check_permission("write")
		self.schedule_interview(
			interview_date,
			interview_time,
			meeting_link,
			meeting_id,
			meeting_passcode,
			verifier,
			send_mail=cint(send_mail),
			interview_start_time=interview_start_time,
			interview_end_time=interview_end_time,
		)

	@frappe.whitelist()
	def action_cancel_interview(self, reason: str | None = None):
		self.check_permission("write")
		self.cancel_interview(reason)

	@frappe.whitelist()
	def action_record_verification(
		self,
		result: str,
		remarks: str | None = None,
		deficiency_details: str | None = None,
		mark_documents_verified: int = 1,
		send_mail: int = 1,
		correction_deadline: str | None = None,
	):
		self.check_permission("write")
		self.record_verification(
			result,
			remarks,
			deficiency_details,
			mark_documents_verified,
			send_mail=cint(send_mail),
			correction_deadline=correction_deadline,
		)

	@frappe.whitelist()
	def action_request_documents(
		self,
		deficiency_details: str | None = None,
		send_mail: int = 1,
		correction_deadline: str | None = None,
	):
		self.check_permission("write")
		self.request_documents(
			deficiency_details, send_mail=cint(send_mail), correction_deadline=correction_deadline
		)

	@frappe.whitelist()
	def action_deficiency_suggestion(self):
		self.check_permission("read")
		return self.deficiency_suggestion()

	@frappe.whitelist(methods=["POST"])
	def action_mark_provisionally_accepted(self, paid_on: str | None = None):
		self.check_permission("write")
		self.mark_provisionally_accepted(paid_on or None)

	@frappe.whitelist()
	def action_send_fee_link(self, send_mail: int = 1):
		self.check_permission("write")
		self.send_fee_link(send_mail=cint(send_mail))

	@frappe.whitelist()
	def action_record_offline_payment(
		self,
		amount: float,
		reference: str,
		paid_on: str | None = None,
		send_mail: int = 1,
		bank: str | None = None,
	):
		self.check_permission("write")
		if flt(amount) <= 0 or not (reference or "").strip():
			frappe.throw(_("Amount and payment reference are required."))
		if self.university_fee_status == "Paid":
			frappe.throw(_("The University Fee is already recorded as paid."))
		self.payment_bank = (bank or "").strip()[:140] or None
		self.record_fee_payment(flt(amount), "Offline", reference.strip(), paid_on, send_mail=cint(send_mail))

	@frappe.whitelist()
	def action_send_reporting_mail(self):
		self.check_permission("write")
		self.send_reporting_mail()

	@frappe.whitelist()
	def action_mark_reported(
		self,
		originals_verified: int,
		parent_accompanied: int = 0,
		remarks: str | None = None,
		documents: str | list | None = None,
		parent_name: str | None = None,
		parent_relation: str | None = None,
	):
		self.check_permission("write")
		self.mark_reported(
			originals_verified, parent_accompanied, remarks, documents, parent_name, parent_relation
		)

	@frappe.whitelist()
	def action_create_student(self):
		self.check_permission("write")
		if not frappe.has_permission("Student Master", "create"):
			frappe.throw(_("You are not permitted to create Student Master records."), frappe.PermissionError)
		return self.create_student()

	@frappe.whitelist()
	def action_mark_class_xii(self, outcome: str):
		self.check_permission("write")
		self.mark_class_xii(outcome)

	@frappe.whitelist()
	def action_close(self, outcome: str, reason: str, send_mail: int = 0):
		self.check_permission("write")
		self.close(outcome, reason, send_mail=cint(send_mail))

	@frappe.whitelist()
	def action_resend_mail(self, mail_type: str):
		self.check_permission("write")
		if mail_type not in MAIL_TYPES:
			frappe.throw(_("Unknown mail type {0}").format(mail_type))
		mailer.send_mail(self, mail_type)

	@frappe.whitelist()
	def action_preview_mail(self, mail_type: str):
		self.check_permission("read")
		if mail_type not in MAIL_TYPES:
			frappe.throw(_("Unknown mail type {0}").format(mail_type))
		subject, body = mailer.render_mail(self, mail_type)
		return {"subject": subject, "body": body}

	@frappe.whitelist(methods=["POST"])
	def action_reset_portal_password(self):
		"""Forget the candidate's portal password (every record of this admit card) and end their
		sessions. At the next visit they use 'First time login' (Date of Birth) and set a new one."""
		self.check_permission("write")
		from slcm.admission.clat.portal import clear_portal_password

		clear_portal_password(self.admit_card_number)
		return True


# ---------------------------------------------------------------------- bulk actions


def _bulk_confirmation_fee(d, p):
	d.confirmation_fee_paid = 1
	d.confirmation_fee_paid_on = p.get("paid_on") or today()
	d.save_as_system()


def _bulk_resend(d, p):
	if p.get("mail_type") not in MAIL_TYPES:
		frappe.throw(_("Unknown mail type"))
	mailer.send_mail(d, p["mail_type"])


# Each bulk action gets the candidate and the (validated) parameters from the list dialog.
BULK_ACTIONS = {
	"send_form": lambda d, p: d.send_form(),
	"send_form_reminder": lambda d, p: d.send_form_reminder(),
	"schedule_interview": lambda d, p: d.schedule_interview(
		p.get("interview_date"),
		p.get("interview_time"),
		p.get("meeting_link"),
		p.get("meeting_id"),
		p.get("meeting_passcode"),
		p.get("verifier"),
		send_mail=cint(p.get("send_mail", 1)),
		interview_start_time=p.get("interview_start_time"),
		interview_end_time=p.get("interview_end_time"),
	),
	"send_interview_mail": lambda d, p: mailer.send_mail(d, "interview"),
	"request_documents": lambda d, p: d.request_documents(
		p.get("deficiency_details"),
		send_mail=cint(p.get("send_mail", 1)),
		correction_deadline=p.get("correction_deadline") or None,
	),
	"mark_confirmation_fee": _bulk_confirmation_fee,
	"mark_provisionally_accepted": lambda d, p: d.mark_provisionally_accepted(p.get("paid_on") or None),
	"send_fee_link": lambda d, p: d.send_fee_link(),
	"send_reporting_mail": lambda d, p: d.send_reporting_mail(),
	"create_student": lambda d, p: d.create_student(),
	"close": lambda d, p: d.close(p.get("outcome"), p.get("reason"), send_mail=cint(p.get("send_mail"))),
	"resend_mail": _bulk_resend,
}
BULK_PARAMS = {
	"schedule_interview": (
		"interview_date",
		"interview_start_time",
		"interview_end_time",
		"interview_time",
		"meeting_link",
		"meeting_id",
		"meeting_passcode",
		"verifier",
		"send_mail",
	),
	"request_documents": ("deficiency_details", "send_mail", "correction_deadline"),
	"mark_confirmation_fee": ("paid_on",),
	"mark_provisionally_accepted": ("paid_on",),
	"close": ("outcome", "reason", "send_mail"),
	"resend_mail": ("mail_type",),
}
BULK_LABELS = {
	"send_form": "Send Admission Form",
	"send_form_reminder": "Send Form Reminder",
	"schedule_interview": "Schedule Interview",
	"send_interview_mail": "Resend Interview Mail",
	"request_documents": "Ask for Documents",
	"mark_confirmation_fee": "Mark Confirmation Fee Paid",
	"mark_provisionally_accepted": "Mark Provisionally Accepted",
	"send_fee_link": "Send Fee Payment Link",
	"send_reporting_mail": "Send Reporting Day Mail",
	"create_student": "Create Student",
	"close": "Withdraw / Cancel",
	"resend_mail": "Resend Mail",
}
ENQUEUE_ABOVE = 20


@frappe.whitelist(methods=["POST"])
def bulk_action(names: list | str, action: str, params: dict | str | None = None):
	"""Run one stage action on many candidates. Large batches go to a background job."""
	names = frappe.parse_json(names) if isinstance(names, str) else names
	if action not in BULK_ACTIONS:
		frappe.throw(_("Unknown action {0}").format(action))
	params = frappe.parse_json(params) if isinstance(params, str) else (params or {})
	if not isinstance(params, dict):
		frappe.throw(_("Invalid parameters"))
	# only the parameters this action takes, as short strings (lists, e.g. verifiers, stay JSON)
	params = {
		k: (
			(frappe.as_json(v, indent=None) if isinstance(v, list) else str(v))[:2000]
			if v is not None
			else None
		)
		for k, v in params.items()
		if k in BULK_PARAMS.get(action, ())
	}
	if not isinstance(names, list) or not names:
		frappe.throw(_("Select at least one candidate."))
	names = [str(n) for n in names][:2000]
	for name in names:
		frappe.has_permission("CLAT Admission Candidate", "write", doc=name, throw=True)
	if action == "create_student" and not frappe.has_permission("Student Master", "create"):
		frappe.throw(_("You are not permitted to create Student Master records."), frappe.PermissionError)

	if len(names) > ENQUEUE_ABOVE:
		frappe.enqueue(
			run_bulk_action,
			queue="long",
			timeout=3600,
			names=names,
			action=action,
			params=params,
			notify_user=frappe.session.user,
		)
		return {"queued": True, "count": len(names)}
	return run_bulk_action(names, action, params=params)


def run_bulk_action(names, action, notify_user=None, params=None):
	"""Background-safe loop: one candidate failing does not stop the rest."""
	done, failed = [], []
	for name in names:
		frappe.db.savepoint("clat_bulk")
		try:
			doc = frappe.get_doc("CLAT Admission Candidate", name)
			BULK_ACTIONS[action](doc, params or {})
			done.append(name)
		except Exception as e:
			frappe.db.rollback(save_point="clat_bulk")
			frappe.clear_last_message()
			failed.append({"name": name, "error": frappe.utils.strip_html(str(e))[:300]})
		if notify_user:
			# a long background run keeps each finished candidate even if a later one breaks the job
			if not frappe.flags.in_test:
				frappe.db.commit()  # nosemgrep: frappe-manual-commit

	result = {"done": len(done), "failed": failed}
	if notify_user:
		_notify_bulk_result(notify_user, action, result)
	return result


def _notify_bulk_result(user, action, result):
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

	lines = "".join(
		f"<li>{frappe.utils.escape_html(f['name'])}: {frappe.utils.escape_html(f['error'])}</li>"
		for f in result["failed"][:50]
	)
	enqueue_create_notification(
		[user],
		{
			"subject": _("CLAT: {0} done for {1}, failed for {2}").format(
				_(BULK_LABELS.get(action, action)), result["done"], len(result["failed"])
			),
			"email_content": f"<ul>{lines}</ul>" if lines else "",
			"document_type": "CLAT Admission Candidate",
			"type": "Alert",
		},
	)
