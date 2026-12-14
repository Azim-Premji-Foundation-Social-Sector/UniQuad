# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT staff app bulk mail (Candidates → Send mail) and the Helpdesk tab of the candidate portal."""

import base64

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.clat import bulk_mail, helpdesk
from slcm.admission.clat.defaults import apply_defaults
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	CANDIDATE,
	IGNORE_TEST_RECORD_DEPENDENCIES,  # read by the test runner
	PDF,
	_tok,
	cleanup_test_data,
	make_candidate,
	make_round,
)

NO_ROLE_USER = "clat-bulkmail-norole@example.com"


def _attachment(n: int = 0) -> str:
	"""A private file uploaded by the current user, as the office's Attach files does (n: a distinct
	file; Frappe gives files with the same content the same URL)."""
	f = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"clat_bulk_notice_{n}.pdf",
			"content": base64.b64decode(PDF.split(",", 1)[1]) + f"%{n}\n".encode(),
			"is_private": 1,
		}
	).insert()
	return f.file_url


class TestCLATBulkMailAndHelpdesk(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		apply_defaults()
		if not frappe.db.get_value("Programme", {}, "name"):
			raise cls.skipTest(cls, "needs at least one Programme")
		# frappe.sendmail refuses to queue without an outgoing account; nothing is sent from a test run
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
		if not frappe.db.exists("User", NO_ROLE_USER):
			frappe.get_doc(
				{"doctype": "User", "email": NO_ROLE_USER, "first_name": "No Role", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		helpdesk.setup()

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		cands = frappe.get_all(CANDIDATE, {"admission_round": ["like", "_Test CLAT%"]}, pluck="name")
		if frappe.db.exists("DocType", "HD Ticket") and cands:
			for t in frappe.get_all("HD Ticket", {helpdesk.LINK_FIELD: ["in", cands]}, pluck="name"):
				frappe.delete_doc("HD Ticket", t, force=1, ignore_permissions=True)
		cleanup_test_data()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		self.round = make_round(round_title=f"_Test CLAT {self._testMethodName}")

	def tearDown(self):
		frappe.set_user("Administrator")

	# ------------------------------------------------------------------ bulk mail
	def test_bulk_mail_one_personal_mail_each_with_attachment(self):
		a = make_candidate(self.round.name, admit="900000701", candidate_name="Asha Rao")
		b = make_candidate(self.round.name, admit="900000702", candidate_name="Bala Iyer")
		c = make_candidate(self.round.name, admit="900000703")
		frappe.db.set_value(CANDIDATE, c.name, "email", "")
		url = _attachment()

		res = bulk_mail.send_bulk_mail(
			[a.name, b.name, c.name, a.name],  # a repeated tick is mailed once
			subject="Reporting for {{ doc.candidate_name }}",
			body="<p>Dear {{ doc.candidate_name | e }}, your admit card is {{ doc.admit_card_number }}.</p>",
			attachments=[url],
			template="CLAT - Reporting Day",
		)

		self.assertEqual(res["done"], 2)
		self.assertEqual([f["name"] for f in res["failed"]], [c.name])
		for cand in (a, b):
			q = frappe.get_all(
				"Email Queue",
				filters={"reference_doctype": CANDIDATE, "reference_name": cand.name},
				fields=["name", "message", "attachments"],
			)
			self.assertEqual(len(q), 1)
			self.assertIn(cand.candidate_name, q[0].message)
			self.assertIn(cand.admit_card_number, q[0].message)
			self.assertIn("fid", q[0].attachments)
			self.assertTrue(
				frappe.db.exists(
					"Comment",
					{
						"reference_doctype": CANDIDATE,
						"reference_name": cand.name,
						"content": ["like", "Mail sent:%"],
					},
				)
			)
		self.assertFalse(frappe.db.exists("Email Queue", {"reference_name": c.name}))

	def test_bulk_mail_needs_write_permission(self):
		a = make_candidate(self.round.name, admit="900000711")
		frappe.set_user(NO_ROLE_USER)
		with self.assertRaises(frappe.PermissionError):
			bulk_mail.send_bulk_mail([a.name], subject="Hello", body="<p>Hi</p>")
		with self.assertRaises(frappe.PermissionError):
			bulk_mail.get_options()

	def test_bulk_mail_refuses_broken_text_and_too_many_files(self):
		a = make_candidate(self.round.name, admit="900000721")
		with self.assertRaises(frappe.ValidationError):
			bulk_mail.send_bulk_mail([a.name], subject="Hello", body="<p>{{ doc.candidate_name </p>")
		with self.assertRaises(frappe.ValidationError):
			bulk_mail.send_bulk_mail([a.name], subject="", body="<p>Hi</p>")
		with self.assertRaises(frappe.ValidationError):
			bulk_mail.send_bulk_mail(
				[a.name], subject="Hi", body="<p>Hi</p>", attachments=["/private/files/nope.pdf"]
			)
		urls = [_attachment(i) for i in range(bulk_mail.MAX_ATTACHMENTS + 1)]
		with self.assertRaises(frappe.ValidationError):
			bulk_mail.send_bulk_mail([a.name], subject="Hi", body="<p>Hi</p>", attachments=urls)

	def test_bulk_mail_options_and_template(self):
		opts = bulk_mail.get_options()
		names = [t.name for t in opts["templates"]]
		self.assertTrue(names and all(n.startswith("CLAT - ") for n in names))
		t = bulk_mail.get_template(names[0])
		self.assertTrue(t["body"])
		with self.assertRaises(frappe.ValidationError):
			bulk_mail.get_template("Some Other Template")

	# ------------------------------------------------------------------ helpdesk
	def test_helpdesk_setup_is_idempotent(self):
		helpdesk.setup()
		helpdesk.setup()
		self.assertEqual(frappe.db.get_value("HD Ticket Type", helpdesk.TICKET_TYPE, "team"), helpdesk.TEAM)
		self.assertEqual(
			frappe.db.count("HD Ticket Type Of Issue", {"ticket_type": helpdesk.TICKET_TYPE}),
			len(helpdesk.ISSUES),
		)

	def test_candidate_raises_ticket_and_replies(self):
		a = make_candidate(self.round.name, admit="900000731", candidate_name="Asha Rao")
		tok = _tok(a)
		frappe.set_user("Guest")  # the portal runs as Guest with the session token

		res = helpdesk.create_ticket(
			tok,
			issue="Fee and Payment",
			subject="Fee receipt not received",
			description="I paid on Monday.\nPlease check.",
			files=[{"filename": "proof.pdf", "filedata": PDF}],
		)
		t = frappe.get_doc("HD Ticket", res["ticket"])
		self.assertEqual(t.agent_group, helpdesk.TEAM)
		self.assertEqual(t.get(helpdesk.LINK_FIELD), a.name)
		self.assertEqual(t.raised_by, a.email)
		self.assertEqual(t.custom_type_of_issue, "CLAT Admission-Fee and Payment")
		# the office's reply mails link to the CLAT portal, not the Helpdesk customer portal
		self.assertTrue(t.portal_uri.endswith(f"/clat-admission/helpdesk/{t.name}"))
		self.assertFalse(frappe.db.exists("Communication", {"reference_name": t.name, "sender": "Guest"}))

		listed = helpdesk.get_tickets(tok)
		self.assertEqual([x["name"] for x in listed["tickets"]], [t.name])
		self.assertIn("Fee and Payment", listed["issues"])

		detail = helpdesk.get_ticket(tok, t.name)
		self.assertTrue(detail["can_reply"])
		self.assertEqual(len(detail["messages"]), 1)
		self.assertIn("I paid on Monday.", detail["messages"][0]["text"])
		self.assertEqual(len(detail["messages"][0]["files"]), 1)

		helpdesk.reply_ticket(tok, t.name, "Any update?")
		detail = helpdesk.get_ticket(tok, t.name)
		self.assertEqual(len(detail["messages"]), 2)
		self.assertEqual(detail["messages"][1]["text"], "Any update?")

		frappe.set_user("Administrator")
		frappe.db.set_value("HD Ticket", t.name, {"status": "Closed", "status_category": "Closed"})
		frappe.set_user("Guest")
		self.assertFalse(helpdesk.get_ticket(tok, t.name)["can_reply"])
		with self.assertRaises(frappe.ValidationError):
			helpdesk.reply_ticket(tok, t.name, "Reopen please")

	def test_candidate_sees_only_own_tickets(self):
		a = make_candidate(self.round.name, admit="900000741")
		b = make_candidate(self.round.name, admit="900000742")
		tok_a, tok_b = _tok(a), _tok(b)
		frappe.set_user("Guest")
		ticket = helpdesk.create_ticket(
			tok_a, issue="Interview", subject="Slot", description="Can I move it?"
		)["ticket"]
		self.assertEqual(helpdesk.get_tickets(tok_b)["tickets"], [])
		with self.assertRaises(frappe.DoesNotExistError):
			helpdesk.get_ticket(tok_b, ticket)
		with self.assertRaises(frappe.DoesNotExistError):
			helpdesk.reply_ticket(tok_b, ticket, "Not mine")
		with self.assertRaises(frappe.PermissionError):
			helpdesk.get_tickets("not-a-real-session-token-0000000000")

	def test_create_ticket_validates_input(self):
		a = make_candidate(self.round.name, admit="900000751")
		tok = _tok(a)
		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):
			helpdesk.create_ticket(tok, issue="Something else", subject="x", description="y")
		with self.assertRaises(frappe.ValidationError):
			helpdesk.create_ticket(tok, issue="Other", subject="  ", description="y")
		with self.assertRaises(frappe.ValidationError):
			helpdesk.create_ticket(
				tok,
				issue="Other",
				subject="x",
				description="y",
				files=[
					{
						"filename": "fake.pdf",
						"filedata": "data:application/pdf;base64," + base64.b64encode(b"not a pdf").decode(),
					}
				],
			)
