# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT mails from the Admissions Office's 2027 drafts: every template renders for BA LLB and LLM,
the Form Reminder stage, and the patch that brings saved templates up to the drafts."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, now_datetime, today

from slcm.admission.clat import MAIL_TYPES, mailer
from slcm.admission.clat.defaults import TEMPLATES, apply_defaults
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	CANDIDATE,
	IGNORE_TEST_RECORD_DEPENDENCIES,  # read by the test runner
	cleanup_test_data,
	fill_and_submit,
	make_candidate,
	make_round,
)

DRAFT_PATCH = "slcm.patches.v2_0.clat_mails_office_drafts_dec09"


class TestCLATMailDrafts(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		apply_defaults()
		# a fresh site (CI) has neither; the round links a Programme and defaults its gateway to Razorpay
		if not frappe.db.exists("Payment Gateway", "Razorpay"):
			frappe.get_doc({"doctype": "Payment Gateway", "gateway": "Razorpay"}).insert(
				ignore_permissions=True
			)
		if not frappe.db.get_value("Programme", {}, "name"):
			frappe.get_doc(
				{
					"doctype": "Programme",
					"program_code": "_TCLATM",
					"program_name": "_Test CLAT Mail Programme",
					"level_of_study": "Undergraduate",
					"program_status": "Active",
				}
			).insert(ignore_permissions=True, ignore_mandatory=True)
		# a fresh site (CI) has no outgoing Email Account, and frappe.sendmail refuses to queue without one;
		# Frappe skips the SMTP check in tests, and nothing is sent from a test run
		if not frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}):
			frappe.get_doc(
				{
					"doctype": "Email Account",
					"email_account_name": "_Test CLAT Outgoing",
					"email_id": "clat-outgoing@example.com",
					"enable_outgoing": 1,
					"default_outgoing": 1,
					"smtp_server": "smtp.example.com",
					"smtp_port": 587,
					"password": "password",
				}
			).insert(ignore_permissions=True)
		cls._auto_send = frappe.db.get_single_value("CLAT Admission Settings", "auto_send_mails")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("CLAT Admission Settings", "auto_send_mails", cls._auto_send)
		cleanup_test_data()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("CLAT Admission Settings", "auto_send_mails", 1)

	def _round(self, level="UG", **kw):
		return make_round(
			round_title=f"_Test CLAT {self._testMethodName} {level}",
			programme_level=level,
			confirmation_fee_deadline=add_to_date(now_datetime(), days=3),
			**kw,
		)

	# ------------------------------------------------------------------ every template renders
	def test_every_mail_renders_for_ug_and_pg(self):
		meta = frappe.get_meta("CLAT Admission Settings")
		for level, admit in (("UG", "900000901"), ("PG", "900000902")):
			rnd = self._round(level, notification_date=add_days(today(), -30))
			cand = make_candidate(
				rnd.name,
				admit,
				programme_level=level,
				interview_date=add_days(today(), 1),
				interview_time="11:00 - 12:00",
				meeting_link="https://teams.microsoft.com/l/test",
			)
			programme = frappe.get_doc("CLAT Programme", rnd.clat_programme)
			for mail_type, spec in MAIL_TYPES.items():
				f = spec["template"]
				if spec.get("per_programme"):
					self.assertTrue(programme.meta.has_field(f), f"CLAT Programme has no field {f}")
					self.assertTrue(programme.get(f), f"{programme.name}: {f}")
				else:
					self.assertTrue(meta.has_field(f), f"Settings has no field {f}")
					self.assertTrue(frappe.db.get_single_value("CLAT Admission Settings", f), f)
				subject, body = mailer.render_mail(cand, mail_type)
				where = f"{mail_type} ({level})"
				self.assertTrue(subject.strip(), where)
				for text in (subject, body):
					self.assertNotIn("{{", text, where)
					self.assertNotIn("{%", text, where)
					self.assertNotIn("None", text, where)
				self.assertIn(cand.candidate_name, body, where)

	def test_draft_wording(self):
		rnd = self._round("UG", notification_date="2025-12-22")
		frappe.db.set_value("CLAT Admission Round", rnd.name, "fee_deadline", "2027-03-15 17:00:00")
		frappe.clear_document_cache("CLAT Admission Round", rnd.name)
		cand = make_candidate(rnd.name, "900000903", programme_level="UG")

		_s, acceptance = mailer.render_mail(cand, "acceptance")
		self.assertIn("You are required to pay the fees</b> within the deadline", acceptance)
		self.assertIn(
			"Programme, dated December 22, 2025 <b>[1700 hours, March 15, 2027]</b></p>", acceptance
		)
		self.assertIn("to CLAT Consortium of NLUs <b>by ", acceptance)
		self.assertIn("by <b>1700 hours, March 15, 2027.</b></li>", acceptance)
		self.assertIn("[Class XII or equivalent examination]", acceptance)

		_s, fee = mailer.render_mail(cand, "fee")
		self.assertIn(
			"university <b>fees</b> before <b>1700 hours (5 pm), March 15, 2027 through this payment gateway:</b>",
			fee,
		)
		self.assertIn("on or before March 15, 2027, 1700 hours (5 pm),</b>", fee)
		self.assertIn("<u>regardless of whether they have applied for financial aid or not</u>", fee)
		self.assertIn("University by <b>1700 hours (5 pm), March 15, 2027.</b></li>", fee)

		_s, interview = mailer.render_mail(cand, "interview")
		self.assertIn("<b><u>Though each interview may not take longer than 5 minutes", interview)
		self.assertIn("<b>Meeting ID:</b>", interview)

		subject, received = mailer.render_mail(cand, "form_received")
		self.assertIn("Confirmation of Application Details & Document Submission", subject)
		self.assertIn("5-year B.A., LL.B. (Hons.) programme", received)
		self.assertIn("What Happens Next?", received)

		subject, reminder = mailer.render_mail(cand, "form_reminder")
		self.assertEqual(subject, "Reminder \u2013 Mandatory Information Submission on Admission Portal")
		self.assertIn("hours on", reminder)

		# corrections before the interview promise a slot; after it, the outcome
		_s, before = mailer.render_mail(cand, "corrections_received")
		self.assertIn("scheduled online interview slot", before)
		cand.interview_date = add_days(today(), -1)
		_s, after = mailer.render_mail(cand, "corrections_received")
		self.assertNotIn("scheduled online interview slot", after)
		self.assertIn("informed of the outcome", after)

		# LLM programme (its own drafts): no "5-year", "Consortium of NLUs", a dash before the deadline and no "(5 pm)"
		pg_round = self._round("PG", notification_date="2025-12-22")
		frappe.db.set_value("CLAT Admission Round", pg_round.name, "fee_deadline", "2027-03-15 17:00:00")
		frappe.clear_document_cache("CLAT Admission Round", pg_round.name)
		pg = make_candidate(pg_round.name, "900000904", programme_level="PG")
		_s, received_pg = mailer.render_mail(pg, "form_received")
		self.assertIn("admission to the LL.M. programme", received_pg)

		subject, acceptance_pg = mailer.render_mail(pg, "acceptance")
		self.assertEqual(
			subject, "Provisional Verification of Documents for Admission into the LL.M. Programme"
		)
		self.assertIn(
			"Notification on Admission to LLM Programme, dated December 22, 2025 \u2013 <b>1700 hours, March 15, 2027.</b></p>",
			acceptance_pg,
		)
		self.assertIn("Payment of Confirmation Fees to Consortium of NLUs <b>by ", acceptance_pg)
		self.assertIn("[LLB or equivalent examination]", acceptance_pg)

		_s, fee_pg = mailer.render_mail(pg, "fee")
		self.assertIn("before <b>1700 hours, March 15, 2027 through this payment gateway:</b>", fee_pg)
		self.assertIn("on or before March 15, 2027, 1700 hours,</b>", fee_pg)
		self.assertIn("<u>regardless of whether they have applied for financial aid or not</u>", fee_pg)
		self.assertIn("University by <b>1700 hours, March 15, 2027.</b></li>", fee_pg)
		self.assertIn("[LLB or equivalent examination]", fee_pg)
		self.assertNotIn("(5 pm)", fee_pg)

	def test_notification_link_only_for_public_files(self):
		self.assertEqual(mailer._public_notification_url(None), "")
		self.assertEqual(mailer._public_notification_url("/private/files/notification.pdf"), "")
		self.assertTrue(
			mailer._public_notification_url("/files/notification.pdf").endswith("/files/notification.pdf")
		)

	# ------------------------------------------------------------------ form reminder
	def test_form_reminder_only_while_form_unsubmitted(self):
		cand = make_candidate(self._round().name, "900000905")
		with self.assertRaises(frappe.ValidationError):  # Allotted: the form mail has not gone out
			cand.send_form_reminder()
		cand.send_form()
		cand.reload()
		cand.action_send_form_reminder()
		self.assertTrue(frappe.db.get_value(CANDIDATE, cand.name, "form_reminder_sent_on"))
		self.assertTrue(
			frappe.db.exists(
				"Email Queue",
				{
					"reference_name": cand.name,
					"message": ["like", "%Mandatory Information Submission on Admission Portal%"],
				},
			)
		)
		frappe.set_user("Guest")
		fill_and_submit(frappe.get_doc(CANDIDATE, cand.name))
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.ValidationError):  # submitted: nothing to remind
			frappe.get_doc(CANDIDATE, cand.name).send_form_reminder()

	def test_form_reminder_needs_write_permission(self):
		cand = make_candidate(self._round().name, "900000906")
		cand.send_form()
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(CANDIDATE, cand.name).action_send_form_reminder()

	def test_round_sends_reminders_to_waiting_candidates_only(self):
		rnd = self._round()
		waiting = make_candidate(rnd.name, "900000907")
		waiting.send_form()
		allotted = make_candidate(rnd.name, "900000908", rank=11)
		result = frappe.get_doc("CLAT Admission Round", rnd.name).run_stage_action("await_form")
		self.assertEqual(result["done"], 1)
		self.assertTrue(frappe.db.get_value(CANDIDATE, waiting.name, "form_reminder_sent_on"))
		self.assertFalse(frappe.db.get_value(CANDIDATE, allotted.name, "form_reminder_sent_on"))
		# steps without a bulk action stay refused
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc("CLAT Admission Round", rnd.name).run_stage_action("verify")

	# ------------------------------------------------------------------ patch
	def test_patch_updates_defaults_keeps_office_edits_and_reruns(self):
		patch = frappe.get_module(DRAFT_PATCH)
		name = "CLAT - Form Received"
		new_subject, _body = next((s, b) for n, s, b in TEMPLATES.values() if n == name)
		old_fp, old_subject = patch.PREVIOUS[name]
		saved = dict(patch.PREVIOUS)
		# the shared CLAT cleanup commits in tearDownClass, so put the site's template back ourselves
		original = frappe.db.get_value("Email Template", name, ["subject", "response_html"], as_dict=True)
		try:
			# a template still on the previous default is replaced (subject and body)
			stale = "<p>previous default</p>"
			patch.PREVIOUS[name] = (patch.fingerprint(stale), old_subject)
			frappe.db.set_value("Email Template", name, {"response_html": stale, "subject": old_subject})
			patch.execute()
			row = frappe.db.get_value("Email Template", name, ["subject", "response_html"], as_dict=True)
			self.assertEqual(row.subject, new_subject)
			self.assertIn("What Happens Next?", row.response_html)

			# an office edit is kept, also when the patch runs again
			frappe.db.set_value("Email Template", name, "response_html", "<p>office wording</p>")
			patch.execute()
			patch.execute()
			self.assertEqual(
				frappe.db.get_value("Email Template", name, "response_html"), "<p>office wording</p>"
			)
		finally:
			patch.PREVIOUS.clear()
			patch.PREVIOUS.update(saved)
			frappe.db.set_value("Email Template", name, dict(original))
		self.assertEqual(saved[name][0], old_fp)

	def test_patch_links_form_reminder_template(self):
		original = frappe.db.get_single_value("CLAT Admission Settings", "tpl_form_reminder")
		try:
			frappe.db.set_single_value("CLAT Admission Settings", "tpl_form_reminder", None)
			frappe.get_module(DRAFT_PATCH).execute()
			self.assertEqual(
				frappe.db.get_single_value("CLAT Admission Settings", "tpl_form_reminder"),
				"CLAT - Form Reminder",
			)
		finally:
			frappe.db.set_single_value("CLAT Admission Settings", "tpl_form_reminder", original)
