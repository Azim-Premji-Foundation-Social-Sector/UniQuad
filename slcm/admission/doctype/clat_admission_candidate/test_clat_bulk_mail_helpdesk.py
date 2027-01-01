# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT staff app bulk mail (Candidates → Send mail) and the Helpdesk tab of the candidate portal."""

import base64
import json

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.clat import bulk_mail, helpdesk
from slcm.admission.clat.defaults import apply_defaults
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	CANDIDATE,
	IGNORE_TEST_RECORD_DEPENDENCIES,  # read by the test runner
	PDF,
	_drop_agents,
	_tok,
	cleanup_test_data,
	make_candidate,
	make_round,
)

NO_ROLE_USER = "clat-bulkmail-norole@example.com"


def _drop_other_team_tickets() -> None:
	frappe.set_user("Administrator")
	for t in frappe.get_all("HD Ticket", {"agent_group": "_Test Other Team"}, pluck="name"):
		frappe.delete_doc("HD Ticket", t, force=1, ignore_permissions=True)
	if frappe.db.exists("HD Team", "_Test Other Team"):
		frappe.delete_doc("HD Team", "_Test Other Team", force=1, ignore_permissions=True)


def _programme_team(c) -> str:
	"""The Helpdesk team of the candidate's programme (set up by helpdesk.setup)."""
	return frappe.db.get_value("CLAT Programme", c.clat_programme, "helpdesk_team")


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
		self.assertEqual(t.agent_group, _programme_team(a))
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

	def test_closed_status_is_closed_for_the_candidate(self):
		# Helpdesk files the status "Closed" under the category Resolved, and refuses a customer's reply
		# to it: the portal must show it closed (it showed "Resolved" with a reply box)
		a = make_candidate(self.round.name, admit="900000751")
		tok = _tok(a)
		frappe.set_user("Guest")
		name = helpdesk.create_ticket(tok, issue="Other", subject="Q", description="Question")["ticket"]
		frappe.set_user("Administrator")
		frappe.db.set_value("HD Ticket", name, {"status": "Closed", "status_category": "Resolved"})
		frappe.set_user("Guest")
		detail = helpdesk.get_ticket(tok, name)
		self.assertEqual((detail["category"], detail["label"]), ("Closed", "Closed"))
		self.assertFalse(detail["can_reply"])
		self.assertFalse(detail["can_close"])
		self.assertEqual(helpdesk.get_tickets(tok)["tickets"][0]["category"], "Closed")

	def test_office_source_note_is_not_shown_to_the_candidate(self):
		a = make_candidate(self.round.name, admit="900000752", candidate_name="Ravi K")
		tok = _tok(a)
		frappe.set_user("Guest")
		name = helpdesk.create_ticket(tok, issue="Other", subject="Q", description="My question")["ticket"]
		frappe.set_user("Administrator")
		# the office still sees where the ticket came from
		content = frappe.db.get_value("Communication", {"reference_name": name}, "content")
		self.assertIn("CLAT Admission portal", content)
		frappe.set_user("Guest")
		text = helpdesk.get_ticket(tok, name)["messages"][0]["text"]
		self.assertEqual(text, "My question")

	def test_candidate_closes_own_ticket(self):
		a = make_candidate(self.round.name, admit="900000753")
		b = make_candidate(self.round.name, admit="900000754")
		tok_a, tok_b = _tok(a), _tok(b)
		frappe.set_user("Guest")
		name = helpdesk.create_ticket(tok_a, issue="Other", subject="Q", description="Never mind")["ticket"]
		with self.assertRaises(frappe.DoesNotExistError):
			helpdesk.close_ticket(tok_b, name)  # not theirs
		# unanswered: no rating needed
		self.assertFalse(helpdesk.get_ticket(tok_a, name)["feedback_required"])
		helpdesk.close_ticket(tok_a, name)
		self.assertEqual(frappe.db.get_value("HD Ticket", name, "status"), "Closed")
		self.assertFalse(helpdesk.get_ticket(tok_a, name)["can_reply"])
		with self.assertRaises(frappe.ValidationError):
			helpdesk.close_ticket(tok_a, name)  # already closed

	def test_close_answered_ticket_needs_a_rating(self):
		frappe.set_user("Administrator")
		option = frappe.db.get_value("HD Ticket Feedback Option", {"disabled": 0, "rating": 0.8}, "name")
		if not option:
			option = (
				frappe.get_doc(
					{"doctype": "HD Ticket Feedback Option", "label": "_Test CLAT helpful", "rating": 0.8}
				)
				.insert(ignore_permissions=True)
				.name
			)
		mandatory = frappe.db.get_single_value("HD Settings", "is_feedback_mandatory")
		frappe.db.set_single_value("HD Settings", "is_feedback_mandatory", 1)
		try:
			a = make_candidate(self.round.name, admit="900000755")
			tok = _tok(a)
			frappe.set_user("Guest")
			name = helpdesk.create_ticket(tok, issue="Other", subject="Q", description="Hostel?")["ticket"]
			frappe.set_user("Administrator")
			t = frappe.get_doc("HD Ticket", name)
			t.reply_via_agent("<p>Done.</p>", to=t.raised_by)
			frappe.set_user("Guest")
			detail = helpdesk.get_ticket(tok, name)
			self.assertTrue(detail["feedback_required"])
			self.assertIn(option, [o["name"] for o in detail["feedback_options"]])
			with self.assertRaises(frappe.ValidationError):
				helpdesk.close_ticket(tok, name)  # no rating
			with self.assertRaises(frappe.ValidationError):
				helpdesk.close_ticket(tok, name, feedback="not an option")
			with self.assertRaises(frappe.ValidationError):
				helpdesk.close_ticket(tok, name, feedback=option, feedback_extra="x" * 1001)
			helpdesk.close_ticket(
				tok, name, feedback=option, feedback_extra="Thanks <script>alert(1)</script>"
			)
			frappe.set_user("Administrator")
			row = frappe.db.get_value(
				"HD Ticket", name, ["status", "feedback", "feedback_rating", "feedback_extra"], as_dict=True
			)
			self.assertEqual((row.status, row.feedback, float(row.feedback_rating)), ("Closed", option, 0.8))
			self.assertNotIn("<script", row.feedback_extra)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_single_value("HD Settings", "is_feedback_mandatory", mandatory)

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

	def test_office_helpdesk_page(self):
		"""Office → Helpdesk: the menu and the list follow Helpdesk's permissions (a CLAT Admin once an agent
		of the CLAT team sees CLAT tickets only, not another team's); staff without them get nothing."""
		from slcm.admission.clat.office import get_boot
		from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import _user

		admin, outsider = "clat-office-helpdesk@example.com", "clat-office-hd-agent@example.com"
		_drop_agents(admin, outsider)
		self.addCleanup(_drop_agents, admin, outsider)
		self.addCleanup(_drop_other_team_tickets)
		saved = {
			f: frappe.db.get_single_value("HD Settings", f)
			for f in ("restrict_tickets_by_agent_group", "do_not_restrict_tickets_without_an_agent_group")
		}
		self.addCleanup(lambda: [frappe.db.set_single_value("HD Settings", f, v) for f, v in saved.items()])
		frappe.db.set_single_value("HD Settings", "restrict_tickets_by_agent_group", 1)
		frappe.db.set_single_value("HD Settings", "do_not_restrict_tickets_without_an_agent_group", 0)
		_user(admin, "CLAT Admin")
		_user(outsider, "Agent")  # a Helpdesk agent with no CLAT office access

		a = make_candidate(self.round.name, admit="900000771", candidate_name="Meera Iyer")
		tok = _tok(a)
		frappe.set_user("Guest")
		ticket = helpdesk.create_ticket(
			tok, issue="Documents", subject="Caste certificate", description="Which format?"
		)["ticket"]
		frappe.set_user("Administrator")
		if not frappe.db.exists("HD Team", "_Test Other Team"):
			frappe.get_doc({"doctype": "HD Team", "team_name": "_Test Other Team"}).insert()
		other = frappe.get_doc(
			{
				"doctype": "HD Ticket",
				"subject": "Other team question",
				"description": "Not CLAT",
				"raised_by": "someone-else@example.com",
				"ticket_type": helpdesk.TICKET_TYPE,  # CLAT type, but another team's ticket
				"agent_group": "_Test Other Team",
			}
		).insert(ignore_permissions=True)

		# not a Helpdesk agent yet: no menu, and the call is refused
		frappe.set_user(admin)
		self.assertFalse(get_boot()["can"]["helpdesk"])
		with self.assertRaises(frappe.PermissionError):
			helpdesk.office_tickets(tab="all")

		frappe.set_user("Administrator")
		helpdesk.ensure_clat_admin_agent(admin)
		frappe.set_user(admin)
		self.assertTrue(get_boot()["can"]["helpdesk"])
		res = helpdesk.office_tickets(tab="all")
		names = [r["name"] for r in res["rows"]]
		self.assertIn(ticket, names)
		self.assertNotIn(other.name, names)  # Helpdesk's team rule, through frappe.get_list
		row = next(r for r in res["rows"] if r["name"] == ticket)
		self.assertEqual((row["candidate"], row["admit_card_number"]), (a.name, "900000771"))
		self.assertEqual(row["issue"], "Documents")
		self.assertEqual(row["team"], _programme_team(a))
		self.assertEqual(res["counts"]["all"], len(names))

		# search: admit card, name, #ID; nothing → empty, never everything
		self.assertEqual(
			[r["name"] for r in helpdesk.office_tickets(tab="all", search="900000771")["rows"]], [ticket]
		)
		self.assertEqual(
			[r["name"] for r in helpdesk.office_tickets(tab="all", search="meera")["rows"]], [ticket]
		)
		self.assertEqual(
			[r["name"] for r in helpdesk.office_tickets(tab="all", search=f"#{ticket}")["rows"]], [ticket]
		)
		self.assertEqual(helpdesk.office_tickets(tab="all", search="no-such-ticket-zz")["counts"]["all"], 0)
		self.assertEqual(helpdesk.office_tickets(tab="all", search=other.name)["rows"], [])

		# Custom filter: readable HD Ticket fields and known operators only, counts follow
		def custom(filters, tab="all"):
			return helpdesk.office_tickets(tab=tab, filters=filters)

		fields = {f["fieldname"]: f for f in helpdesk.office_ticket_filter_fields()}
		self.assertTrue({"name", "creation", "subject", "custom_student_id", "status"} <= set(fields))
		self.assertFalse({"Table", "Password", "Section Break"} & {f["fieldtype"] for f in fields.values()})
		by_admit = custom(json.dumps([["custom_student_id", "=", "900000771"]]))
		self.assertEqual([r["name"] for r in by_admit["rows"]], [ticket])
		self.assertEqual(by_admit["counts"]["all"], 1)
		self.assertEqual(custom([["subject", "like", "%no-such-ticket-zz%"]])["counts"]["all"], 0)
		self.assertIn(ticket, [r["name"] for r in custom([["creation", ">", "2000-01-01"]])["rows"]])
		self.assertEqual(
			[
				r["name"]
				for r in custom([["name", "is", "set"], ["custom_student_id", "=", "900000771"]])["rows"]
			],
			[ticket],
		)
		self.assertEqual(custom([["custom_student_id", "=", "900000771"]], tab="closed")["rows"], [])
		# several ticked values: one of / not one of
		mine = ["custom_student_id", "=", "900000771"]
		self.assertEqual(custom([mine, ["status", "in", ["Open", "Replied"]]])["counts"]["all"], 1)
		self.assertEqual(custom([mine, ["status", "not in", ["Open", "Replied"]]])["counts"]["all"], 0)
		self.assertEqual(custom([["name", "=", other.name]])["rows"], [])  # still Helpdesk's team rule
		for bad in (
			[["subject`; drop table x", "=", "x"]],  # not a field
			[["subject", "between", "x"]],  # not an allowed operator
			[["status", "in", "x"]],  # one of: a list of texts, neither empty nor endless
			[["status", "in", []]],
			[["status", "in", [["x"]]]],
			[["status", "in", ["x"] * 101]],
			[["subject", "is", "maybe"]],
			[["subject", "=", True]],
			[["subject", "="]],
			"not json",
			[["subject", "like", "%a%"]] * 21,  # too many rows
		):
			with self.assertRaises(frappe.ValidationError, msg=bad):
				custom(bad)

		# tabs: "Replied" waits on the candidate; the status Closed is Closed, not Resolved
		frappe.set_user("Administrator")
		frappe.db.set_value("HD Ticket", ticket, {"status": "Replied", "status_category": "Paused"})
		frappe.set_user(admin)
		waiting = helpdesk.office_tickets(tab="waiting", search="900000771")["rows"]
		self.assertEqual([(r["name"], r["label"]) for r in waiting], [(ticket, "Waiting on candidate")])
		frappe.set_user("Administrator")
		frappe.db.set_value("HD Ticket", ticket, {"status": "Closed", "status_category": "Resolved"})
		frappe.set_user(admin)
		self.assertEqual(helpdesk.office_tickets(tab="resolved", search="900000771")["rows"], [])
		self.assertEqual(len(helpdesk.office_tickets(tab="closed", search="900000771")["rows"]), 1)
		with self.assertRaises(frappe.ValidationError):
			helpdesk.office_tickets(tab="nope")

		# a Helpdesk agent outside the CLAT office: refused (the office's own check)
		frappe.set_user(outsider)
		with self.assertRaises(frappe.PermissionError):
			helpdesk.office_tickets(tab="all")
		with self.assertRaises(frappe.PermissionError):
			helpdesk.office_ticket_filter_fields()

	def test_office_edits_and_deletes_ticked_tickets(self):
		"""Office → Helpdesk: a CLAT Admin edits and deletes ticked CLAT tickets, never another team's or a
		non-CLAT one; a Helpdesk agent who is only a document verifier may do neither."""
		from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import _user

		admin, verifier = "clat-office-hd-manage@example.com", "clat-office-hd-verifier@example.com"
		_drop_agents(admin, verifier)
		self.addCleanup(_drop_agents, admin, verifier)
		self.addCleanup(_drop_other_team_tickets)
		saved = {
			f: frappe.db.get_single_value("HD Settings", f)
			for f in ("restrict_tickets_by_agent_group", "do_not_restrict_tickets_without_an_agent_group")
		}
		self.addCleanup(lambda: [frappe.db.set_single_value("HD Settings", f, v) for f, v in saved.items()])
		frappe.db.set_single_value("HD Settings", "restrict_tickets_by_agent_group", 1)
		frappe.db.set_single_value("HD Settings", "do_not_restrict_tickets_without_an_agent_group", 0)
		_user(admin, "CLAT Admin")
		_user(verifier, "CLAT Document Verifier")
		frappe.get_doc("User", verifier).add_roles("Agent")
		frappe.get_doc(
			{"doctype": "HD Agent", "user": verifier, "agent_name": "CLAT Verifier", "is_active": 1}
		).insert(ignore_permissions=True)
		helpdesk.ensure_clat_admin_agent(admin)

		c = make_candidate(self.round.name, admit="900000772")
		first, second = self._raise(c), self._raise(c)
		if not frappe.db.exists("HD Team", "_Test Other Team"):
			frappe.get_doc({"doctype": "HD Team", "team_name": "_Test Other Team"}).insert()

		def ticket(**kw):
			return (
				frappe.get_doc(
					{
						"doctype": "HD Ticket",
						"subject": "Not for the CLAT office",
						"description": "Hello",
						"raised_by": "someone-else@example.com",
						**kw,
					}
				)
				.insert(ignore_permissions=True)
				.name
			)

		other_team = ticket(ticket_type=helpdesk.TICKET_TYPE, agent_group="_Test Other Team")
		other_type = frappe.db.get_value("HD Ticket Type", {"name": ["!=", helpdesk.TICKET_TYPE]}, "name")
		not_clat = ticket(ticket_type=other_type, agent_group="_Test Other Team")

		# a verifier has Helpdesk's own delete right as an agent, but is not a CLAT admin
		frappe.set_user(verifier)
		self.assertTrue(frappe.has_permission("HD Ticket", "delete"))
		self.assertEqual(helpdesk.office_ticket_actions()["can"], {"bulk_edit": False, "delete": False})
		with self.assertRaises(frappe.PermissionError):
			helpdesk.office_delete_tickets([first])
		with self.assertRaises(frappe.PermissionError):
			helpdesk.office_update_tickets([first], "priority", "High")
		frappe.set_user(NO_ROLE_USER)
		with self.assertRaises(frappe.PermissionError):
			helpdesk.office_ticket_actions()

		frappe.set_user(admin)
		actions = helpdesk.office_ticket_actions()
		self.assertEqual(actions["can"], {"bulk_edit": True, "delete": True})
		self.assertEqual(
			[f["fieldname"] for f in actions["fields"]],
			["status", "priority", "agent_group", "custom_type_of_issue"],
		)
		# the page sends numbers or text; another team's ticket fails on its own
		res = helpdesk.office_update_tickets(
			json.dumps([int(first), str(second), int(other_team)]), "priority", "High"
		)
		self.assertEqual(res["done"], [str(first), str(second)])
		self.assertEqual([f["name"] for f in res["failed"]], [str(other_team)])
		self.assertEqual(frappe.db.get_value("HD Ticket", first, "priority"), "High")
		helpdesk.office_update_tickets([first], "custom_type_of_issue", "Documents")
		self.assertEqual(
			frappe.db.get_value("HD Ticket", first, "custom_type_of_issue"), "CLAT Admission-Documents"
		)
		# Helpdesk's rule stays: no closing without a reply
		res = helpdesk.office_update_tickets([first], "status", "Closed")
		self.assertEqual(res["done"], [])
		self.assertIn("Reply is mandatory", res["failed"][0]["error"])
		for field, value in (
			("raised_by", "x@example.com"),
			("priority", "Nope"),
			("agent_group", "_Test Other Team"),
		):
			with self.assertRaises(frappe.ValidationError, msg=field):
				helpdesk.office_update_tickets([first], field, value)

		res = helpdesk.office_delete_tickets([first, other_team])
		self.assertEqual(res["done"], [str(first)])
		self.assertFalse(frappe.db.exists("HD Ticket", first))
		self.assertTrue(frappe.db.exists("HD Ticket", other_team))
		self.assertTrue(frappe.db.exists("HD Ticket", second))
		# even Administrator deletes only CLAT tickets here
		frappe.set_user("Administrator")
		self.assertEqual(helpdesk.office_delete_tickets([not_clat])["done"], [])
		self.assertTrue(frappe.db.exists("HD Ticket", not_clat))

	def test_bulk_failure_after_a_commit_is_listed(self):
		"""A mail sent at once commits, which drops the savepoint: the failure is still reported."""
		from unittest.mock import patch

		from slcm.admission.clat.office import _each

		def fn(_name):
			raise frappe.ValidationError("Could not send")

		gone = frappe.db.OperationalError(1305, "SAVEPOINT clat_office_bulk does not exist")
		with patch.object(frappe.db, "rollback", side_effect=[gone, None]) as rollback:
			res = _each(["1"], fn)
		self.assertEqual(res, {"done": [], "failed": [{"name": "1", "error": "Could not send"}]})
		self.assertEqual(rollback.call_count, 2)

	def test_clat_admin_sees_every_clat_ticket(self):
		"""A CLAT Admin becomes a Helpdesk agent in the CLAT Admission Team: they see every CLAT ticket and
		its attachments (not another team's tickets), and assign tickets to agents, but are kept out of the
		team's auto-assignment: new tickets go to the agents on the team form."""
		from frappe.core.doctype.file.utils import find_file_by_url
		from frappe.desk.form.assign_to import add as assign

		from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import _user

		admin, agent = "clat-admin-helpdesk@example.com", "clat-helpdesk-agent@example.com"
		_drop_agents(admin, agent)  # Helpdesk commits mid-test: start without what an earlier run left
		self.addCleanup(_drop_agents, admin, agent)
		self.addCleanup(_drop_other_team_tickets)
		saved = {
			f: frappe.db.get_single_value("HD Settings", f)
			for f in ("restrict_tickets_by_agent_group", "do_not_restrict_tickets_without_an_agent_group")
		}
		self.addCleanup(lambda: [frappe.db.set_single_value("HD Settings", f, v) for f, v in saved.items()])
		frappe.db.set_single_value("HD Settings", "restrict_tickets_by_agent_group", 1)
		frappe.db.set_single_value("HD Settings", "do_not_restrict_tickets_without_an_agent_group", 0)
		_user(admin, "CLAT Admin")

		# a regular agent on the team (added on the HD Team form) is the one who gets tickets
		_user(agent, "Agent")
		frappe.get_doc(
			{"doctype": "HD Agent", "user": agent, "agent_name": "CLAT Agent", "is_active": 1}
		).insert(ignore_permissions=True)
		# the candidate's ticket goes to the BA LLB programme team: the agent works there
		team_name = frappe.db.get_value("CLAT Programme", self.round.clat_programme, "helpdesk_team")
		self.assertTrue(team_name)
		team = frappe.get_doc("HD Team", team_name)
		team.append("users", {"user": agent})
		team.save(ignore_permissions=True)

		frappe.set_user(admin)  # not an agent yet: no Helpdesk access at all
		self.assertFalse(frappe.has_permission("HD Ticket", "read"))
		frappe.set_user("Administrator")
		helpdesk.ensure_clat_admin_agent(admin)
		helpdesk.ensure_clat_admin_agent(admin)  # idempotent
		self.assertTrue(frappe.db.exists("HD Agent", admin))
		for name in helpdesk.clat_teams():  # every CLAT team, once
			self.assertEqual(frappe.db.count("HD Team Member", {"parent": name, "user": admin}), 1, name)
		rule = frappe.get_doc("Assignment Rule", frappe.db.get_value("HD Team", team_name, "assignment_rule"))
		rotation = [r.user for r in rule.users] + [r.user for r in rule.weighted_users]
		self.assertNotIn(admin, rotation)
		self.assertIn(agent, rotation)
		self.assertFalse(rule.disabled)

		a = make_candidate(self.round.name, admit="900000761")
		tok = _tok(a)
		frappe.set_user("Guest")
		ticket = helpdesk.create_ticket(
			tok,
			issue="Fee and Payment",
			subject="Receipt",
			description="Where is it?",
			files=[{"filename": "proof.pdf", "filedata": PDF}],
		)["ticket"]
		frappe.set_user("Administrator")
		self.assertNotIn(
			admin, frappe.parse_json(frappe.db.get_value("HD Ticket", ticket, "_assign") or "[]")
		)
		if not frappe.db.exists("HD Team", "_Test Other Team"):
			frappe.get_doc({"doctype": "HD Team", "team_name": "_Test Other Team"}).insert()
		other = frappe.get_doc(
			{
				"doctype": "HD Ticket",
				"subject": "Hostel question",
				"description": "Not CLAT",
				"raised_by": "someone-else@example.com",
				"agent_group": "_Test Other Team",
			}
		).insert(ignore_permissions=True)
		attachment = frappe.db.get_value(
			"File",
			{"attached_to_doctype": "Communication", "file_name": ["like", "%helpdesk_proof%"]},
			"file_url",
			order_by="creation desc",
		)

		frappe.set_user(admin)
		listed = frappe.get_list("HD Ticket", pluck="name")
		self.assertIn(ticket, listed)
		self.assertNotIn(other.name, listed)
		self.assertTrue(frappe.get_doc("HD Ticket", ticket).has_permission("read"))
		self.assertFalse(frappe.get_doc("HD Ticket", other.name).has_permission("read"))
		self.assertTrue(attachment and find_file_by_url(attachment))
		# the CLAT Admin hands the ticket to an agent
		frappe.db.delete("ToDo", {"reference_type": "HD Ticket", "reference_name": ticket})
		assign({"assign_to": [agent], "doctype": "HD Ticket", "name": ticket})
		self.assertTrue(
			frappe.db.exists(
				"ToDo",
				{
					"reference_type": "HD Ticket",
					"reference_name": ticket,
					"allocated_to": agent,
					"status": "Open",
				},
			)
		)

	def _raise(self, c) -> str:
		tok = _tok(c)
		frappe.set_user("Guest")
		try:
			return helpdesk.create_ticket(tok, issue="Other", subject="Question", description="Hello")[
				"ticket"
			]
		finally:
			frappe.set_user("Administrator")

	def _keep_programme_team(self, programme: str) -> None:
		"""Helpdesk commits mid-test: put back the programme's team and its enabled state."""
		team = frappe.db.get_value("CLAT Programme", programme, "helpdesk_team")
		disabled = frappe.db.get_value("HD Team", team, "disabled") if team else None

		def restore():
			frappe.db.set_value("CLAT Programme", programme, "helpdesk_team", team, update_modified=False)
			if team:
				frappe.db.set_value("HD Team", team, "disabled", disabled, update_modified=False)

		self.addCleanup(restore)

	def test_ticket_goes_to_the_programme_team(self):
		"""BA LLB and LLM candidates' tickets go to their programme's own team; a programme without a team,
		or with a disabled one, falls back to the CLAT Admission Team."""
		ug = make_candidate(self.round.name, admit="900000781")
		pg_round = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		pg = make_candidate(pg_round.name, admit="900000782")
		self.assertNotEqual(ug.clat_programme, pg.clat_programme)
		for c in (ug, pg):
			team = _programme_team(c)
			self.assertEqual(team, helpdesk.programme_team_name(c.clat_programme))
			self.assertNotEqual(team, helpdesk.TEAM)
			self.assertEqual(frappe.db.get_value("HD Ticket", self._raise(c), "agent_group"), team)

		self._keep_programme_team(ug.clat_programme)
		team = _programme_team(ug)
		frappe.db.set_value("HD Team", team, "disabled", 1)
		c = make_candidate(self.round.name, admit="900000783")
		self.assertEqual(frappe.db.get_value("HD Ticket", self._raise(c), "agent_group"), helpdesk.TEAM)
		frappe.db.set_value("HD Team", team, "disabled", 0)
		frappe.db.set_value("CLAT Programme", ug.clat_programme, "helpdesk_team", None)
		c = make_candidate(self.round.name, admit="900000784")
		self.assertEqual(frappe.db.get_value("HD Ticket", self._raise(c), "agent_group"), helpdesk.TEAM)

	def test_new_programme_gets_its_own_team(self):
		"""A new programme gets "CLAT <short name> Team" with the CLAT Admission Team's agents; a team the
		office picked is kept; setting up twice changes nothing."""
		from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import _user

		agent = "clat-programme-team-agent@example.com"
		_drop_agents(agent)
		self.addCleanup(_drop_agents, agent)
		_user(agent, "Agent")
		frappe.get_doc({"doctype": "HD Agent", "user": agent, "agent_name": "Agent", "is_active": 1}).insert(
			ignore_permissions=True
		)
		base = frappe.get_doc("HD Team", helpdesk.TEAM)
		base.append("users", {"user": agent})
		base.save(ignore_permissions=True)

		p = frappe.get_doc(
			{
				"doctype": "CLAT Programme",
				"short_name": "_Test CLAT Team Programme",
				"programme_name": "Test Programme",
				"programme_level": "UG",
			}
		).insert(ignore_permissions=True)
		name = "CLAT _Test CLAT Team Programme Team"
		self.assertEqual(frappe.db.get_value("CLAT Programme", p.name, "helpdesk_team"), name)
		self.assertIn(agent, [m.user for m in frappe.get_doc("HD Team", name).users])
		self.assertIn(name, helpdesk.clat_teams())

		self.assertEqual(helpdesk.ensure_programme_team(p.name), name)
		helpdesk.setup()
		self.assertEqual(frappe.db.count("HD Team", {"name": ["like", "CLAT _Test CLAT Team Programme%"]}), 1)

		frappe.db.set_value("CLAT Programme", p.name, "helpdesk_team", helpdesk.TEAM)
		self.assertEqual(helpdesk.ensure_programme_team(p.name), helpdesk.TEAM)  # the office's pick stays

	def test_user_without_clat_admin_is_not_made_agent(self):
		user = "clat-helpdesk-norole@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "No Role", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		helpdesk.ensure_clat_admin_agent(user)
		self.assertFalse(frappe.db.exists("HD Agent", user))
