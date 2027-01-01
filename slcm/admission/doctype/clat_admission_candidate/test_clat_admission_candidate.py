# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT counselling admission, end to end: import -> portal -> interview -> verification -> fee -> reporting -> student."""

import base64

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, getdate, now_datetime, today

from slcm.admission.clat import portal
from slcm.admission.clat.defaults import apply_defaults
from slcm.admission.clat.importer import _import_rows, map_header, parse_row
from slcm.admission.clat.payment import complete_from_gateway, payment_window
from slcm.admission.clat.permissions import VERIFIER_ROLE
from slcm.admission.clat.scheduler import handle_fee_default

CANDIDATE = "CLAT Admission Candidate"
# the tests build their own rounds/candidates and use an existing Programme; auto test records for the
# linked masters pull in ERPNext (Fiscal Year) and clash with this site's data
IGNORE_TEST_RECORD_DEPENDENCIES = [
	"CLAT Admission Round",
	"CLAT Programme",  # made by apply_defaults / the tests (BA LLB, LLM)
	"Programme",
	"Academic Year",
	"User",
	"SLCM Payment Request",
	"Student Master",
	"Payment Gateway",
	"Email Template",
	"Email Account",
]


def _pdf() -> str:
	import io

	from pypdf import PdfWriter

	w = PdfWriter()
	w.add_blank_page(width=200, height=200)
	buf = io.BytesIO()
	w.write(buf)
	return "data:application/pdf;base64," + base64.b64encode(buf.getvalue()).decode()


PDF = _pdf()


def _pdf_bytes(size: int = 200) -> bytes:
	"""A blank PDF; another size gives other bytes (Frappe reuses the file of identical content)."""
	import io

	from pypdf import PdfWriter

	w = PdfWriter()
	w.add_blank_page(width=size, height=size)
	buf = io.BytesIO()
	w.write(buf)
	return buf.getvalue()


TEST_FEES = [
	{
		"fee_category": "General",
		"admission_fee": 50000,
		"tuition_fee": 200000,
		"housing_fee": 60000,
		"refundable_deposit": 10000,
		"counselling_registration_fee": 30000,
		"confirmation_fee": 20000,
	},
	{
		"fee_category": "OBC/BC/EWS/PwD",
		"admission_fee": 50000,
		"tuition_fee": 200000,
		"housing_fee": 60000,
		"refundable_deposit": 10000,
		"counselling_registration_fee": 20000,
		"confirmation_fee": 20000,
	},
	{
		"fee_category": "SC/ST",
		"admission_fee": 50000,
		"tuition_fee": 200000,
		"housing_fee": 60000,
		"refundable_deposit": 5000,
		"counselling_registration_fee": 20000,
		"confirmation_fee": 20000,
	},
]


# the site's own programme fee structures, taken before a test first changes them: cleanup_test_data
# commits, so it puts these rows back instead of leaving the test fees on the site
_SITE_FEES = None


def _restore_site_fees():
	if _SITE_FEES is None:
		return
	frappe.db.delete("CLAT Round Fee", {"parenttype": "CLAT Programme"})
	for row in _SITE_FEES:
		frappe.get_doc({"doctype": "CLAT Round Fee", **row}).db_insert()
	for name in frappe.get_all("CLAT Programme", pluck="name"):
		frappe.clear_document_cache("CLAT Programme", name)


def programme_for_level(level: str = "UG") -> str:
	"""The default CLAT Programme of a level (BA LLB / LLM), made when missing."""
	from slcm.admission.clat import default_programme
	from slcm.admission.clat.defaults import apply_programme_defaults

	apply_programme_defaults()
	return default_programme(level)


def set_test_fees(level: str = "UG", rows: list | None = None):
	"""The fee structure of the level's CLAT Programme (rolled back with the test)."""
	global _SITE_FEES
	if _SITE_FEES is None:
		_SITE_FEES = frappe.get_all(
			"CLAT Round Fee",
			filters={"parenttype": "CLAT Programme", "parent": ["not like", "_Test CLAT%"]},
			fields=["*"],
		)
	programme = frappe.get_doc("CLAT Programme", programme_for_level(level))
	programme.set("fee_structure", [dict(r) for r in rows or TEST_FEES])
	programme.save(ignore_permissions=True)


def make_round(**kw):
	set_test_fees(kw.get("programme_level", "UG"))
	programme = frappe.db.get_value("Programme", {}, "name")
	doc = frappe.get_doc(
		{
			"doctype": "CLAT Admission Round",
			"round_title": kw.pop("round_title", "_Test CLAT 2027 UG First"),
			"clat_year": 2027,
			"allotment_list": "First",
			"programme_level": kw.pop("programme_level", "UG"),
			"programme": programme,
			"status": "Active",
			"list_published_on": add_to_date(now_datetime(), days=-1),
			"form_deadline": add_to_date(now_datetime(), days=1),
			"fee_opens_on": add_days(today(), -1),
			"fee_deadline": add_to_date(now_datetime(), days=10),
			"reporting_date": add_days(today(), 30),
			"class_xii_deadline": add_days(today(), 200),
			"interview_slots": [
				{
					"slot_date": add_days(today(), 1),
					"from_time": "11:00:00",
					"to_time": "12:00:00",
					"capacity": 1,
					"meeting_link": "https://teams.microsoft.com/l/test",
					"meeting_id": "123",
					"passcode": "abc",
				},
				{
					"slot_date": add_days(today(), 1),
					"from_time": "14:00:00",
					"to_time": "15:00:00",
					"capacity": 1,
					"meeting_link": "https://teams.microsoft.com/l/test2",
					"meeting_id": "456",
					"passcode": "def",
				},
			],
			**kw,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


def make_candidate(round_name, admit="900000001", rank=10, **kw):
	doc = frappe.get_doc(
		{
			"doctype": CANDIDATE,
			"admission_round": round_name,
			"admit_card_number": admit,
			"candidate_name": kw.pop("candidate_name", "Test Candidate " + admit),
			"email": f"clat{admit}@example.com",
			"clat_rank": rank,
			"category": kw.pop("category", "General"),
			"allotted_category": kw.pop("allotted_category", "General"),
			**kw,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


PORTAL_PWD = "Clat2027pass"


def _tok(cand):
	"""A logged-in portal session for this candidate (password set the way first login sets it)."""
	portal._set_password(cand.admit_card_number, PORTAL_PWD)
	return portal._start_session(cand.name)["token"]


def _mailed_link_token(cand_name):
	"""The token of the last set-password / reset link mailed to the candidate (?reset=<token>)."""
	import email
	import re

	msg = frappe.get_all(
		"Email Queue",
		filters={"reference_doctype": CANDIDATE, "reference_name": cand_name},
		fields=["message"],
		order_by="creation desc",
		limit=1,
	)[0].message
	body = "".join(
		part.get_payload(decode=True).decode()
		for part in email.message_from_string(msg).walk()
		if part.get_content_type() == "text/html"
	)
	return re.search(r"reset=([A-Za-z0-9_-]{30,64})", body).group(1)


def _link_mails(cand_name):
	return frappe.db.count("Email Queue", {"reference_doctype": CANDIDATE, "reference_name": cand_name})


def full_form(**overrides) -> dict:
	"""A complete, valid UG application form (the answers fill_and_submit gives)."""
	return {
		"gender": "Female",
		"date_of_birth": "2008-01-01",
		"dob_on_class_x_marksheet": "Yes",
		"mobile": "9999999999",
		"nationality": "Indian",
		"id_proof_type": "Aadhaar Card",
		"id_proof_number": "2345 6789 0123",
		"address": "Street 1",
		"city": "Pune",
		"state": "Maharashtra",
		"pincode": "411001",
		"is_bengaluru_resident": "No",
		"hostel_required": "Yes",
		"father_name": "Father",
		"father_mobile": "9888888888",
		"father_email": "father@example.com",
		"mother_name": "Mother",
		"mother_mobile": "9777777777",
		"mother_email": "mother@example.com",
		"class_x_board": "CBSE",
		"class_x_year": 2023,
		"class_xii_status": "Passed",
		"class_xii_board": "CBSE",
		"class_xii_year": 2025,
		"decl_information_accurate": 1,
		"decl_share_information": 1,
		"decl_receive_communications": 1,
		"decl_withdrawal_conditions": 1,
		**overrides,
	}


def fill_and_submit(cand):
	form = full_form()
	portal.save_form(_tok(cand), form, 0)
	cand.reload()
	for d in cand.documents:
		if d.is_mandatory:
			portal.upload_document(_tok(cand), d.document_type, "doc.pdf", PDF)
	return portal.save_form(_tok(cand), {}, 1)


def cleanup_test_data():
	cands = frappe.get_all(CANDIDATE, {"admission_round": ["like", "_Test CLAT%"]}, pluck="name")
	# Only with test candidates: an "in" filter on [""] would match every Student Master, mail,
	# Communication and unattached File (folders included) of the site that has the field empty.
	if cands:
		_cleanup_candidates(cands)
	for n in frappe.get_all("CLAT Admission Round", {"name": ["like", "_Test CLAT%"]}, pluck="name"):
		frappe.delete_doc("CLAT Admission Round", n, force=1, ignore_permissions=True)
	for n in frappe.get_all("CLAT Programme", {"name": ["like", "_Test CLAT%"]}, pluck="name"):
		frappe.delete_doc("CLAT Programme", n, force=1, ignore_permissions=True)
	# the Helpdesk team a test programme got on insert ("CLAT _Test CLAT ... Team")
	if frappe.db.exists("DocType", "HD Team"):
		for n in frappe.get_all("HD Team", {"name": ["like", "CLAT _Test CLAT%"]}, pluck="name"):
			frappe.delete_doc("HD Team", n, force=1, ignore_permissions=True)
	for n in frappe.get_all("Email Template", {"name": ["like", "_Test CLAT%"]}, pluck="name"):
		frappe.delete_doc("Email Template", n, force=1, ignore_permissions=True)
	_restore_site_fees()
	frappe.db.commit()  # nosemgrep: frappe-manual-commit -- test cleanup of rows another hook already committed


def _cleanup_candidates(cands: list[str]):
	for sm in frappe.get_all("Student Master", {"application_number": ["in", cands]}, pluck="name"):
		frappe.delete_doc("Student Master", sm, force=1, ignore_permissions=True)
	# submitted test payment requests: plain row delete (they never reached a gateway)
	frappe.db.delete(
		"SLCM Payment Request", {"reference_doctype": CANDIDATE, "reference_name": ["in", cands]}
	)
	frappe.db.delete("CLAT Offline Payment", {"candidate": ["in", cands]})
	frappe.db.delete("CLAT Portal Session", {"candidate": ["in", cands]})
	requests = frappe.get_all("CLAT Field Change Request", {"candidate": ["in", cands]}, pluck="name")
	for n in (
		frappe.get_all(
			"Email Queue",
			{"reference_doctype": "CLAT Field Change Request", "reference_name": ["in", requests]},
			pluck="name",
		)
		if requests
		else []
	):
		frappe.delete_doc("Email Queue", n, force=1, ignore_permissions=True, delete_permanently=True)
	frappe.db.delete("CLAT Field Change Request", {"candidate": ["in", cands]})
	for table, field in (
		("Email Queue", "reference_name"),
		("Communication", "reference_name"),
	):
		for n in frappe.get_all(table, {field: ["in", cands]}, pluck="name"):
			frappe.delete_doc(table, n, force=1, ignore_permissions=True, delete_permanently=True)
	# candidates before their files: document files are protected while the candidate exists
	for n in cands:
		frappe.delete_doc(CANDIDATE, n, force=1, ignore_permissions=True)
	for n in frappe.get_all(
		"File", {"attached_to_doctype": CANDIDATE, "attached_to_name": ["in", cands]}, pluck="name"
	):
		frappe.delete_doc("File", n, force=1, ignore_permissions=True, delete_permanently=True)


def _set_field_change_approvers(users):
	s = frappe.get_single("CLAT Admission Settings")
	s.set("field_change_approvers", [{"user": u} for u in users])
	s.save()


REVIEWER = "clat-reviewer@example.com"


def _user(email, *roles, first_name=None):
	"""A test user with (at least) these roles; an existing one gets the roles it lacks."""
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": first_name or email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
	elif missing := set(roles) - set(frappe.get_roles(email)):
		u = frappe.get_doc("User", email)
		u.flags.ignore_permissions = True
		u.add_roles(*missing)
	return email


def set_team(round_doc, field, users):
	"""A round's verifier team (Round → Verifiers tab)."""
	round_doc.reload()
	round_doc.set(field, [{"user": u.get("user") if isinstance(u, dict) else u} for u in users])
	round_doc.save()


def approve_corrections(cand, **kw):
	"""The second check, as a CLAT Correction Reviewer: approve every document in the request."""
	user = frappe.session.user
	frappe.set_user(_user(REVIEWER, "CLAT Correction Reviewer"))
	try:
		doc = frappe.get_doc(CANDIDATE, cand.name)
		doc.review_corrections(
			[{"row": d.name, "decision": "Approved"} for d in doc.rows_for_correction()], **kw
		)
	finally:
		frappe.set_user(user)
	cand.reload()


def _drop_agents(*users: str) -> None:
	"""Undo test agents completely: CLAT teams membership (through the team, so its assignment rule
	follows), the rule's last user, HD Agent, assignments and the user (Helpdesk commits during the tests)."""
	from slcm.admission.clat.helpdesk import clat_teams

	frappe.set_user("Administrator")
	if not frappe.db.exists("DocType", "HD Team"):
		return
	for name in clat_teams():  # the CLAT Admission Team and the programmes' teams
		team = frappe.get_doc("HD Team", name)
		if any(m.user in users for m in team.users):
			team.users = [m for m in team.users if m.user not in users]
			team.save(ignore_permissions=True)
		rule = frappe.db.get_value("HD Team", name, "assignment_rule")
		if rule and frappe.db.get_value("Assignment Rule", rule, "last_user") in users:
			frappe.db.set_value("Assignment Rule", rule, "last_user", None, update_modified=False)
	for user in users:
		if frappe.db.exists("HD Agent", user):
			frappe.delete_doc("HD Agent", user, force=1, ignore_permissions=True)
		frappe.db.delete("ToDo", {"allocated_to": user})
		if frappe.db.exists("User", user):
			frappe.delete_doc("User", user, force=1, ignore_permissions=True)


class TestCLATAdmission(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._started = frappe.utils.now_datetime()
		apply_defaults()
		# settings the tests change; a Student Master hook commits mid-run, so put them back at the end
		cls._saved_settings = {
			f: frappe.db.get_single_value("CLAT Admission Settings", f)
			for f in (
				"office_notification_emails",
				"auto_send_mails",
				"allow_edit_after_submit",
				"auto_cancel_on_fee_default",
			)
		}
		if not frappe.db.get_value("Programme", {}, "name"):
			raise cls.skipTest(cls, "needs at least one Programme")

	@classmethod
	def tearDownClass(cls):
		# Student Master's own fee hook commits mid-test (_rebuild_fee_invoices), so remove what the tests made
		frappe.set_user("Administrator")
		for f, v in cls._saved_settings.items():
			frappe.db.set_single_value("CLAT Admission Settings", f, v)
		cleanup_test_data()
		# test fee structure edits: their log entries (Versions, recalculation notes) get committed by the
		# hook above, and the recalculation jobs run on cleanup_test_data's commit: remove them after it
		since = {"creation": [">=", cls._started]}
		frappe.db.delete("Comment", {"reference_doctype": "CLAT Programme", "comment_type": "Info", **since})
		frappe.db.delete("Version", {"ref_doctype": "CLAT Programme", **since})
		frappe.db.commit()  # nosemgrep: frappe-manual-commit -- test cleanup of rows the jobs above committed
		# CLAT Admin test users become Helpdesk agents (User hook, background job): remove them
		_drop_agents(*frappe.get_all("User", {"name": ["like", "clat-admin-%@example.com"]}, pluck="name"))
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("CLAT Admission Settings", "auto_send_mails", 1)
		# office notifications in tests never go to a real inbox
		frappe.db.set_single_value(
			"CLAT Admission Settings", "office_notification_emails", "clat-office@example.com"
		)
		self.round = make_round(round_title=f"_Test CLAT {self._testMethodName}")

	def tearDown(self):
		frappe.set_user("Administrator")

	# ------------------------------------------------------------------ import
	def test_import_maps_master_sheet_headers(self):
		rows = [
			[
				"Sl No",
				"Admit Card Number",
				"Application No",
				"NAME",
				"Gender",
				"Mobile",
				"Mobile Number",
				"Email Id",
				"Counselling Fee Paid",
				"Rank",
				"Category",
				"Alloted Category",
				"Horizontal Category",
				"candidate Status",
			],
			[
				1,
				124511011.0,
				"U250002827",
				"Asha Rao",
				"Female",
				"XXXX",
				9625112859.0,
				"ASHA@EXAMPLE.COM",
				20000,
				5,
				"OBC",
				"OBC",
				"PWD*",
				"Freeze",
			],
			[
				2,
				124511012.0,
				"U250002828",
				"Ravi K",
				"Male",
				"XXXX",
				9625112860.0,
				"ravi@example.com",
				30000,
				7,
				"General",
				"General",
				"GC-KA*",
				"",
			],
		]
		header, colmap = map_header(rows)
		parsed = [(i + 2, parse_row(r, colmap)) for i, r in enumerate(rows[header + 1 :])]
		self.assertEqual(parsed[0][1]["admit_card_number"], "124511011")
		self.assertEqual(parsed[0][1]["mobile"], "9625112859")  # 'Mobile Number', not the masked 'Mobile'
		result = _import_rows(self.round.name, parsed)
		self.assertEqual(result["created"], 2, result)

		asha = frappe.get_doc(
			CANDIDATE, {"admission_round": self.round.name, "admit_card_number": "124511011"}
		)
		self.assertEqual(asha.email, "asha@example.com")
		self.assertEqual(asha.status, "Allotted")
		self.assertTrue(asha.is_pwd)
		self.assertEqual(asha.consortium_status, "Freeze")
		docs = {d.document_type for d in asha.documents}
		self.assertIn("Caste Certificate (SC / ST / OBC-NCL)", docs)
		self.assertIn("Disability Certificate / UDID Card", docs)
		self.assertNotIn("EWS Certificate", docs)
		self.assertNotIn("LLB Undertaking", docs)  # PG only
		ravi = frappe.get_doc(
			CANDIDATE, {"admission_round": self.round.name, "admit_card_number": "124511012"}
		)
		self.assertTrue(ravi.is_karnataka_student)

		# re-import updates, never duplicates or resets the stage
		asha.db_set("status", "Form Sent")
		parsed[0][1]["clat_rank"] = 4
		result = _import_rows(self.round.name, parsed[:1])
		self.assertEqual(result["updated"], 1)
		asha.reload()
		self.assertEqual((asha.clat_rank, asha.status), (4, "Form Sent"))

	def test_import_combined_horizontal_and_vertical_codes(self):
		"""A combined seat keeps every part, whichever column the Consortium put each code in."""
		caste, ews = "Caste Certificate (SC / ST / OBC-NCL)", "EWS Certificate"
		ka, pwd = "Karnataka Study Certificate", "Disability Certificate / UDID Card"
		cases = [
			# own category, Alloted Category, Horizontal Category -> seat, certificates asked
			("OBC", "PWD-SC-KA", "", "PWD-SC-Karnataka", {caste, ka, pwd}),  # all in the allotted column
			("General", "OBC-KA", "", "OBC-Karnataka", {caste, ka}),
			("General", "GC-W", "", "General-Women", set()),
			("SC", "SC", "PWD*-SC-KA", "PWD-SC-Karnataka", {caste, ka, pwd}),  # all in the horizontal column
			("General", "PWD-GC", "KA", "PWD-General-Karnataka", {ka, pwd}),  # split over both
			("General", "EWS-PWD", "PWD*", "PWD-EWS", {ews, pwd}),  # the same code in both: once
			("ST", "ST", "W", "ST-Women", {caste}),
			("General", "KA-Students", "GC-KA*", "General-Karnataka", {ka}),
			("OBC-NCL", "OBC (NCL)", "", "OBC", {caste}),
		]
		rows = [
			["Admit Card Number", "Name", "Email Id", "Category", "Alloted Category", "Horizontal Category"]
		]
		rows += [
			[f"90000030{i}", f"Seat {i}", f"seat{i}@example.com", own, allotted, code]
			for i, (own, allotted, code, _label, _docs) in enumerate(cases)
		]
		header, colmap = map_header(rows)
		parsed = [(i + 2, parse_row(r, colmap)) for i, r in enumerate(rows[header + 1 :])]
		result = _import_rows(self.round.name, parsed)
		self.assertEqual((result["created"], result["errors"], result["warnings"]), (len(cases), [], []))
		for i, (own, allotted, code, label, expected) in enumerate(cases):
			c = frappe.get_doc(
				CANDIDATE, {"admission_round": self.round.name, "admit_card_number": f"90000030{i}"}
			)
			asked = {d.document_type for d in c.documents if d.is_mandatory} & {caste, ews, ka, pwd}
			self.assertEqual((c.seat_reservation, asked), (label, expected), f"{own}/{allotted}/{code}")

		# re-importing the same list changes nothing (the merged horizontal code is not doubled)
		before = frappe.get_all(
			CANDIDATE, {"admission_round": self.round.name}, ["name", "horizontal_category"], order_by="name"
		)
		self.assertEqual(_import_rows(self.round.name, parsed)["updated"], len(cases))
		after = frappe.get_all(
			CANDIDATE, {"admission_round": self.round.name}, ["name", "horizontal_category"], order_by="name"
		)
		self.assertEqual(before, after)

		# the two columns naming different categories: imported on the Alloted Category, and flagged
		rows = [rows[0], ["900000399", "Mismatch", "mm@example.com", "SC", "General", "SC-KA"]]
		header, colmap = map_header(rows)
		result = _import_rows(self.round.name, [(2, parse_row(rows[1], colmap))])
		self.assertEqual((result["created"], len(result["warnings"])), (1, 1))
		self.assertIn("General", result["warnings"][0]["warning"])
		c = frappe.get_doc(CANDIDATE, {"admission_round": self.round.name, "admit_card_number": "900000399"})
		self.assertEqual(c.seat_reservation, "General-Karnataka")

	def test_import_real_xlsx_file(self):
		from frappe.utils.file_manager import save_file

		from slcm.admission.clat.export import office_xlsx
		from slcm.admission.clat.importer import TEMPLATE_HEADERS, TEMPLATE_ROWS

		f = save_file(
			"allotment.xlsx",
			office_xlsx([TEMPLATE_HEADERS, *TEMPLATE_ROWS]),
			"CLAT Admission Round",
			self.round.name,
			is_private=1,
		)
		res = self.round.import_allotment(f.file_url)
		self.assertEqual((res["created"], res["errors"]), (3, []))

		# the candidate list's "Import Allotment List" takes the round by name
		from slcm.admission.doctype.clat_admission_round.clat_admission_round import import_allotment_list

		res = import_allotment_list(self.round.name, f.file_url)
		self.assertEqual((res["created"], res["updated"]), (0, 3))
		with self.assertRaises(frappe.ValidationError):
			import_allotment_list("No Such Round", f.file_url)

	def test_duplicate_admit_card_in_round_rejected(self):
		make_candidate(self.round.name, "900000010")
		with self.assertRaises(frappe.ValidationError):
			make_candidate(self.round.name, "900000010")

	# ------------------------------------------------------------------ fee calculation
	def test_fee_groups_and_net(self):
		# opted for University accommodation: the round's Total, Housing Fee included
		gen = make_candidate(self.round.name, "900000020", hostel_required="Yes")
		self.assertEqual(gen.fee_category_group, "General")
		self.assertEqual(gen.housing_fee, 60000)
		self.assertEqual(gen.total_fee, 320000)
		self.assertEqual(gen.net_fee_payable, 320000 - 30000 - 20000)
		sc = make_candidate(
			self.round.name,
			"900000021",
			category="SC",
			allotted_category="SC",
			counselling_fee_paid=20000,
			hostel_required="Yes",
		)
		self.assertEqual(sc.fee_category_group, "SC/ST")
		self.assertEqual(sc.net_fee_payable, 315000 - 20000 - 20000)
		# not opted (or not answered yet): no Housing Fee
		gen.hostel_required = "No"
		gen.save(ignore_permissions=True)
		self.assertEqual((gen.housing_fee, gen.total_fee), (0, 320000 - 60000))
		# Bengaluru residents cannot opt in
		blr = make_candidate(self.round.name, "900000023", hostel_required="Yes", is_bengaluru_resident="Yes")
		self.assertEqual((blr.hostel_required, blr.housing_fee, blr.total_fee), ("No", 0, 320000 - 60000))
		# Class XII defaults to Passed, so its marksheet is a mandatory document
		self.assertEqual(blr.class_xii_status, "Passed")
		self.assertIn("Class XII Marksheet", [d.document_type for d in blr.documents if d.is_mandatory])
		pwd = make_candidate(self.round.name, "900000022", horizontal_category="PWD*")
		self.assertEqual(pwd.fee_category_group, "OBC/BC/EWS/PwD")

	def test_counselling_deduction_follows_fee_category_group(self):
		"""2026-12-29: the Counselling Registration Fee taken off is the fee structure row's, not the
		Consortium list's Counselling Fee Paid (an SC/ST candidate imported with the General 30,000)."""
		sc = make_candidate(
			self.round.name, "900000029", category="ST", allotted_category="ST", counselling_fee_paid=30000
		)
		self.assertEqual(sc.fee_category_group, "SC/ST")
		self.assertEqual(sc.less_counselling_fee, 20000)
		self.assertEqual(sc.net_fee_payable, (315000 - 60000) - 20000 - 20000)
		# the category changes in the office: the deduction follows the new group on save
		sc.category = sc.allotted_category = "General"
		sc.save(ignore_permissions=True)
		self.assertEqual((sc.fee_category_group, sc.less_counselling_fee), ("General", 30000))
		self.assertEqual(sc.net_fee_payable, (320000 - 60000) - 30000 - 20000)

	def test_fee_comes_from_settings_fee_structure(self):
		"""Rounds carry no fee table: every round of a programme uses the Settings fee structure."""
		self.assertFalse(frappe.get_meta("CLAT Admission Round").has_field("fees"))
		second = make_round(round_title=f"_Test CLAT {self._testMethodName} 2")
		a = make_candidate(self.round.name, "900000024")
		b = make_candidate(second.name, "900000025")
		self.assertEqual(a.net_fee_payable, b.net_fee_payable)
		self.assertEqual(a.total_fee, 320000 - 60000)  # not opted for housing
		# the LLM structure is separate: a PG candidate uses its own rows
		pg_round = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		set_test_fees("PG", [{**r, "tuition_fee": 100000} for r in TEST_FEES])
		pg = make_candidate(pg_round.name, "900000026")
		a.reload()
		self.assertEqual(a.tuition_fee, 200000)  # BA LLB untouched
		self.assertEqual(pg.total_fee, 50000 + 100000 + 10000)
		# a programme with no row for the candidate's group: fee stays empty, sending the link fails
		set_test_fees("UG", [r for r in TEST_FEES if r["fee_category"] != "SC/ST"])
		sc = make_candidate(self.round.name, "900000027", category="SC", allotted_category="SC")
		self.assertEqual(sc.net_fee_payable, 0)
		with self.assertRaisesRegex(frappe.ValidationError, "Fee Structure"):
			sc.compute_fee()

	def test_programme_fee_structure_totals_and_duplicates(self):
		programme = frappe.get_doc("CLAT Programme", self.round.clat_programme)
		row = programme.fee_structure[0]
		self.assertEqual((row.total_fee, row.net_payable), (320000, 320000 - 30000 - 20000))
		programme.append("fee_structure", {"fee_category": row.fee_category})
		with self.assertRaisesRegex(frappe.ValidationError, "appears twice"):
			programme.save(ignore_permissions=True)

	def test_programme_fee_change_refreshes_unpaid_candidates(self):
		from slcm.admission.doctype.clat_programme.clat_programme import (
			fee_fingerprint,
			refresh_candidate_fees,
		)

		cand = make_candidate(self.round.name, "900000028")
		ug, pg = programme_for_level("UG"), programme_for_level("PG")
		set_test_fees("PG")
		before_ug, before_pg = frappe.get_doc("CLAT Programme", ug), frappe.get_doc("CLAT Programme", pg)
		set_test_fees("UG", [{**r, "tuition_fee": 250000} for r in TEST_FEES])
		self.assertNotEqual(fee_fingerprint(before_ug), fee_fingerprint(frappe.get_doc("CLAT Programme", ug)))
		self.assertEqual(fee_fingerprint(before_pg), fee_fingerprint(frappe.get_doc("CLAT Programme", pg)))
		refresh_candidate_fees(ug)
		cand.reload()
		self.assertEqual(cand.tuition_fee, 250000)
		self.assertEqual(cand.total_fee, 320000 - 60000 + 50000)

	def test_fee_structure_log(self):
		"""2026-12-29: every saved Fee Structure change is in the programme's log (who, when, old -> new),
		with the candidate recalculation that followed; only users who read the programme see it."""
		from slcm.admission.doctype.clat_programme.clat_programme import (
			get_fee_structure_log,
			refresh_candidate_fees,
		)

		ug = programme_for_level("UG")
		programme = frappe.get_doc("CLAT Programme", ug)
		sc = next(r for r in programme.fee_structure if r.fee_category == "SC/ST")
		# one amount changed in a row
		sc.refundable_deposit = 7000
		programme.save(ignore_permissions=True, ignore_version=False)  # tests skip Versions by default

		def last_edit():
			# the recalculation job runs at once in tests, so its note can sit above the edit
			return next(e for e in get_fee_structure_log(ug) if e["kind"] == "edit")

		top = last_edit()
		self.assertEqual((top["kind"], top["user"]), ("edit", "Administrator"))
		self.assertEqual([(r["action"], r["label"]) for r in top["rows"]], [("changed", "SC/ST")])
		changes = {c["field"]: (c["old"], c["new"]) for c in top["rows"][0]["changes"]}
		self.assertEqual(changes["refundable_deposit"], (5000, 7000))
		self.assertNotIn("total_fee", changes)  # calculated columns are left out: the log stays short
		self.assertNotIn("idx", changes)
		label = next(c["label"] for c in top["rows"][0]["changes"] if c["field"] == "refundable_deposit")
		self.assertEqual(label, "Student Refundable Deposit")
		# a row added, then removed
		programme.reload()
		programme.append(
			"fee_structure", {"fee_category": "SC/ST", "allotted_category": "KA-Students", "tuition_fee": 1}
		)
		programme.save(ignore_permissions=True, ignore_version=False)  # tests skip Versions by default
		self.assertEqual(
			[(r["action"], r["label"]) for r in last_edit()["rows"]],
			[("added", "SC/ST on a KA-Students seat")],
		)
		programme.reload()
		programme.fee_structure = [r for r in programme.fee_structure if r.allotted_category != "KA-Students"]
		programme.save(ignore_permissions=True, ignore_version=False)  # tests skip Versions by default
		self.assertEqual(last_edit()["rows"][0]["action"], "removed")
		# the whole table replaced (rows removed and added again): same category rows show as changed
		programme.reload()
		programme.set(
			"fee_structure",
			[{**r, "tuition_fee": 210000} if r["fee_category"] == "General" else r for r in TEST_FEES],
		)
		programme.save(ignore_permissions=True, ignore_version=False)
		rows = last_edit()["rows"]
		self.assertIn("General", [r["label"] for r in rows if r["action"] == "changed"])
		self.assertNotIn("added", {r["action"] for r in rows})
		# a save that changes no fee adds no entry
		before = last_edit()["at"]
		programme = frappe.get_doc("CLAT Programme", ug)
		programme.save(ignore_permissions=True, ignore_version=False)  # tests skip Versions by default
		self.assertEqual(last_edit()["at"], before)
		# the recalculation job's outcome
		make_candidate(self.round.name, "900000031")
		refresh_candidate_fees(ug)
		top = get_fee_structure_log(ug)[0]
		self.assertEqual(top["kind"], "recalc")
		self.assertIn("recalculated for", top["text"])
		# no read access to CLAT Programme: refused
		frappe.set_user(_user("clat-nobody@example.com"))
		try:
			with self.assertRaises(frappe.PermissionError):
				get_fee_structure_log(ug)
		finally:
			frappe.set_user("Administrator")

	def test_new_programme_needs_no_code_change(self):
		"""A third programme is a CLAT Programme record: its rounds use its level, fees, mails and name."""
		from slcm.admission.clat import mailer
		from slcm.admission.clat.verifiers import get_verifier_board

		form_tpl = frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": "_Test CLAT New Programme Form",
				"subject": "Allotment to {{ programme_name }}",
				"use_html": 1,
				"response_html": "<p>Dear {{ doc.candidate_name }}, {{ programme_name }}: {{ fee_details_url }} / {{ financial_aid_form_url }}</p>",
			}
		).insert(ignore_permissions=True)
		programme = frappe.get_doc(
			{
				"doctype": "CLAT Programme",
				"short_name": "_Test CLAT BBA LLB",
				"programme_name": "B.B.A., LL.B. (Hons.)",
				"programme_level": "UG",
				"fee_details_url": "https://example.com/bba-fees",
				"tpl_form": form_tpl.name,
				"fee_structure": [{**r, "tuition_fee": 111000} for r in TEST_FEES],
			}
		).insert(ignore_permissions=True)
		rnd = make_round(round_title=f"_Test CLAT {self._testMethodName} BBA", clat_programme=programme.name)
		self.assertEqual(rnd.programme_level, "UG")  # from the programme
		cand = make_candidate(rnd.name, "900000029")
		self.assertEqual(cand.clat_programme, programme.name)
		self.assertEqual(cand.tuition_fee, 111000)  # its own fee structure, not BA LLB's
		self.assertEqual(cand.total_fee, 50000 + 111000 + 10000)  # housing not opted

		subject, body = mailer.render_mail(cand, "form")
		self.assertEqual(subject, "Allotment to B.B.A., LL.B. (Hons.)")
		self.assertIn("https://example.com/bba-fees", body)
		# no form URL of its own: the one in Settings
		aid = frappe.db.get_single_value("CLAT Admission Settings", "financial_aid_form_url") or ""
		self.assertIn(f"/ {aid}</p>", body)
		# a per-programme mail it has no template for says which programme to fix
		with self.assertRaisesRegex(frappe.ValidationError, programme.name):
			mailer.render_mail(cand, "acceptance")
		self.assertEqual(get_verifier_board(rnd.name)["programme"], programme.name)

		# the level follows the programme
		programme.reload()
		programme.programme_level = "PG"
		programme.save(ignore_permissions=True)
		from slcm.admission.doctype.clat_programme.clat_programme import sync_programme_level

		sync_programme_level(programme.name)
		self.assertEqual(frappe.db.get_value("CLAT Admission Round", rnd.name, "programme_level"), "PG")
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "programme_level"), "PG")

		# a disabled programme takes no new round; its existing rounds keep working
		programme.reload()
		programme.enabled = 0
		programme.save(ignore_permissions=True)
		with self.assertRaisesRegex(frappe.ValidationError, "disabled"):
			make_round(round_title=f"_Test CLAT {self._testMethodName} BBA 2", clat_programme=programme.name)
		rnd.reload()
		rnd.save(ignore_permissions=True)

	def test_round_with_only_a_level_gets_that_levels_programme(self):
		from slcm.admission.clat import default_programme

		pg = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		self.assertEqual(pg.clat_programme, default_programme("PG"))
		self.assertEqual(self.round.clat_programme, default_programme("UG"))

	# ------------------------------------------------------------------ portal
	def test_portal_rejects_bad_token(self):
		frappe.set_user("Guest")
		for bad in ("", "short", "x" * 40, "../../etc/passwd" + "a" * 30):
			with self.assertRaises(frappe.PermissionError):
				portal.get_portal_data(bad)

	def test_portal_first_login_then_login(self):
		"""First visit: no date of birth; a set-password link goes to the registered email."""
		cand = make_candidate(self.round.name, "900000101", date_of_birth="2008-01-01")
		# lockout counters and the mail gap outlive a run (kept through clear-cache): start clean
		for admit in ("900000101", "900000999", "900000997"):
			frappe.cache.delete_value(portal._fail_key(admit))
			frappe.cache.delete_value(f"clat_portal_first_link:{admit}")
		self.assertFalse(hasattr(portal, "first_login"))  # the date-of-birth login is gone
		frappe.set_user("Guest")
		# step 1: a new admit card and an unknown one get the same answer
		self.assertEqual(portal.check_admit_card("900000101"), {"next": "first"})
		self.assertEqual(portal.check_admit_card("900000997"), {"next": "first"})
		# step 2: the same reply for both; only the real candidate gets a mail, and one per gap
		before = _link_mails(cand.name)
		reply = portal.request_first_login_link("900000101")
		self.assertEqual(reply, portal.request_first_login_link("900000997"))
		self.assertEqual(_link_mails(cand.name), before + 1)
		portal.request_first_login_link("900000101")  # asked again at once: no second mail
		self.assertEqual(_link_mails(cand.name), before + 1)
		token = _mailed_link_token(cand.name)
		with self.assertRaises(frappe.ValidationError):
			portal.reset_password(token, "short")  # weak password; the link still works after
		tok = portal.reset_password(token, "Abcd1234x")["token"]
		with self.assertRaises(frappe.AuthenticationError):
			portal.reset_password(token, "Again1234x")  # one use only
		self.assertEqual(portal.check_admit_card("900000101"), {"next": "password"})
		self.assertEqual(portal.get_portal_data(tok)["profile"]["admit_card_number"], "900000101")
		# a password is set: no more set-password mails (Forgot password is the way)
		frappe.cache.delete_value("clat_portal_first_link:900000101")
		self.assertEqual(portal.request_first_login_link("900000101"), reply)
		self.assertEqual(_link_mails(cand.name), before + 1)
		# a wrong password and an unknown admit card give the same answer
		msgs = []
		for admit, pwd in (("900000101", "Wrong1234x"), ("900000999", "Abcd1234x")):
			with self.assertRaises(frappe.AuthenticationError) as e:
				portal.login(admit, pwd)
			msgs.append(str(e.exception))
		self.assertEqual(msgs[0], msgs[1])
		tok2 = portal.login("900000101", "Abcd1234x")["token"]
		self.assertTrue(portal.get_portal_data(tok2))
		portal.logout(tok2)
		with self.assertRaises(frappe.PermissionError):
			portal.get_portal_data(tok2)
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.get_value(CANDIDATE, cand.name, "portal_last_login"))
		# a staff save of a form opened before the password was set must not wipe it
		stale = frappe.get_doc(CANDIDATE, cand.name)
		stale.portal_password_set_on = None
		stale.save(ignore_permissions=True)
		self.assertTrue(frappe.db.get_value(CANDIDATE, cand.name, "portal_password_set_on"))

	def test_portal_class_xii_answer_sets_mandatory_document(self):
		cand = make_candidate(self.round.name, "900000105")
		cand.send_form()
		frappe.set_user("Guest")
		tok = _tok(cand)

		def mandatory(data):
			return {d["document_type"] for d in data["documents"] if d["is_mandatory"]}

		undertaking = "Class XII Declaration and Signed Undertaking (Annexure-I)"
		data = portal.get_portal_data(tok)
		self.assertEqual(data["candidate"]["class_xii_status"], "Passed")  # the default
		self.assertIn("Class XII Marksheet", mandatory(data))
		data = portal.save_form(tok, {"class_xii_status": "Appearing (Declaration)"}, 0)
		self.assertIn(undertaking, mandatory(data))
		self.assertNotIn("Class XII Marksheet", mandatory(data))
		data = portal.save_form(tok, {"class_xii_status": "Passed"}, 0)
		self.assertIn("Class XII Marksheet", mandatory(data))
		self.assertNotIn(undertaking, mandatory(data))

	def test_birth_certificate_when_dob_not_on_class_x_marksheet(self):
		"""2026-12-21: some state boards leave the date of birth off the Class X marks card. Every
		candidate answers "Is your date of birth mentioned on your Class X marks card?" before submitting;
		No makes the Birth Certificate mandatory (right after the Class X Marksheet), Yes drops it.
		The patch adds the row to existing settings once."""
		from slcm.patches.v2_0 import clat_birth_certificate as patch

		row = patch.ROW
		settings = frappe.get_single("CLAT Admission Settings")
		settings.set(
			"document_requirements", [r for r in settings.document_requirements if r.document_type != row]
		)
		settings.save()
		patch.execute()
		patch.execute()  # safe to run again
		types = [r.document_type for r in frappe.get_single("CLAT Admission Settings").document_requirements]
		self.assertEqual(types.count(row), 1)
		self.assertEqual(types[types.index(row) - 1], "Class X Marksheet")

		cand = make_candidate(self.round.name, "900000180")
		cand.send_form()
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Guest")
		tok = _tok(cand)

		def mandatory(data):
			return {d["document_type"] for d in data["documents"] if d["is_mandatory"]}

		data = portal.get_portal_data(tok)
		self.assertIn("dob_on_class_x_marksheet", data["candidate"])
		self.assertNotIn(row, mandatory(data))  # not answered yet
		data = portal.save_form(tok, {"dob_on_class_x_marksheet": "No"}, 0)
		self.assertIn(row, mandatory(data))
		docs = [d["document_type"] for d in data["documents"]]
		self.assertEqual(docs[docs.index(row) - 1], "Class X Marksheet")
		data = portal.save_form(tok, {"dob_on_class_x_marksheet": "Yes"}, 0)
		self.assertNotIn(row, mandatory(data))

		# the answer is required to submit, for every candidate
		form = full_form(dob_on_class_x_marksheet="")
		portal.save_form(tok, form, 0)
		for d in portal.get_portal_data(tok)["documents"]:
			if d["is_mandatory"]:
				portal.upload_document(tok, d["document_type"], "doc.pdf", PDF)
		with self.assertRaisesRegex(
			frappe.ValidationError, "Is your date of birth mentioned on your Class X"
		):
			portal.save_form(tok, {}, 1)

		# No: submitting needs the Birth Certificate
		form["dob_on_class_x_marksheet"] = "No"
		portal.save_form(tok, form, 0)
		with self.assertRaisesRegex(frappe.ValidationError, row):
			portal.save_form(tok, {}, 1)
		portal.upload_document(tok, row, "birth.pdf", PDF)
		portal.save_form(tok, {}, 1)
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "status"), "Form Submitted")

	def test_portal_session_survives_clear_cache(self):
		"""Logins live in the cache: migrate / clear-cache / "Reload" must not log candidates out."""
		cand = make_candidate(self.round.name, "900000106")
		frappe.set_user("Guest")
		tok = _tok(cand)
		frappe.clear_cache()
		self.assertEqual(portal.get_portal_data(tok)["profile"]["admit_card_number"], "900000106")

	def test_portal_parents_or_guardian_required(self):
		"""Father and mother (name, mobile, email) are required; the guardian only instead of both."""
		cand = make_candidate(self.round.name, "900000150")
		cand.send_form()
		form = {
			"gender": "Female",
			"date_of_birth": "2008-01-01",
			"dob_on_class_x_marksheet": "Yes",
			"mobile": "9999999999",
			"nationality": "Indian",
			"id_proof_type": "Aadhaar Card",
			"id_proof_number": "2345 6789 0123",
			"address": "Street 1",
			"city": "Pune",
			"state": "Maharashtra",
			"pincode": "411001",
			"is_bengaluru_resident": "No",
			"hostel_required": "No",
			"class_x_board": "CBSE",
			"class_x_year": 2023,
			"class_xii_status": "Passed",
			"class_xii_board": "CBSE",
			"decl_information_accurate": 1,
			"decl_share_information": 1,
			"decl_receive_communications": 1,
			"decl_withdrawal_conditions": 1,
		}
		frappe.set_user("Guest")
		tok = _tok(cand)
		portal.save_form(tok, form, 0)
		cand.reload()
		for d in cand.documents:
			if d.is_mandatory:
				portal.upload_document(tok, d.document_type, "doc.pdf", PDF)

		# the father alone (the old "any one of father / mother / guardian" rule) is not enough
		portal.save_form(tok, {"father_name": "Ravi", "father_mobile": "9888888888"}, 0)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok, {}, 1)
		for label in ("Father's Email", "Mother's Name", "Mother's Mobile", "Mother's Email"):
			self.assertIn(label, str(e.exception))
		self.assertNotIn("Guardian", str(e.exception))

		# both parents unavailable: the guardian's name, mobile and email instead
		portal.save_form(tok, {"parents_unavailable": "Yes", "guardian_name": "Anil"}, 0)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok, {}, 1)
		self.assertIn("Guardian's Mobile", str(e.exception))
		self.assertIn("Guardian's Email", str(e.exception))
		self.assertNotIn("Mother", str(e.exception))

		with self.assertRaises(frappe.ValidationError):  # only No / Yes
			portal.save_form(tok, {"parents_unavailable": "Maybe"}, 0)
		# the local guardian's address is collected later by the office, not on the portal
		portal.save_form(
			tok,
			{"guardian_mobile": "9666666666", "guardian_email": "Anil@Example.com", "guardian_address": "X"},
			0,
		)
		cand.reload()
		self.assertFalse(cand.guardian_address)
		self.assertEqual(portal.save_form(tok, {}, 1)["profile"]["status"], "Form Submitted")

	def test_portal_field_formats(self):
		cand = make_candidate(self.round.name, "900000107")
		cand.send_form()
		frappe.set_user("Guest")
		tok = _tok(cand)
		bad = {
			"pincode": "56001",  # 5 digits
			"mobile": "12345",
			"father_email": "not-an-email",
			"city": "B3ngaluru",
			"id_proof_type": "PAN Card (with photo)",
			"id_proof_number": "1234",
			"class_x_year": "20x3",
			"class_xii_percentage": "105",
		}
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok, bad, 0)
		for label in ("PIN Code", "Mobile", "Father", "City", "ID", "Class X", "Class XII"):
			self.assertIn(label.lower(), str(e.exception).lower())
		# normalised and accepted
		data = portal.save_form(
			tok,
			{
				"pincode": " 560 001 ",
				"mobile": "+91 98450 12345",
				"alternate_mobile": "09845012346",
				"father_email": "Parent@Example.com",
				"id_proof_type": "PAN Card (with photo)",
				"id_proof_number": "abcde1234f",
				"class_x_year": "2023",
				"class_xii_year": "2025",
				"class_xii_percentage": "91.456",
			},
			0,
		)["candidate"]
		self.assertEqual(
			(
				data["pincode"],
				data["mobile"],
				data["alternate_mobile"],
				data["father_email"],
				data["id_proof_number"],
			),
			("560001", "9845012345", "9845012346", "parent@example.com", "ABCDE1234F"),
		)
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(tok, {"class_x_year": "2025", "class_xii_year": "2024"}, 0)  # XII before X
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(tok, {"alternate_mobile": "9845012345"}, 0)  # same as the mobile
		# Class XII may be next year's (still in Class XII); Class X may not
		this_year = getdate(today()).year
		data = portal.save_form(tok, {"class_x_year": "2023", "class_xii_year": str(this_year + 1)}, 0)
		self.assertEqual(int(data["candidate"]["class_xii_year"]), this_year + 1)
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(tok, {"class_xii_year": str(this_year + 2)}, 0)
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(tok, {"class_x_year": str(this_year + 1)}, 0)

	def test_portal_consortium_fields_locked(self):
		"""What the Consortium list gives (gender, mobiles) is greyed out and cannot be changed. The date
		of birth is only filled in: the candidate confirms it in the form, as on the CLAT admit card."""
		parsed = [
			(
				2,
				{
					"admit_card_number": "900000108",
					"candidate_name": "Locked Candidate",
					"email": "clat900000108@example.com",
					"gender": "Female",
					"date_of_birth": "2007-05-04",
					"mobile": "9000000108",
				},
			)
		]
		_import_rows(self.round.name, parsed)
		cand = frappe.get_doc(
			CANDIDATE, {"admission_round": self.round.name, "admit_card_number": "900000108"}
		)
		cand.send_form()
		frappe.set_user("Guest")
		tok = _tok(cand)
		data = portal.get_portal_data(tok)
		self.assertEqual(data["locked_fields"], ["gender", "mobile"])

		self.assertEqual(str(data["candidate"]["date_of_birth"]), "2007-05-04")  # filled in from the list
		# locked fields are ignored; the alternate mobile (not in the list) and the date of birth are the candidate's
		data = portal.save_form(
			tok,
			{
				"gender": "Male",
				"date_of_birth": "2001-01-01",
				"mobile": "9811111111",
				"alternate_mobile": "9822222222",
				"city": "Pune",
			},
			0,
		)
		c = data["candidate"]
		self.assertEqual(
			(c["gender"], str(c["date_of_birth"]), c["mobile"], c["alternate_mobile"], c["city"]),
			("Female", "2001-01-01", "9000000108", "9822222222", "Pune"),
		)
		# filled by the candidate: stays editable
		self.assertEqual(data["locked_fields"], ["gender", "mobile"])
		data = portal.save_form(tok, {"alternate_mobile": "9833333333"}, 0)
		self.assertEqual(data["candidate"]["alternate_mobile"], "9833333333")
		# the alternate mobile is still checked against the (locked) mobile
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(tok, {"alternate_mobile": "9000000108"}, 0)

		# a re-import that gives the alternate mobile locks it too
		frappe.set_user("Administrator")
		parsed[0][1]["alternate_mobile"] = "9100000108"
		_import_rows(self.round.name, parsed)
		frappe.set_user("Guest")
		data = portal.get_portal_data(tok)
		self.assertEqual(data["locked_fields"], ["gender", "mobile", "alternate_mobile"])
		self.assertEqual(data["candidate"]["alternate_mobile"], "9100000108")

		# the office can still correct the data; a field it empties becomes the candidate's to fill
		frappe.set_user("Administrator")
		cand.reload()
		cand.mobile = ""
		cand.save()
		frappe.set_user("Guest")
		self.assertNotIn("mobile", portal.get_portal_data(tok)["locked_fields"])

	def test_admit_card_undertaking(self):
		"""Admit card not signed by the invigilator: an optional undertaking right after the admit card; the
		portal gives the undertaking filled with the candidate's name, admit card number and CLAT year
		(2026-12-21, the University's "Admit Card Undertaking"); the patch adds the row once."""
		import io
		import re

		from pypdf import PdfReader

		from slcm.patches.v2_0 import clat_admit_card_undertaking as patch

		row = patch.ROW
		settings = frappe.get_single("CLAT Admission Settings")
		settings.set(
			"document_requirements", [r for r in settings.document_requirements if r.document_type != row]
		)
		settings.save()
		waiting = make_candidate(self.round.name, "900000151")
		waiting.send_form()
		self.assertNotIn(row, [d.document_type for d in waiting.documents])

		patch.execute()
		patch.execute()  # safe to run again
		types = [r.document_type for r in frappe.get_single("CLAT Admission Settings").document_requirements]
		self.assertEqual(types.count(row), 1)
		self.assertTrue(types[types.index(row) - 1].startswith("CLAT Admit Card"))
		waiting.reload()  # a candidate still filling the form gets the row
		docs = [d.document_type for d in waiting.documents]
		self.assertIn(row, docs)
		self.assertTrue(docs[docs.index(row) - 1].startswith("CLAT Admit Card"))

		cand = make_candidate(self.round.name, "900000152", candidate_name="Meera Iyer")
		cand.send_form()
		undertaking = next(d for d in cand.documents if d.document_type == row)
		self.assertFalse(undertaking.is_mandatory)  # only for an unsigned admit card
		frappe.set_user("Guest")
		data = portal.get_portal_data(_tok(cand))
		self.assertTrue(next(d for d in data["documents"] if d["document_type"] == row)["can_upload"])
		portal.download_admit_card_undertaking(_tok(cand))
		self.assertEqual(frappe.response.filename, "Admit-Card-Undertaking-900000152.pdf")
		raw = "".join(p.extract_text() for p in PdfReader(io.BytesIO(frappe.response.filecontent)).pages)
		text = re.sub(r" ([,.])", r"\1", re.sub(r"\s+", " ", raw))  # bold runs extract with a stray space
		for phrase in (
			"NATIONAL LAW SCHOOL OF INDIA UNIVERSITY BENGALURU",
			"UNDERTAKING FOR CLAT 2027 ADMIT CARD NOT SIGNED BY THE INVIGILATOR",
			"I, Meera Iyer, Admit Card No. 900000152 appeared for the CLAT 2027 Examination at",
			"my CLAT 2027 Admit Card was not signed by the Invigilator during the examination.",
			"as part of CLAT 2027 Counselling.",
			"Kindly allow me to get myself admitted now provisionally.",
			"Signature of the candidate",
			"Name: Meera Iyer",
		):
			self.assertIn(phrase, text)
		with self.assertRaises(frappe.PermissionError):  # only with the candidate's own session
			portal.download_admit_card_undertaking("x" * 40)
		frappe.set_user("Administrator")

	def test_llm_awaiting_result_on_annexure_declaration(self):
		"""2026-12-21: an LL.M. candidate whose LL.B. result is awaited is admitted provisionally on the
		Annexure-I declaration: LLB Result "Awaiting Result (Undertaking)" makes "LLB Declaration and
		Signed Undertaking (Annexure-I)" mandatory instead of the transcript and degree certificate; LLB
		% and the certificate choice are not asked and the year may be in the future. The patch adds
		the row to existing settings once."""
		from slcm.admission.clat.portal import LLB_AWAITING
		from slcm.patches.v2_0 import clat_llm_annexure_declaration as patch

		row = patch.ROW
		settings = frappe.get_single("CLAT Admission Settings")
		settings.set(
			"document_requirements", [r for r in settings.document_requirements if r.document_type != row]
		)
		settings.save()
		patch.execute()
		patch.execute()  # safe to run again
		types = [r.document_type for r in frappe.get_single("CLAT Admission Settings").document_requirements]
		self.assertEqual(types.count(row), 1)
		self.assertEqual(types[types.index(row) - 1], patch.AFTER)

		pg_round = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		cand = make_candidate(pg_round.name, "900000183", programme_level="PG")
		self.assertEqual(cand.llb_status, "Completed")  # the default
		cand.send_form()
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Guest")
		tok = _tok(cand)

		def mandatory(data):
			return {d["document_type"] for d in data["documents"] if d["is_mandatory"]}

		transcript, degree = "LLB Transcript / Consolidated Marksheets", "LLB Degree Certificate"
		data = portal.save_form(tok, {"llb_certificate_type": "Degree Certificate"}, 0)
		self.assertTrue({transcript, degree} <= mandatory(data))
		self.assertNotIn(row, mandatory(data))
		data = portal.save_form(tok, {"llb_status": LLB_AWAITING}, 0)
		self.assertIn(row, mandatory(data))
		self.assertFalse({transcript, degree} & mandatory(data))
		self.assertIsNone(
			data["candidate"]["llb_certificate_type"]
		)  # cleared: not asked for an awaited result
		annexure = next(d for d in data["documents"] if d["document_type"] == row)
		self.assertIn("LL.B. result is awaited", annexure["guidance"])

		# submit: no LLB % or certificate choice needed, and the year may be next year
		form = {
			**full_form(),
			"llb_status": LLB_AWAITING,
			"llb_degree": "LL.B. (3-year)",
			"llb_college": "Law College",
			"llb_university": "Law University",
			"llb_year": now_datetime().year + 1,
			**{
				f"concentration_preference_{i}": v
				for i, v in enumerate(
					("Public Law", "Law and Technology", "Commercial Law", "General Stream"), 1
				)
			},
		}
		portal.save_form(tok, form, 0)
		for d in portal.get_portal_data(tok)["documents"]:
			if d["is_mandatory"]:
				portal.upload_document(tok, d["document_type"], "doc.pdf", PDF)
		portal.save_form(tok, {}, 1)
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "status"), "Form Submitted")

		# back to Completed: the year cannot be in the future, and LLB % / certificate are needed again
		frappe.set_user("Administrator")
		other = make_candidate(pg_round.name, "900000184", programme_level="PG")
		other.send_form()
		frappe.set_user("Guest")
		tok2 = _tok(other)
		with self.assertRaisesRegex(frappe.ValidationError, "LLB Year of Completion"):
			portal.save_form(tok2, {**form, "llb_status": "Completed"}, 0)
		portal.save_form(tok2, {**form, "llb_status": "Completed", "llb_year": now_datetime().year - 1}, 0)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok2, {}, 1)
		self.assertIn("LLB % / CGPA", str(e.exception))

	def test_class_x_guidance_ba_llb_only(self):
		"""2026-12-22: "DigiLocker copy accepted for counselling." on the Class X Marksheet is for BA LLB
		only; the patch splits the old row for both programmes and LL.M. rows show no guidance."""
		from slcm.patches.v2_0 import clat_class_x_marksheet_per_programme as patch

		x = patch.DOC
		settings = frappe.get_single("CLAT Admission Settings")
		rows = [
			r for r in settings.document_requirements if not (r.document_type == x and r.applies_to == "PG")
		]
		ug_row = next(r for r in rows if r.document_type == x)
		ug_row.applies_to, ug_row.guidance = "Both", patch.OLD
		settings.set("document_requirements", rows)
		settings.save()
		# an LL.M. candidate made before the patch carries the old text on their row
		pg_round = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		old_pg = make_candidate(pg_round.name, "900000187", programme_level="PG")
		self.assertEqual(next(d.guidance for d in old_pg.documents if d.document_type == x), patch.OLD)

		patch.execute()
		patch.execute()  # safe to run again
		reqs = [
			(r.document_type, r.applies_to, r.guidance)
			for r in frappe.get_single("CLAT Admission Settings").document_requirements
		]
		at = reqs.index((x, "UG", patch.OLD))
		self.assertEqual(reqs[at + 1], (x, "PG", ""))
		self.assertEqual(sum(1 for r in reqs if r[0] == x), 2)
		old_pg.reload()
		self.assertFalse(next(d.guidance for d in old_pg.documents if d.document_type == x))

		pg = make_candidate(pg_round.name, "900000188", programme_level="PG")
		ug = make_candidate(self.round.name, "900000189")
		for c, expected in ((pg, ""), (ug, patch.OLD)):
			rows = [d for d in c.documents if d.document_type == x]
			self.assertEqual(len(rows), 1)  # one Class X row each, still mandatory
			self.assertTrue(rows[0].is_mandatory)
			self.assertEqual(rows[0].guidance or "", expected)

	def test_llm_deceased_parent_and_class_xii_guidance(self):
		"""A deceased parent's mobile and email are optional, name still needed (LL.M. 2026-12-21, BA LLB
		2026-12-28: the BA LLB form now asks too). The Class XII Marksheet guidance
		about the Class XII year is for BA LLB only; the patch splits the old row for both programmes."""
		from slcm.patches.v2_0 import clat_class_xii_marksheet_per_programme as patch

		xii = patch.DOC
		# patch: one "Both" row on the default text -> a UG row and a PG row right after it
		settings = frappe.get_single("CLAT Admission Settings")
		rows = [
			r for r in settings.document_requirements if not (r.document_type == xii and r.applies_to == "PG")
		]
		ug_row = next(r for r in rows if r.document_type == xii)
		ug_row.applies_to, ug_row.guidance = "Both", patch.OLD
		settings.set("document_requirements", rows)
		settings.save()
		patch.execute()
		patch.execute()  # safe to run again
		reqs = [
			(r.document_type, r.applies_to, r.guidance)
			for r in frappe.get_single("CLAT Admission Settings").document_requirements
		]
		at = reqs.index((xii, "UG", patch.OLD))
		self.assertEqual(reqs[at + 1][:2], (xii, "PG"))
		self.assertFalse(reqs[at + 1][2])  # no guidance for LL.M.
		self.assertEqual(sum(1 for r in reqs if r[0] == xii), 2)

		pg_round = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		pg = make_candidate(pg_round.name, "900000185", programme_level="PG")
		ug = make_candidate(self.round.name, "900000186")
		guidance = {
			c.programme_level: next(d.guidance for d in c.documents if d.document_type == xii)
			for c in (pg, ug)
		}
		self.assertFalse(guidance["PG"])
		self.assertIn("previous year or earlier", guidance["UG"])

		self.addCleanup(frappe.set_user, "Administrator")
		pg.send_form()
		ug.send_form()
		frappe.set_user("Guest")
		no_father_contact = {"father_mobile": "", "father_email": ""}
		# LL.M.: father deceased -> his mobile / email not needed; the mother's still are
		tok = _tok(pg)
		portal.save_form(tok, {**no_father_contact, "father_deceased": "Yes", "mother_mobile": ""}, 0)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok, {}, 1)
		msg = str(e.exception)
		self.assertIn("Mother's Mobile", msg)
		self.assertNotIn("Father's Mobile", msg)
		self.assertNotIn("Father's Email", msg)
		portal.save_form(tok, {"father_deceased": "No"}, 0)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok, {}, 1)
		self.assertIn("Father's Mobile", str(e.exception))
		# BA LLB (2026-12-28): the same rule; the answer is kept and the father's contact is not needed
		tok_ug = _tok(ug)
		portal.save_form(tok_ug, full_form(**no_father_contact, father_deceased="No"), 0)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok_ug, {}, 1)
		self.assertIn("Father's Mobile", str(e.exception))
		portal.save_form(tok_ug, {"father_deceased": "Yes", "mother_mobile": ""}, 0)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok_ug, {}, 1)
		msg = str(e.exception)
		self.assertIn("Mother's Mobile", msg)
		self.assertNotIn("Father's Mobile", msg)
		self.assertNotIn("Father's Email", msg)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(CANDIDATE, ug.name, "father_deceased"), "Yes")

	def test_staff_download_candidate_forms(self):
		"""Office app (2026-12-21): staff with read access download the same filled Annexure-I / admit card
		undertaking the candidate gets on the portal; others and unknown forms are refused."""
		from slcm.admission.clat import annexure

		cand = make_candidate(self.round.name, "900000181")
		self.addCleanup(frappe.set_user, "Administrator")
		for kind, name in (
			("annexure", "Annexure-I-Undertaking-900000181.pdf"),
			("admit_card_undertaking", "Admit-Card-Undertaking-900000181.pdf"),
		):
			annexure.download_for_candidate(cand.name, kind)
			self.assertEqual(frappe.response.filename, name)
			self.assertTrue(frappe.response.filecontent.startswith(b"%PDF"))
		with self.assertRaisesRegex(frappe.ValidationError, "Unknown form"):
			annexure.download_for_candidate(cand.name, "receipt")
		frappe.set_user(_user("clat-no-access@example.com"))  # no CLAT role: no read permission
		with self.assertRaises(frappe.PermissionError):
			annexure.download_for_candidate(cand.name, "annexure")

	def test_karnataka_study_certificate_one_pdf(self):
		"""2026-12-21: the Karnataka Study Certificate is all the study certificates combined into one PDF:
		the portal accepts only a PDF for it (other documents may still be images); the patch updates the
		old default guidance in settings and on candidates' rows, and keeps an admin's own wording."""
		from slcm.admission.clat.defaults import DOCUMENT_REQUIREMENTS
		from slcm.patches.v2_0 import clat_karnataka_study_one_pdf as patch

		ka = patch.DOC
		png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 32).decode()
		settings = frappe.get_single("CLAT Admission Settings")
		settings.allowed_file_types = "pdf, jpg, jpeg, png"
		settings.save()
		cand = make_candidate(
			self.round.name, "900000182", allotted_category="KA-Students", horizontal_category="GC-KA*"
		)
		cand.send_form()
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Guest")
		tok = _tok(cand)
		docs = {d["document_type"]: d for d in portal.get_portal_data(tok)["documents"]}
		self.assertTrue(docs[ka]["pdf_only"])
		self.assertFalse(docs["Class X Marksheet"]["pdf_only"])
		self.assertIn("Combine all your study certificates into one PDF", docs[ka]["guidance"])
		with self.assertRaisesRegex(frappe.ValidationError, "into one PDF"):
			portal.upload_document(tok, ka, "certificates.png", png)
		portal.upload_document(tok, "Class X Marksheet", "marks.png", png)  # images still fine elsewhere
		portal.upload_document(tok, ka, "certificates.pdf", PDF)
		frappe.set_user("Administrator")
		cand.reload()
		self.assertTrue(next(d for d in cand.documents if d.document_type == ka).file.endswith(".pdf"))

		# patch: old default text -> new, in settings and on the candidate's row; own wording kept
		row = next(
			r
			for r in frappe.get_single("CLAT Admission Settings").document_requirements
			if r.document_type == ka
		)
		frappe.db.set_value("CLAT Document Requirement", row.name, "guidance", patch.OLD)
		cand_row = next(d for d in cand.documents if d.document_type == ka)
		frappe.db.set_value("CLAT Candidate Document", cand_row.name, "guidance", patch.OLD)
		other = next(
			r
			for r in frappe.get_single("CLAT Admission Settings").document_requirements
			if r.document_type == "Class X Marksheet"
		)
		patch.execute()
		patch.execute()  # safe to run again
		new = next(r[4] for r in DOCUMENT_REQUIREMENTS if r[0] == ka)
		self.assertEqual(frappe.db.get_value("CLAT Document Requirement", row.name, "guidance"), new)
		self.assertEqual(frappe.db.get_value("CLAT Candidate Document", cand_row.name, "guidance"), new)
		self.assertEqual(
			frappe.db.get_value("CLAT Document Requirement", other.name, "guidance"), other.guidance
		)
		frappe.db.set_value("CLAT Document Requirement", row.name, "guidance", "Our own wording")
		patch.execute()
		self.assertEqual(
			frappe.db.get_value("CLAT Document Requirement", row.name, "guidance"), "Our own wording"
		)
		frappe.db.set_value("CLAT Document Requirement", row.name, "guidance", new)

	def test_patch_backfills_consortium_fields(self):
		from slcm.patches.v2_0 import clat_lock_consortium_fields

		cand = make_candidate(self.round.name, "900000109", gender="Male", mobile="9000000109")
		cand.send_form()
		frappe.set_user("Guest")
		portal.save_form(_tok(cand), {"alternate_mobile": "9100000109"}, 0)  # the candidate's own entry
		frappe.set_user("Administrator")
		# Frappe keeps no Version in tests: write the one the portal save leaves on a site
		version = frappe.get_doc(
			{
				"doctype": "Version",
				"ref_doctype": CANDIDATE,
				"docname": cand.name,
				"data": frappe.as_json({"changed": [["alternate_mobile", None, "9100000109"]]}),
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Version", version.name, "owner", "Guest")
		frappe.db.set_value(CANDIDATE, cand.name, "consortium_fields", None)  # imported before the lock
		clat_lock_consortium_fields.execute()
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "consortium_fields"), "gender\nmobile")
		clat_lock_consortium_fields.execute()  # safe to run again
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "consortium_fields"), "gender\nmobile")

	def test_portal_old_link_token_no_longer_opens(self):
		cand = make_candidate(self.round.name, "900000102")
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			portal.get_portal_data(cand.portal_token)

	def test_portal_lockout_after_failed_attempts(self):
		make_candidate(self.round.name, "900000103", date_of_birth="2008-01-01")
		frappe.cache.delete_value(portal._fail_key("900000103"))
		frappe.set_user("Guest")
		portal._set_password("900000103", "Abcd1234x")
		for _i in range(portal.LOCK_AFTER):
			with self.assertRaises(frappe.AuthenticationError):
				portal.login("900000103", "Wrong1234x")
		with self.assertRaises(frappe.AuthenticationError) as e:
			portal.login("900000103", "Abcd1234x")  # right password, but locked
		self.assertIn("Too many attempts", str(e.exception))
		frappe.cache.delete_value(portal._fail_key("900000103"))

	def test_portal_office_reset_and_mailed_reset(self):
		cand = make_candidate(self.round.name, "900000104", date_of_birth="2008-01-01")
		frappe.set_user("Guest")
		tok = _tok(cand)
		frappe.set_user("Administrator")
		frappe.get_doc(CANDIDATE, cand.name).action_reset_portal_password()
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			portal.get_portal_data(tok)  # the office reset ends the session
		with self.assertRaises(frappe.AuthenticationError):
			portal.login("900000104", "Abcd1234x")  # and the old password
		# after the office reset the next visit is a first visit again: a set-password link by mail
		self.assertEqual(portal.check_admit_card("900000104"), {"next": "first"})
		frappe.cache.delete_value("clat_portal_first_link:900000104")
		portal.request_first_login_link("900000104")
		frappe.set_user("Administrator")
		first = _mailed_link_token(cand.name)
		frappe.set_user("Guest")
		portal.reset_password(first, "Newpass123")
		# forgot password: same reply for unknown admit cards; the link works once
		reply = portal.request_password_reset("900000104")
		self.assertEqual(reply, portal.request_password_reset("900000998"))
		frappe.set_user("Administrator")
		reset = _mailed_link_token(cand.name)
		frappe.set_user("Guest")
		self.assertTrue(portal.reset_password(reset, "Reset1234x")["token"])
		with self.assertRaises(frappe.AuthenticationError):
			portal.reset_password(reset, "Again1234x")
		self.assertTrue(portal.login("900000104", "Reset1234x")["token"])

	def test_office_sets_portal_password_without_mail(self):
		cand = make_candidate(self.round.name, "900000260")
		tok = _tok(cand)  # a live portal session with the old password
		frappe.cache.set_value(portal._fail_key("900000260"), portal.LOCK_AFTER)  # locked out
		mails = _link_mails(cand.name)
		frappe.set_user("Administrator")
		frappe.get_doc(CANDIDATE, cand.name).action_set_portal_password("Office2027x")
		self.assertEqual(_link_mails(cand.name), mails)  # no mail
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{"reference_name": cand.name, "content": ["like", "Portal password set by%"]},
			)
		)
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			portal.get_portal_data(tok)  # older sessions end
		self.assertEqual(portal.check_admit_card("900000260"), {"next": "password"})
		self.assertTrue(portal.login("900000260", "Office2027x")["token"])  # lock lifted
		with self.assertRaises(frappe.AuthenticationError):
			portal.login("900000260", PORTAL_PWD)  # the old password is gone
		frappe.set_user("Administrator")
		doc = frappe.get_doc(CANDIDATE, cand.name)
		for weak in ("Short1", "lettersonly", "12345678901", "Ab900000260"):
			with self.assertRaises(frappe.ValidationError):
				doc.action_set_portal_password(weak)
		frappe.cache.delete_value(portal._fail_key("900000260"))

	def test_set_portal_password_permissions_and_bulk(self):
		from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import (
			PASSWORD_BULK_LIMIT,
			bulk_set_portal_password,
			can_set_portal_passwords,
		)

		a = make_candidate(self.round.name, "900000261")
		b = make_candidate(self.round.name, "900000262")
		# Admission Officer can write the candidate but not its permlevel-1 fields: refused, nothing set
		frappe.set_user(_user("clat-pwtest-officer@example.com", "Admission Officer"))
		self.assertTrue(frappe.has_permission(CANDIDATE, "write", doc=a.name))
		self.assertFalse(can_set_portal_passwords())
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(CANDIDATE, a.name).action_set_portal_password("Officer2027x")
		with self.assertRaises(frappe.PermissionError):
			bulk_set_portal_password([a.name, b.name], "Officer2027x")
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value(CANDIDATE, a.name, "portal_password_set_on"))

		frappe.set_user(_user("clat-admin-pwtest@example.com", "Admission Admin"))
		self.assertTrue(can_set_portal_passwords())
		res = bulk_set_portal_password(frappe.as_json([a.name, b.name, a.name]), "Bulk2027x")
		self.assertEqual(res, {"done": 2, "failed": []})
		# a password with one candidate's admit card number fails for that one only
		res = bulk_set_portal_password([a.name, b.name], "Pw900000261")
		self.assertEqual(res["done"], 1)
		self.assertEqual([f["name"] for f in res["failed"]], [a.name])
		with self.assertRaises(frappe.ValidationError):
			bulk_set_portal_password(["x"] * (PASSWORD_BULK_LIMIT + 1), "Bulk2027x")
		frappe.set_user("Guest")
		self.assertTrue(portal.login("900000261", "Bulk2027x")["token"])
		self.assertTrue(portal.login("900000262", "Pw900000261")["token"])

	def test_portal_session_outlives_the_cache(self):
		"""2026-12-28: portal logins were cache-only, so `bench build` (it empties Redis) and Redis restarts
		logged every candidate out ("Your session has ended"). The session now also lives in CLAT Portal
		Session (named by the token's hash). The idle and total limits come from CLAT Admission Settings
		(default 24 hours / 7 days) and apply at once, to sessions in the cache and in the database."""
		settings = "CLAT Admission Settings"
		limits = ("portal_session_idle_hours", "portal_session_max_days")
		before = {f: frappe.db.get_single_value(settings, f) for f in limits}
		self.addCleanup(
			lambda: frappe.db.set_single_value(settings, before) or frappe.clear_document_cache(settings)
		)

		def set_limits(idle=None, days=None):
			frappe.db.set_single_value(settings, {limits[0]: idle, limits[1]: days})
			frappe.clear_document_cache(settings)

		set_limits()  # empty -> the defaults
		self.assertEqual(portal.session_limits(), (24 * 3600, 7))
		set_limits(1000, 0)  # out of range -> clamped, never a lock-out
		self.assertEqual(portal.session_limits(), (168 * 3600, 7))
		set_limits(24, 7)

		c = make_candidate(self.round.name, "900000311")
		tok = _tok(c)
		key = portal._token_hash(tok)
		self.assertNotEqual(key, tok)
		self.assertFalse(frappe.db.exists(portal.SESSION, {"session_key": tok}))  # raw token never stored
		self.assertEqual(frappe.db.get_value(portal.SESSION, key, "candidate"), c.name)

		def flush():  # what bench build / a Redis restart does to the session's cache entry
			frappe.cache.delete_value(portal._session_key(tok))

		def age(**kw):  # move the login back in time, keeping it newer than the password
			frappe.db.set_value(portal.SESSION, key, kw)
			frappe.db.set_value(
				CANDIDATE, c.name, "portal_password_set_on", add_to_date(now_datetime(), days=-60)
			)

		flush()
		self.assertEqual(portal._candidate(tok).name, c.name)  # still logged in
		self.assertTrue(frappe.cache.get_value(portal._session_key(tok)))  # and back in the cache

		# idle for longer than the limit (from the database after a flush) -> ended
		age(
			issued_on=add_to_date(now_datetime(), hours=-30), last_seen=add_to_date(now_datetime(), hours=-25)
		)
		flush()
		with self.assertRaises(frappe.PermissionError):
			portal._candidate(tok)
		self.assertFalse(frappe.db.exists(portal.SESSION, key))  # ended for good

		# the admin raises the idle limit: the same idle login is fine again
		tok = _tok(c)
		key = portal._token_hash(tok)
		age(
			issued_on=add_to_date(now_datetime(), hours=-30), last_seen=add_to_date(now_datetime(), hours=-25)
		)
		flush()
		set_limits(48, 7)
		self.assertEqual(portal._candidate(tok).name, c.name)
		# the admin lowers it: a login in the cache, unused for 3 hours, ends at once
		sess = frappe.cache.get_value(portal._session_key(tok))
		frappe.cache.set_value(
			portal._session_key(tok), {**sess, "seen": str(add_to_date(now_datetime(), hours=-3))}
		)
		set_limits(2, 7)
		with self.assertRaises(frappe.PermissionError):
			portal._candidate(tok)

		# past the total limit, even when active (in the cache) -> ended
		set_limits(24, 7)
		tok = _tok(c)
		key = portal._token_hash(tok)
		age(issued_on=add_to_date(now_datetime(), days=-3), last_seen=now_datetime())
		sess = frappe.cache.get_value(portal._session_key(tok))
		frappe.cache.set_value(
			portal._session_key(tok), {**sess, "issued": str(add_to_date(now_datetime(), days=-3))}
		)
		self.assertEqual(portal._candidate(tok).name, c.name)  # 3 days < 7
		set_limits(24, 2)
		with self.assertRaises(frappe.PermissionError):
			portal._candidate(tok)

		# daily cleanup: rows past the total or idle limit go, a fresh one stays
		set_limits(24, 7)
		old, idle_row, fresh = _tok(c), _tok(c), _tok(c)
		frappe.db.set_value(
			portal.SESSION, portal._token_hash(old), "issued_on", add_to_date(now_datetime(), days=-8)
		)
		frappe.db.set_value(
			portal.SESSION, portal._token_hash(idle_row), "last_seen", add_to_date(now_datetime(), hours=-25)
		)
		portal.delete_expired_sessions()
		self.assertFalse(frappe.db.exists(portal.SESSION, portal._token_hash(old)))
		self.assertFalse(frappe.db.exists(portal.SESSION, portal._token_hash(idle_row)))
		self.assertTrue(frappe.db.exists(portal.SESSION, portal._token_hash(fresh)))

		# logout and a new password end the stored session too
		tok2 = _tok(c)
		portal.logout(tok2)
		self.assertFalse(frappe.db.exists(portal.SESSION, portal._token_hash(tok2)))
		with self.assertRaises(frappe.PermissionError):
			portal._candidate(tok2)
		tok3 = _tok(c)
		portal._set_password(c.admit_card_number, PORTAL_PWD)
		self.assertFalse(frappe.db.exists(portal.SESSION, portal._token_hash(tok3)))
		frappe.cache.delete_value(portal._session_key(tok3))
		with self.assertRaises(frappe.PermissionError):
			portal._candidate(tok3)

		# deleting the candidate removes its logins (the Link would otherwise block the delete)
		tok4 = _tok(c)
		frappe.delete_doc(CANDIDATE, c.name, ignore_permissions=True)
		self.assertFalse(frappe.db.exists(portal.SESSION, portal._token_hash(tok4)))

	def test_portal_session_limits_in_settings(self):
		"""The Settings page refuses out-of-range login limits and fills empty ones with the defaults."""
		doc = frappe.get_single("CLAT Admission Settings")
		before = (doc.portal_session_idle_hours, doc.portal_session_max_days)
		self.addCleanup(
			lambda: frappe.db.set_single_value(
				"CLAT Admission Settings",
				{"portal_session_idle_hours": before[0], "portal_session_max_days": before[1]},
			)
		)
		# above the range, and more idle hours than the total limit allows
		for idle, days in ((169, 30), (24, 31), (72, 2)):
			doc.portal_session_idle_hours, doc.portal_session_max_days = idle, days
			with self.assertRaises(frappe.ValidationError, msg=(idle, days)):
				doc.validate()
		doc.portal_session_idle_hours, doc.portal_session_max_days = 0, None
		doc.validate()
		self.assertEqual((doc.portal_session_idle_hours, doc.portal_session_max_days), (24, 7))
		doc.portal_session_idle_hours, doc.portal_session_max_days = 12, 30
		doc.validate()  # in range: kept
		self.assertEqual((doc.portal_session_idle_hours, doc.portal_session_max_days), (12, 30))

		from slcm.patches.v2_0 import clat_portal_session_limits as patch

		frappe.db.set_single_value(
			"CLAT Admission Settings", {"portal_session_idle_hours": 0, "portal_session_max_days": 3}
		)
		patch.execute()
		patch.execute()  # safe to run again
		self.assertEqual(
			frappe.db.get_single_value("CLAT Admission Settings", "portal_session_idle_hours"), 24
		)
		self.assertEqual(frappe.db.get_single_value("CLAT Admission Settings", "portal_session_max_days"), 3)

	def test_portal_quick_links(self):
		"""Overview cards (2026-12-28): the candidate's programme pages (Admission, Fees), the financial aid
		form once the office sets it (programme first, then Settings) and the aid policy and FAQs."""
		from slcm.admission.clat.defaults import DEFAULT_AID_LINKS

		ug = make_candidate(self.round.name, "900000041")
		pg_round = make_round(round_title="_Test CLAT 2027 PG Quick Links", programme_level="PG")
		pg = make_candidate(pg_round.name, "900000042")
		self.assertNotEqual(ug.clat_programme, pg.clat_programme)
		# the module's cleanup commits: put the real links back, or they would stay on the site
		fields = ("admission_info_url", "fee_details_url", "financial_aid_form_url")
		kept = {
			p: frappe.db.get_value("CLAT Programme", p, fields, as_dict=True)
			for p in (ug.clat_programme, pg.clat_programme)
		}
		kept_settings = {
			f: frappe.db.get_single_value("CLAT Admission Settings", f)
			for f in ("financial_aid_form_url", *DEFAULT_AID_LINKS)
		}

		def restore():
			for p, values in kept.items():
				frappe.db.set_value("CLAT Programme", p, values, update_modified=False)
			frappe.db.set_single_value("CLAT Admission Settings", kept_settings)

		self.addCleanup(restore)
		for c, slug in ((ug, "ug"), (pg, "pg")):
			frappe.db.set_value(
				"CLAT Programme",
				c.clat_programme,
				{
					"admission_info_url": f"https://example.com/{slug}#admission",
					"fee_details_url": f"https://example.com/{slug}#fees",
					"financial_aid_form_url": None,
				},
			)
		frappe.db.set_single_value(
			"CLAT Admission Settings", {"financial_aid_form_url": None, **DEFAULT_AID_LINKS}
		)

		frappe.set_user("Guest")
		for c, slug in ((ug, "ug"), (pg, "pg")):
			q = portal.get_portal_data(_tok(c))["quick_links"]
			self.assertEqual(q["admission_info_url"], f"https://example.com/{slug}#admission")
			self.assertEqual(q["fee_details_url"], f"https://example.com/{slug}#fees")
			self.assertEqual(
				q["programme_name"], frappe.db.get_value("CLAT Programme", c.clat_programme, "programme_name")
			)
			self.assertEqual(q["aid_form_url"], "")  # not final yet: the card says it opens soon
			self.assertEqual(q["aid_policy_url"], DEFAULT_AID_LINKS["aid_policy_url"])
			self.assertEqual(q["aid_faq_url"], DEFAULT_AID_LINKS["aid_faq_url"])

		frappe.set_user("Administrator")
		frappe.db.set_single_value(
			"CLAT Admission Settings", "financial_aid_form_url", "https://example.com/aid-form"
		)
		frappe.db.set_value(
			"CLAT Programme", pg.clat_programme, "financial_aid_form_url", "https://example.com/pg-aid"
		)
		# a programme without its own admission page falls back to the Settings' Admission Notifications URL
		frappe.db.set_value("CLAT Programme", ug.clat_programme, "admission_info_url", None)
		faq = frappe.db.get_single_value("CLAT Admission Settings", "faq_url") or ""
		frappe.set_user("Guest")
		q_ug = portal.get_portal_data(_tok(ug))["quick_links"]
		q_pg = portal.get_portal_data(_tok(pg))["quick_links"]
		self.assertEqual(q_ug["aid_form_url"], "https://example.com/aid-form")
		self.assertEqual(q_pg["aid_form_url"], "https://example.com/pg-aid")
		self.assertEqual(q_ug["admission_info_url"], faq)

	def test_portal_form_and_upload_flow(self):
		cand = make_candidate(self.round.name, "900000030")
		cand.send_form()
		self.assertEqual(cand.status, "Form Sent")
		self.assertTrue(
			frappe.db.exists("Email Queue", {"reference_doctype": CANDIDATE, "reference_name": cand.name})
		)

		frappe.set_user("Guest")
		data = portal.get_portal_data(_tok(cand))
		self.assertTrue(data["editable"])
		self.assertNotIn("verification_remarks", data["candidate"])
		# financial aid is handled by the office: its status and application form never reach the
		# portal; only the public Financial Aid information page is a Useful link (2026-12-22)
		self.assertNotIn("financial_aid_status", data["candidate"])
		self.assertEqual([k for k in data["links"] if "financial_aid" in k], ["financial_aid_url"])
		settings = frappe.get_cached_doc("CLAT Admission Settings")
		self.assertEqual(data["links"]["financial_aid_url"], settings.financial_aid_policy_url)
		self.assertEqual(data["links"]["faq_url"], settings.faq_url)
		self.assertNotIn("pm_vidyalaxmi_url", data["links"])
		if settings.financial_aid_form_url:
			self.assertNotIn(settings.financial_aid_form_url, data["links"].values())

		# submitting without documents is refused
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(_tok(cand), {"gender": "Female"}, 1)

		# allotment data and the University's decisions cannot be changed from the portal
		portal.save_form(
			_tok(cand),
			{
				"candidate_name": "Hacker",
				"clat_rank": 1,
				"status": "Fee Paid",
				"financial_aid_status": "Applied",
			},
			0,
		)
		cand.reload()
		self.assertEqual(
			(cand.candidate_name, cand.clat_rank, cand.status), ("Test Candidate 900000030", 10, "Form Sent")
		)
		self.assertFalse(cand.financial_aid_status)

		# a file that is not really a PDF is refused
		with self.assertRaises(frappe.ValidationError):
			portal.upload_document(
				_tok(cand),
				cand.documents[0].document_type,
				"x.pdf",
				base64.b64encode(b"<html>not a pdf</html>").decode(),
			)

		data = fill_and_submit(cand)
		self.assertEqual(data["profile"]["status"], "Form Submitted")
		cand.reload()
		self.assertTrue(all(d.file.startswith("/private/files/") for d in cand.documents if d.is_mandatory))

	def test_documents_follow_allotted_seat(self):
		"""Certificates follow the allotted seat (vertical + horizontal), not the own category."""
		caste, ews = "Caste Certificate (SC / ST / OBC-NCL)", "EWS Certificate"
		ka, pwd = "Karnataka Study Certificate", "Disability Certificate / UDID Card"
		cases = [
			# own category, allotted, horizontal code -> seat label, certificates asked
			("OBC", "General", "GC-KA*", "General-Karnataka", {ka}),  # OBC on a General KA seat
			("General", "EWS", "EWS-KA*", "EWS-Karnataka", {ews, ka}),  # General on an EWS KA seat
			("SC", "SC", "SC-KA", "SC-Karnataka", {caste, ka}),
			("ST", "ST", "PWD", "PWD-ST", {caste, pwd}),
			("OBC", "OBC", "W", "OBC-Women", {caste}),
			("General", "KA-Students", "", "General-Karnataka", {ka}),
			("ST", "", "ST-KA*", "ST-Karnataka", {caste, ka}),  # no allotted category: code prefix
			("General", "General", "W", "General-Women", set()),
			("General", "General", "PWD-KA*", "PWD-General-Karnataka", {ka, pwd}),
			("SC", "SC", "PWD*-SC-KA", "PWD-SC-Karnataka", {caste, ka, pwd}),
			("General", "General", "PWD-W", "PWD-General-Women", {pwd}),
			("ST", "ST", "W", "ST-Women", {caste}),
		]
		for i, (own, allotted, code, label, expected) in enumerate(cases):
			c = make_candidate(
				self.round.name,
				f"90000020{i}",
				category=own,
				allotted_category=allotted,
				horizontal_category=code,
			)
			asked = {d.document_type for d in c.documents if d.is_mandatory} & {caste, ews, ka, pwd}
			self.assertEqual((c.seat_reservation, asked), (label, expected), f"{own}/{allotted}/{code}")

	def test_llm_needs_completed_law_degree_documents(self):
		"""LL.M.: law degree completed; transcript always; degree or provisional certificate by choice;
		LLB details mandatory on submit; accommodation choice changes the fee."""
		pg_round = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		cand = make_candidate(pg_round.name, "900000301", programme_level="PG")
		self.assertEqual(cand.llb_status, "Completed")  # LL.M. admission needs a completed law degree

		def mandatory(c):
			return {d.document_type for d in c.documents if d.is_mandatory}

		degree, provisional = "LLB Degree Certificate", "LLB Provisional Degree Certificate"
		transcript = "LLB Transcript / Consolidated Marksheets"
		self.assertIn(transcript, mandatory(cand))
		self.assertFalse({"LLB Undertaking", "LLB Degree Certificate and Marksheet"} & mandatory(cand))
		self.assertFalse({degree, provisional} & mandatory(cand))  # until the candidate chooses
		cand.llb_certificate_type = "Provisional Degree Certificate"
		cand.save(ignore_permissions=True)
		self.assertIn(provisional, mandatory(cand))
		self.assertNotIn(degree, mandatory(cand))
		cand.llb_certificate_type = "Degree Certificate"
		cand.save(ignore_permissions=True)
		self.assertIn(degree, mandatory(cand))
		self.assertNotIn(provisional, mandatory(cand))

		# submit refuses missing LLB details and a degree not yet completed
		cand.send_form()
		frappe.set_user("Guest")
		tok = _tok(cand)
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok, {"llb_college": "Law College"}, 1)
		self.assertIn("LLB University", str(e.exception))
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(
				tok,
				{
					"llb_degree": "LL.B. (3-year)",
					"llb_university": "Law University",
					"llb_year": now_datetime().year + 1,
					"llb_percentage": 60,
				},
				1,
			)
		# LLM concentration preferences: all four needed on submit, each concentration once
		with self.assertRaises(frappe.ValidationError) as e:
			portal.save_form(tok, {"llb_year": now_datetime().year - 1}, 1)
		self.assertIn("Concentration Preference 1", str(e.exception))
		with self.assertRaisesRegex(frappe.ValidationError, "different concentration"):
			portal.save_form(
				tok,
				{"concentration_preference_1": "Public Law", "concentration_preference_2": "Public Law"},
				0,
			)
		prefs = ("Public Law", "Law and Technology", "Commercial Law", "General Stream")
		portal.save_form(tok, {f"concentration_preference_{i}": v for i, v in enumerate(prefs, 1)}, 0)
		frappe.set_user("Administrator")
		cand.reload()
		self.assertEqual(
			tuple(cand.get(f"concentration_preference_{i}") for i in range(1, 5)),
			prefs,
		)
		# a BA LLB candidate cannot set them
		ug = make_candidate(self.round.name, "900000398")
		ug.send_form()
		frappe.set_user("Guest")
		portal.save_form(_tok(ug), {"concentration_preference_1": "Public Law"}, 0)
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.get_value(CANDIDATE, ug.name, "concentration_preference_1"))

		# University accommodation: the Housing Fee only when opted in
		cand.reload()
		cand.hostel_required = "Yes"
		cand.save(ignore_permissions=True)
		with_housing = cand.total_fee
		cand.hostel_required = "No"
		cand.save(ignore_permissions=True)
		self.assertEqual(with_housing - cand.total_fee, 60000)

	def test_schedule_interview_with_times_and_zoom_link(self):
		cand = make_candidate(self.round.name, "900000401")
		cand.send_form()
		day = add_days(today(), 2)
		link = "https://zoom.us/j/1234567890?pwd=abc"
		for bad in (
			{
				"interview_start_time": "11:00",
				"interview_end_time": "10:30",
				"meeting_link": link,
			},  # end first
			{
				"interview_start_time": "10:00",
				"interview_end_time": "10:30",
				"meeting_link": "zoom.us/j/1",
			},  # no https
		):
			with self.assertRaises(frappe.ValidationError):
				cand.action_schedule_interview(day, **bad)
		with self.assertRaises(frappe.ValidationError):
			cand.action_schedule_interview(
				add_days(today(), -1), "10:00", "10:30", meeting_link=link
			)  # past date
		cand.action_schedule_interview(
			day, "10:00", "10:30", meeting_link=link, meeting_id="123 456 7890", meeting_passcode="abc"
		)
		cand.reload()
		self.assertEqual(
			(cand.status, cand.interview_time, str(cand.interview_start_time)[:5]),
			("Interview Scheduled", "10:00 - 10:30", "10:00"),
		)
		self.assertTrue(cand.interview_mail_sent_on)  # scheduling sends the mail
		msg = frappe.get_all(
			"Email Queue",
			filters={"reference_doctype": CANDIDATE, "reference_name": cand.name},
			fields=["message"],
			order_by="creation desc",
			limit=1,
		)[0].message
		import email

		body = "".join(
			part.get_payload(decode=True).decode()
			for part in email.message_from_string(msg).walk()
			if part.get_content_type() == "text/html"
		)
		for text in ("zoom.us/j/1234567890", "123 456 7890", "10:00 - 10:30", "Zoom"):
			self.assertIn(text, body)
		self.assertNotIn("Teams", body)
		# the candidate sees it on the portal's Interview tab
		frappe.set_user("Guest")
		iv = portal.get_portal_data(_tok(cand))["interview"]
		self.assertEqual(
			(iv["start"], iv["end"], iv["platform"], iv["meeting_link"]), ("10:00", "10:30", "Zoom", link)
		)

	def test_verifier_must_be_in_programme_team(self):
		users = frappe.get_all(
			"User", {"enabled": 1, "name": ["not in", ["Administrator", "Guest"]]}, pluck="name", limit=2
		)
		if len(users) < 2:
			self.skipTest("needs two users")
		ug_user, pg_user = users
		saved = ([r.user for r in self.round.interview_verifier_team], [])
		try:
			set_team(self.round, "interview_verifier_team", [{"user": ug_user}])
			cand = make_candidate(self.round.name, "900000501")
			cand.send_form()
			args = dict(
				meeting_link="https://zoom.us/j/111", interview_start_time="10:00", interview_end_time="10:30"
			)
			with self.assertRaises(frappe.ValidationError):
				cand.action_schedule_interview(
					add_days(today(), 2), verifier=pg_user, **args
				)  # LLM team member
			cand.action_schedule_interview(add_days(today(), 2), verifier=ug_user, **args)
			self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "verifier"), ug_user)
			# several verifiers (JSON list from the dialog); the first is the lead
			set_team(self.round, "interview_verifier_team", [{"user": ug_user}, {"user": pg_user}])
			cand.reload()
			cand.action_schedule_interview(
				add_days(today(), 2), verifier=frappe.as_json([pg_user, ug_user]), **args
			)
			cand.reload()
			self.assertEqual(
				([r.user for r in cand.interview_verifiers], cand.verifier), ([pg_user, ug_user], pg_user)
			)
			# bulk: the list survives the bulk parameters
			from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import bulk_action

			bulk_action(
				[cand.name],
				"schedule_interview",
				{"interview_date": add_days(today(), 3), "verifier": [ug_user], "send_mail": 0, **args},
			)
			cand.reload()
			self.assertEqual([r.user for r in cand.interview_verifiers], [ug_user])
			set_team(self.round, "interview_verifier_team", [{"user": ug_user}])
			cand.reload()
			self.assertEqual([o["value"] for o in cand.get_onload().get("verifier_team") or []] or None, None)
			cand.run_method("onload")
			self.assertEqual([o["value"] for o in cand.get_onload()["verifier_team"]], [ug_user])
			# round slots follow the same team
			self.round.append(
				"interview_slots",
				{
					"slot_date": add_days(today(), 3),
					"from_time": "10:00",
					"to_time": "11:00",
					"capacity": 2,
					"verifier": pg_user,
				},
			)
			with self.assertRaises(frappe.ValidationError):
				self.round.save()
		finally:
			set_team(self.round, "interview_verifier_team", [{"user": u} for u in saved[0]])

	def test_verifier_assignment_and_scoping(self):
		from slcm.admission.clat.verifiers import assign_verifiers, auto_assign, get_verifier_board

		users = []
		for i in (1, 2):
			email = f"clat_test_verifier{i}@example.com"
			_user(email, VERIFIER_ROLE, first_name=f"Test Verifier {i}")
			users.append(email)
		saved = [r.user for r in self.round.interview_verifier_team]
		try:
			set_team(self.round, "interview_verifier_team", [{"user": u} for u in users])
			a = make_candidate(self.round.name, "900000601", rank=1)
			b = make_candidate(self.round.name, "900000602", rank=2)
			c = make_candidate(self.round.name, "900000603", rank=3)
			for cand in (a, b, c):
				frappe.db.set_value(CANDIDATE, cand.name, "status", "Form Submitted")
			# manual assignment: a -> verifier 1 (with a Frappe assignment)
			assign_verifiers(frappe.as_json([a.name]), frappe.as_json([users[0]]))
			self.assertEqual(frappe.db.get_value(CANDIDATE, a.name, "verifier"), users[0])
			self.assertTrue(
				frappe.db.exists(
					"ToDo", {"reference_name": a.name, "allocated_to": users[0], "status": "Open"}
				)
			)
			# auto-assign: b and c go to the least-loaded verifier first (verifier 2, then verifier 1)
			res = auto_assign(self.round.name)
			self.assertEqual(res["assigned"], 2)
			self.assertEqual(frappe.db.get_value(CANDIDATE, b.name, "verifier"), users[1])
			board = {v["user"]: v for v in get_verifier_board(self.round.name)["verifiers"]}
			self.assertEqual((board[users[0]]["to_verify"], board[users[1]]["to_verify"]), (2, 1))
			# reassign a to verifier 2: verifier 1's assignment is closed
			assign_verifiers(frappe.as_json([a.name]), frappe.as_json([users[1]]))
			self.assertFalse(
				frappe.db.exists(
					"ToDo", {"reference_name": a.name, "allocated_to": users[0], "status": "Open"}
				)
			)
			# a verifier outside the team is refused
			res = assign_verifiers(frappe.as_json([a.name]), frappe.as_json(["Administrator"]))
			self.assertEqual(res["done"], 0)
			# scoping: verifier 2 sees a and b only, cannot open c, cannot assign
			frappe.set_user(users[1])
			self.assertEqual(
				set(frappe.get_list(CANDIDATE, {"admission_round": self.round.name}, pluck="name")),
				{a.name, b.name},
			)
			self.assertFalse(frappe.has_permission(CANDIDATE, "read", doc=c.name))
			self.assertTrue(frappe.has_permission(CANDIDATE, "write", doc=a.name))
			with self.assertRaises(frappe.PermissionError):
				assign_verifiers(frappe.as_json([a.name]), frappe.as_json([users[1]]))
		finally:
			frappe.set_user("Administrator")
			set_team(self.round, "interview_verifier_team", [{"user": u} for u in saved])

	def test_document_verifier_team_assignment_and_scoping(self):
		"""Document Verifiers are their own master list; one per candidate, notified, and (CLAT Document
		Verifier only) they see just their candidates."""
		from slcm.admission.clat.verifiers import assign_verifiers, auto_assign, get_verifier_board

		docv = _user("clat_test_docverifier@example.com", VERIFIER_ROLE)
		saved = [r.user for r in self.round.get("document_verifier_team") or []]
		try:
			set_team(self.round, "document_verifier_team", [{"user": docv}])
			a = make_candidate(self.round.name, "900000611", rank=1)
			b = make_candidate(self.round.name, "900000612", rank=2)
			for cand in (a, b):
				frappe.db.set_value(CANDIDATE, cand.name, "status", "Form Submitted")
			# outside the document team: refused on the form and in the bulk action
			doc = frappe.get_doc(CANDIDATE, a.name)
			doc.document_verifier = "Administrator"
			with self.assertRaises(frappe.ValidationError):
				doc.save()
			res = assign_verifiers(
				frappe.as_json([a.name]), frappe.as_json(["Administrator"]), kind="document"
			)
			self.assertEqual(res["done"], 0)
			# set on the form: assignment (ToDo) opened
			doc = frappe.get_doc(CANDIDATE, a.name)
			doc.document_verifier = docv
			doc.save()
			self.assertTrue(
				frappe.db.exists("ToDo", {"reference_name": a.name, "allocated_to": docv, "status": "Open"})
			)
			# auto-assign gives b the document verifier; the board counts both
			self.assertEqual(auto_assign(self.round.name, kind="document")["assigned"], 1)
			self.assertEqual(frappe.db.get_value(CANDIDATE, b.name, "document_verifier"), docv)
			board = get_verifier_board(self.round.name)
			self.assertEqual({v["user"]: v["to_verify"] for v in board["document_verifiers"]}, {docv: 2})
			self.assertFalse([c for c in board["document_waiting"] if c["name"] in (a.name, b.name)])
			# the interview side is separate: both still wait for an interview verifier
			self.assertTrue({a.name, b.name} <= {c["name"] for c in board["waiting"]})
			# scoping: the document verifier sees their two candidates and may mark documents
			frappe.set_user(docv)
			self.assertEqual(
				set(frappe.get_list(CANDIDATE, {"admission_round": self.round.name}, pluck="name")),
				{a.name, b.name},
			)
			self.assertTrue(frappe.has_permission(CANDIDATE, "write", doc=a.name))
			frappe.set_user("Administrator")
			# cleared on the form: the assignment closes
			doc = frappe.get_doc(CANDIDATE, a.name)
			doc.document_verifier = None
			doc.save()
			self.assertFalse(
				frappe.db.exists("ToDo", {"reference_name": a.name, "allocated_to": docv, "status": "Open"})
			)
		finally:
			frappe.set_user("Administrator")
			set_team(self.round, "document_verifier_team", [{"user": u} for u in saved])

	def test_reserved_category_documents_upload(self):
		# document names with "/" and brackets must still make valid file names
		cand = make_candidate(
			self.round.name, "900000033", category="OBC", allotted_category="EWS", horizontal_category="PWD*"
		)
		cand.send_form()
		frappe.set_user("Guest")
		self.assertEqual(fill_and_submit(cand)["profile"]["status"], "Form Submitted")
		cand.reload()
		for d in cand.documents:
			if d.is_mandatory:
				# identical content is stored once by Frappe, so the name may come from an earlier upload
				# of the same PDF in this run; what matters is a safe name and this candidate's own File row
				self.assertRegex(d.file, r"^/private/files/[0-9]+_[a-z0-9_]+\.pdf$")
				self.assertTrue(
					frappe.db.exists(
						"File",
						{"file_url": d.file, "attached_to_doctype": CANDIDATE, "attached_to_name": cand.name},
					),
					d.document_type,
				)

	def test_portal_remove_document(self):
		"""The candidate takes a wrong upload back: before submission only, never a verified one,
		and the file moves to Earlier Uploads (nothing is deleted)."""
		frappe.db.set_single_value("CLAT Admission Settings", "allow_edit_after_submit", 0)
		cand = make_candidate(self.round.name, "900000036")
		cand.send_form()
		frappe.set_user("Guest")
		tok = _tok(cand)
		row = next(d for d in portal.get_portal_data(tok)["documents"] if d["is_mandatory"])
		self.assertFalse(row["can_remove"])  # nothing uploaded yet
		with self.assertRaises(frappe.ValidationError):
			portal.remove_document(tok, row["document_type"])
		with self.assertRaises(frappe.ValidationError):
			portal.remove_document(tok, "No such document")

		portal.upload_document(tok, row["document_type"], "doc.pdf", PDF)
		doc = lambda data: next(d for d in data["documents"] if d["document_type"] == row["document_type"])  # noqa: E731
		self.assertTrue(doc(portal.get_portal_data(tok))["can_remove"])
		cand.reload()
		file_url = next(d.file for d in cand.documents if d.document_type == row["document_type"])

		data = portal.remove_document(tok, row["document_type"])
		self.assertFalse(doc(data)["uploaded"])
		self.assertFalse(doc(data)["can_remove"])
		cand.reload()
		removed = next(d for d in cand.documents if d.document_type == row["document_type"])
		self.assertFalse(removed.file)
		self.assertEqual(removed.verification_status, "Pending")
		self.assertIn(
			file_url, [h.file for h in cand.document_history if h.document_type == row["document_type"]]
		)
		self.assertTrue(frappe.db.exists("File", {"file_url": file_url}))  # kept for the audit trail

		# a document the office has verified stays
		portal.upload_document(tok, row["document_type"], "doc.pdf", PDF)
		frappe.db.set_value(
			"CLAT Candidate Document",
			{"parent": cand.name, "document_type": row["document_type"]},
			"verification_status",
			"Verified",
		)
		self.assertFalse(doc(portal.get_portal_data(tok))["can_remove"])
		with self.assertRaises(frappe.ValidationError):
			portal.remove_document(tok, row["document_type"])
		frappe.db.set_value(
			"CLAT Candidate Document",
			{"parent": cand.name, "document_type": row["document_type"]},
			"verification_status",
			"Pending",
		)

		# submitted (no edits after submit): closed
		fill_and_submit(frappe.get_doc(CANDIDATE, cand.name))
		tok = _tok(cand)  # fill_and_submit logs in again
		self.assertFalse(any(d["can_remove"] for d in portal.get_portal_data(tok)["documents"]))
		with self.assertRaises(frappe.ValidationError):
			portal.remove_document(tok, row["document_type"])

		# sent back for correction: only a corrected copy can be uploaded, nothing removed
		frappe.db.set_value(
			CANDIDATE, cand.name, {"status": "Returned for Correction", "portal_open_for_corrections": 1}
		)
		self.assertFalse(any(d["can_remove"] for d in portal.get_portal_data(tok)["documents"]))
		with self.assertRaises(frappe.ValidationError):
			portal.remove_document(tok, row["document_type"])

	def test_form_read_only_after_submit(self):
		frappe.db.set_single_value("CLAT Admission Settings", "allow_edit_after_submit", 0)
		cand = make_candidate(self.round.name, "900000034")
		cand.send_form()
		cand.db_set("portal_open_for_corrections", 1)  # the office allowed a late form
		frappe.set_user("Guest")
		fill_and_submit(frappe.get_doc(CANDIDATE, cand.name))
		data = portal.get_portal_data(_tok(cand))
		self.assertEqual(data["profile"]["status"], "Form Submitted")
		self.assertFalse(data["editable"])  # read-only again, late-submission switch closed
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(_tok(cand), {"city": "Changed"}, 0)
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "portal_open_for_corrections"), 0)

	def test_corrections_only_documents_sent_back(self):
		# the corrected form is read-only again; editing after submit is a site setting (restored in tearDownClass)
		frappe.db.set_single_value("CLAT Admission Settings", "allow_edit_after_submit", 0)
		cand = make_candidate(self.round.name, "900000035")
		cand.send_form()
		frappe.set_user("Guest")
		fill_and_submit(frappe.get_doc(CANDIDATE, cand.name))
		frappe.set_user("Administrator")
		cand.reload()
		photo = next(d for d in cand.documents if d.document_type.startswith("Passport-size"))
		photo.verification_status = "Not Verified"
		photo.remarks = "Photo is blurred"
		cand.save_as_system()
		cand.request_documents()
		approve_corrections(cand)

		frappe.set_user("Guest")
		data = portal.get_portal_data(_tok(cand))
		self.assertTrue(data["corrections_only"])
		open_docs = [d["document_type"] for d in data["documents"] if d["can_upload"]]
		self.assertEqual(open_docs, [photo.document_type])
		with self.assertRaises(frappe.ValidationError):  # not sent back: locked
			portal.upload_document(_tok(cand), "Class X Marksheet", "x.pdf", PDF)
		portal.save_form(_tok(cand), {"city": "Changed"}, 0)  # form fields are ignored
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "city"), "Pune")
		with self.assertRaises(frappe.ValidationError):  # not re-uploaded yet
			portal.save_form(_tok(cand), {}, 1)

		portal.upload_document(_tok(cand), photo.document_type, "photo.pdf", PDF)
		data = portal.save_form(_tok(cand), {}, 1)
		self.assertEqual(data["profile"]["status"], "Form Submitted")  # back in the verification queue
		self.assertTrue(data["corrections_submitted"])
		self.assertFalse(data["editable"])
		self.assertIsNone(data["deficiency"])
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.get_value(CANDIDATE, cand.name, "corrections_received_mail_sent_on"))
		self.assertTrue(frappe.db.exists("Email Queue Recipient", {"recipient": "clat-office@example.com"}))

	def test_reupload_keeps_the_original_document(self):
		"""Returned for Correction: the re-upload is stored next to the original, never over it."""
		import io

		from pypdf import PdfWriter

		w = PdfWriter()
		w.add_blank_page(width=300, height=420)  # other content than PDF: a really new file
		buf = io.BytesIO()
		w.write(buf)
		corrected = "data:application/pdf;base64," + base64.b64encode(buf.getvalue()).decode()

		cand = make_candidate(self.round.name, "900000097")
		cand.send_form()
		frappe.set_user("Guest")
		fill_and_submit(frappe.get_doc(CANDIDATE, cand.name))
		frappe.set_user("Administrator")
		cand.reload()
		photo = next(d for d in cand.documents if d.document_type.startswith("Passport-size"))
		original = photo.file
		photo.verification_status = "Not Verified"
		photo.remarks = "Photo is blurred"
		cand.save_as_system()
		cand.request_documents()
		approve_corrections(cand)

		frappe.set_user("Guest")
		portal.upload_document(_tok(cand), photo.document_type, "photo.pdf", corrected)
		frappe.set_user("Administrator")
		cand.reload()
		row = next(d for d in cand.documents if d.document_type == photo.document_type)
		self.assertNotEqual(row.file, original)
		self.assertIn("_v2.", row.file)
		self.assertEqual(row.verification_status, "Pending")
		self.assertEqual(len(cand.document_history), 1)
		h = cand.document_history[0]
		self.assertEqual(
			(h.document_type, h.version, h.file, h.verification_status, h.remarks),
			(photo.document_type, 1, original, "Returned for Correction", "Photo is blurred"),
		)
		# both files are still attached to the candidate
		for url in (original, row.file):
			self.assertTrue(
				frappe.db.exists(
					"File", {"file_url": url, "attached_to_doctype": CANDIDATE, "attached_to_name": cand.name}
				)
			)
		# neither can be deleted while the candidate exists
		for url in (original, row.file):
			f = frappe.db.get_value(
				"File", {"file_url": url, "attached_to_doctype": CANDIDATE, "attached_to_name": cand.name}
			)
			with self.assertRaises(frappe.ValidationError):
				frappe.delete_doc("File", f)
		# the history cannot be rewritten from the desk / API
		cand.document_history[0].file = "/private/files/other.pdf"
		cand.save()
		cand.reload()
		self.assertEqual(cand.document_history[0].file, original)
		cand.set("document_history", [])
		cand.save()
		cand.reload()
		self.assertEqual([h.file for h in cand.document_history], [original])

	def test_form_received_mail_and_view_document(self):
		cand = make_candidate(self.round.name, "900000036")
		cand.send_form()
		frappe.set_user("Guest")
		fill_and_submit(frappe.get_doc(CANDIDATE, cand.name))
		portal.view_document(_tok(cand), "Class X Marksheet")
		self.assertEqual(frappe.response.content_type, "application/pdf")
		self.assertEqual(frappe.response.display_content_as, "inline")
		self.assertTrue(frappe.response.filecontent.startswith(b"%PDF"))
		portal.view_document(_tok(cand), "Class X Marksheet", download=1)
		self.assertEqual(frappe.response.display_content_as, "attachment")
		with self.assertRaises(frappe.DoesNotExistError):  # optional row, nothing uploaded
			portal.view_document(_tok(cand), "Any other relevant document")
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.get_value(CANDIDATE, cand.name, "form_received_mail_sent_on"))

	def test_portal_closed_after_deadline(self):
		cand = make_candidate(self.round.name, "900000031")
		cand.send_form()
		self.round.db_set("form_deadline", add_to_date(now_datetime(), hours=-1))
		frappe.clear_document_cache("CLAT Admission Round", self.round.name)
		frappe.set_user("Guest")
		self.assertFalse(portal.get_portal_data(_tok(cand))["editable"])
		with self.assertRaises(frappe.ValidationError):
			portal.save_form(_tok(cand), {"gender": "Male"}, 0)

	def test_karnataka_needs_seven_years(self):
		cand = make_candidate(self.round.name, "900000032", allotted_category="KA-Students")
		cand.send_form()
		frappe.set_user("Guest")
		portal.save_form(
			_tok(cand),
			{
				"schooling": [
					{
						"institution_name": "School A",
						"city": "Mysuru",
						"year_of_joining": 2018,
						"year_of_leaving": 2022,
					}
				]
			},
			0,
		)
		with self.assertRaises(frappe.ValidationError):
			fill_and_submit(frappe.get_doc(CANDIDATE, cand.name))

	# ------------------------------------------------------------------ interview and verification
	def test_slots_fill_in_rank_order_up_to_capacity(self):
		names = []
		for i, rank in enumerate((30, 10, 20)):
			c = make_candidate(self.round.name, f"90000004{i}", rank=rank)
			c.db_set({"status": "Form Submitted", "form_submitted_on": now_datetime()})
			names.append(c.name)
		res = self.round.assign_interview_slots(send_mail=0)
		self.assertEqual((res["assigned"], res["unassigned"]), (2, 1))
		first = frappe.get_doc(CANDIDATE, names[1])  # rank 10
		self.assertEqual(
			(first.status, first.interview_time, first.meeting_id),
			("Interview Scheduled", "11:00 - 12:00", "123"),
		)
		self.assertFalse(frappe.db.get_value(CANDIDATE, names[0], "interview_date"))  # rank 30 waits

	def test_slots_skip_past_and_linkless_and_reslot(self):
		self.round.append(
			"interview_slots",
			{
				"slot_date": add_days(today(), -1),
				"from_time": "11:00:00",
				"to_time": "12:00:00",
				"capacity": 5,
				"meeting_link": "https://teams.microsoft.com/l/old",
			},
		)
		self.round.append(
			"interview_slots",
			{
				"slot_date": add_days(today(), 2),
				"from_time": "11:00:00",
				"to_time": "12:00:00",
				"capacity": 5,
			},
		)  # no Teams link
		self.round.save(ignore_permissions=True)
		missed = make_candidate(self.round.name, "900000045", rank=1)
		missed.db_set(
			{
				"status": "Interview Scheduled",
				"form_submitted_on": now_datetime(),
				"interview_date": add_days(today(), -1),
				"interview_time": "11:00 - 12:00",
			}
		)
		res = self.round.assign_interview_slots(send_mail=0, reslot_missed=1)
		self.assertEqual(res["assigned"], 1)
		self.assertEqual(len(res["skipped_slots"]), 2)  # yesterday's and the one without a link
		missed.reload()
		self.assertEqual(
			(str(missed.interview_date), missed.meeting_id, missed.interview_status),
			(add_days(today(), 1), "123", "Rescheduled"),
		)

	def test_slot_times_whole_minutes_and_min_length(self):
		self.round.interview_slots[0].from_time = "13:02:08"
		self.round.interview_slots[0].to_time = "15:02:03"
		self.round.save(ignore_permissions=True)
		self.assertEqual(
			(str(self.round.interview_slots[0].from_time), str(self.round.interview_slots[0].to_time)),
			("13:02:00", "15:02:00"),
		)
		self.round.interview_slots[0].to_time = "13:04:00"
		with self.assertRaises(frappe.ValidationError):
			self.round.save(ignore_permissions=True)

	def test_cancel_interview_back_to_queue(self):
		c = make_candidate(self.round.name, "900000046", rank=2)
		c.db_set({"status": "Form Submitted", "form_submitted_on": now_datetime()})
		self.round.assign_interview_slots(send_mail=0)
		c.reload()
		self.assertEqual(c.status, "Interview Scheduled")
		c.cancel_interview("Candidate unwell")
		c.reload()
		self.assertEqual((c.status, c.interview_date, c.meeting_id), ("Form Submitted", None, None))
		waiting = [w.name for w in self.round.get_interview_schedule()["waiting"]]
		self.assertIn(c.name, waiting)
		# clearing the date by hand gives the same result
		self.round.assign_interview_slots(send_mail=0)
		c.reload()
		c.interview_date = None
		c.save_as_system()
		self.assertEqual(c.status, "Form Submitted")

	def test_verification_outcomes(self):
		cand = make_candidate(self.round.name, "900000050")
		cand.send_form()
		fill_and_submit(cand)
		cand.reload()

		ews = next(d for d in cand.documents if d.file)
		ews.verification_status = "Not Verified"
		ews.remarks = "EWS certificate older than one year"
		cand.save_as_system()
		cand.record_verification(
			"Returned for Correction", deficiency_details="EWS certificate older than one year"
		)
		self.assertEqual(cand.status, "Correction Review")
		self.assertFalse(cand.deficiency_mail_sent_on)  # nothing to the candidate before the second check
		approve_corrections(cand)
		self.assertEqual((cand.status, cand.portal_open_for_corrections), ("Returned for Correction", 1))
		self.assertTrue(cand.deficiency_mail_sent_on)

		frappe.set_user("Guest")
		portal.upload_document(_tok(cand), ews.document_type, "ews.pdf", PDF)
		portal.save_form(_tok(cand), {}, 1)  # re-submits corrections
		frappe.set_user("Administrator")
		cand.reload()
		self.assertEqual(cand.portal_open_for_corrections, 0)

		cand.record_verification("Verified")
		self.assertEqual(cand.status, "Provisionally Verified")
		self.assertTrue(all(d.verification_status == "Verified" for d in cand.documents if d.is_mandatory))
		self.assertTrue(cand.acceptance_mail_sent_on)

		# no fee link before the team has checked the Consortium fee
		with self.assertRaises(frappe.ValidationError):
			cand.send_fee_link()
		cand.reload()
		with self.assertRaises(frappe.ValidationError):
			cand.mark_provisionally_accepted(add_days(today(), 2))  # a future payment date
		cand.reload()
		cand.mark_provisionally_accepted(add_days(today(), -1))
		self.assertEqual(cand.status, "Provisionally Accepted")
		self.assertEqual(
			(cand.confirmation_fee_paid, str(cand.confirmation_fee_paid_on)), (1, str(add_days(today(), -1)))
		)
		with self.assertRaises(frappe.ValidationError):
			cand.mark_provisionally_accepted()  # only from Provisionally Verified

	def test_verify_several_documents_at_once(self):
		cand = make_candidate(self.round.name, "900000057")
		cand.send_form()
		fill_and_submit(cand)
		cand.reload()
		uploaded = [d for d in cand.documents if d.file]
		self.assertGreaterEqual(len(uploaded), 3)
		one, two, three = uploaded[:3]
		with self.assertRaises(frappe.ValidationError):  # nothing ticked
			cand.action_verify_documents([])
		with self.assertRaises(frappe.ValidationError):  # a row of another record
			cand.action_verify_documents([one.name, "not-a-row"])
		cand.reload()
		empty = next((d for d in cand.documents if not d.file), None)
		if empty:
			with self.assertRaises(frappe.ValidationError):  # nothing uploaded to verify
				cand.action_verify_documents([one.name, empty.name])
			cand.reload()

		self.assertEqual(cand.action_verify_documents([one.name, two.name, one.name]), 2)
		cand.reload()
		status = {d.name: d.verification_status for d in cand.documents}
		self.assertEqual(
			(status[one.name], status[two.name], status[three.name]), ("Verified", "Verified", "Pending")
		)

		# a stale page that still ticks an already decided document changes nothing
		with self.assertRaises(frappe.ValidationError):
			cand.action_verify_documents([two.name, three.name])
		cand.reload()
		self.assertEqual({d.name: d.verification_status for d in cand.documents}[three.name], "Pending")

		# needs write permission on the candidate
		frappe.set_user(_user("clat-no-write@example.com"))
		try:
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc(CANDIDATE, cand.name).action_verify_documents([three.name])
		finally:
			frappe.set_user("Administrator")

	def test_correction_review_second_check(self):
		"""Verifier marks Not Verified -> Correction Review (nothing to the candidate) -> another person
		with CLAT Correction Reviewer approves / rejects each document -> mail; every decision logged."""
		from slcm.admission.clat import office

		cand = make_candidate(self.round.name, "900000056")
		cand.send_form()
		fill_and_submit(cand)
		cand.reload()
		photo, marks = [d for d in cand.documents if d.file][:2]
		with self.assertRaises(frappe.ValidationError):  # nothing marked Not Verified: nothing to ask
			cand.request_documents()
		cand.reload()
		cand.action_set_document_status(photo.name, "Not Verified", "Photo is blurred")
		cand.action_set_document_status(marks.name, "Not Verified", "Wrong year")
		cand.reload()
		with self.assertRaises(frappe.ValidationError):  # Verified with documents Not Verified
			cand.record_verification("Verified")
		cand.reload()
		cand.record_verification("Returned for Correction")
		self.assertEqual((cand.status, cand.portal_open_for_corrections), ("Correction Review", 0))
		self.assertEqual(cand.correction_requested_by, "Administrator")
		self.assertFalse(cand.deficiency_mail_sent_on)

		# the candidate sees neither the internal stage nor the verifier's comments
		frappe.set_user("Guest")
		data = portal.get_portal_data(_tok(cand))
		self.assertEqual(data["profile"]["status"], "Form Submitted")
		row = next(d for d in data["documents"] if d["document_type"] == photo.document_type)
		self.assertEqual((row["verification_status"], row["remarks"]), ("Pending", None))
		self.assertIsNone(data["deficiency"])
		frappe.set_user("Administrator")

		# while with the reviewer, the documents stay as they are
		with self.assertRaises(frappe.ValidationError):
			cand.action_set_document_status(photo.name, "Verified")
		cand.reload()
		decisions = [
			{"row": photo.name, "decision": "Approved"},
			{"row": marks.name, "decision": "Rejected", "note": "The year is right: check again"},
		]
		# not the person who asked (a reviewer who asked needs a second reviewer) ...
		from slcm.admission.clat.permissions import may_review_own_request

		asked_by = cand.correction_requested_by
		cand.db_set("correction_requested_by", REVIEWER)
		frappe.set_user(_user(REVIEWER, "CLAT Correction Reviewer"))
		self.assertFalse(may_review_own_request())
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(CANDIDATE, cand.name).review_corrections(decisions)
		frappe.set_user("Administrator")
		cand.db_set("correction_requested_by", asked_by)
		# ... except the site's administrators (admin override)
		self.assertTrue(may_review_own_request("Administrator"))
		self.assertTrue(office.get_boot()["can"]["review_own_corrections"])
		# not someone without the reviewer role
		frappe.set_user(_user("clat-officer@example.com", "Admission Officer"))
		self.assertFalse(office.get_boot()["can"]["review_corrections"])
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(CANDIDATE, cand.name).action_review_corrections(decisions)
		frappe.set_user(_user(REVIEWER, "CLAT Correction Reviewer"))
		self.assertTrue(office.get_boot()["can"]["review_corrections"])
		doc = frappe.get_doc(CANDIDATE, cand.name)
		with self.assertRaises(frappe.ValidationError):  # every document needs a decision
			doc.action_review_corrections(decisions[:1])
		with self.assertRaises(frappe.ValidationError):  # a rejection says why
			doc.action_review_corrections([decisions[0], {"row": marks.name, "decision": "Rejected"}])
		doc.action_review_corrections(decisions)
		frappe.set_user("Administrator")

		cand.reload()
		self.assertEqual((cand.status, cand.portal_open_for_corrections), ("Returned for Correction", 1))
		self.assertTrue(cand.deficiency_mail_sent_on)  # mailed only now
		rows = {d.name: d for d in cand.documents}
		self.assertEqual(
			(rows[photo.name].verification_status, rows[photo.name].correction_requested),
			("Returned for Correction", 1),
		)
		self.assertEqual(
			(
				rows[marks.name].verification_status,
				rows[marks.name].correction_requested,
				rows[marks.name].remarks,
			),
			("Pending", 0, "Reviewer: The year is right: check again"),
		)
		self.assertIn("Photo is blurred", cand.deficiency_details)
		self.assertNotIn("Wrong year", cand.deficiency_details)
		log = sorted(
			(r.document_type, r.decision, r.verifier_remarks, r.reviewed_by, r.requested_by)
			for r in cand.correction_reviews
		)
		self.assertEqual(
			log,
			sorted(
				[
					(photo.document_type, "Approved", "Photo is blurred", REVIEWER, "Administrator"),
					(marks.document_type, "Rejected", "Wrong year", REVIEWER, "Administrator"),
				]
			),
		)
		# the audit trail cannot be rewritten or removed
		cand.correction_reviews[0].decision = (
			"Rejected" if cand.correction_reviews[0].decision == "Approved" else "Approved"
		)
		cand.save()
		cand.reload()
		self.assertEqual(sorted(r.decision for r in cand.correction_reviews), ["Approved", "Rejected"])
		cand.set("correction_reviews", [])
		cand.save()
		cand.reload()
		self.assertEqual(len(cand.correction_reviews), 2)
		# a document is never returned outside the review (desk grid / API)
		row = next(d for d in cand.documents if d.name == marks.name)
		row.verification_status = "Returned for Correction"
		with self.assertRaises(frappe.ValidationError):
			cand.save()

		# all rejected: back to the verifier, nothing mailed
		other = make_candidate(self.round.name, "900000057")
		other.send_form()
		fill_and_submit(other)
		other.reload()
		d = next(x for x in other.documents if x.file)
		other.action_set_document_status(d.name, "Not Verified", "Unclear")
		other.reload()
		other.request_documents()
		frappe.set_user(REVIEWER)
		frappe.get_doc(CANDIDATE, other.name).review_corrections(
			[{"row": d.name, "decision": "Rejected", "note": "Readable"}]
		)
		frappe.set_user("Administrator")
		other.reload()
		self.assertEqual((other.status, other.document_verification_status), ("Form Submitted", "Pending"))
		self.assertFalse(other.deficiency_mail_sent_on)
		self.assertFalse(other.deficiency_details)
		self.assertEqual([r.decision for r in other.correction_reviews], ["Rejected"])

	def test_return_document_per_row(self):
		"""Office app row action: mark (send_now=0) or mark and send to the reviewer in one step."""
		cand = make_candidate(self.round.name, "900000058")
		cand.send_form()
		fill_and_submit(cand)
		cand.reload()
		one, two = [d for d in cand.documents if d.file][:2]
		with self.assertRaises(frappe.ValidationError):  # a comment is required
			cand.action_return_document(one.name, "")
		cand.reload()
		cand.action_return_document(one.name, "Blurred", 0)  # only marked: still with the verifier
		cand.reload()
		self.assertEqual(cand.status, "Form Submitted")
		self.assertEqual(
			next(d for d in cand.documents if d.name == one.name).verification_status, "Not Verified"
		)
		cand.action_return_document(two.name, "Wrong name", 1)  # the last one sends both
		cand.reload()
		self.assertEqual(cand.status, "Correction Review")
		self.assertEqual({d.name for d in cand.rows_for_correction()}, {one.name, two.name})
		self.assertFalse(cand.deficiency_mail_sent_on)

		# after verification a document can still be returned: the stage stays, only the documents go back
		late = self._accepted("900000059")
		row = next(d for d in late.documents if d.file)
		late.action_return_document(row.name, "Marks do not match the original", 1)
		late.reload()
		self.assertEqual(late.status, "Provisionally Accepted")
		self.assertEqual(late.document_verification_status, "Correction Review")
		approve_corrections(late)
		self.assertEqual(late.status, "Provisionally Accepted")
		self.assertEqual(late.document_verification_status, "Returned for Correction")
		self.assertTrue(late.portal_open_for_corrections)
		self.assertTrue(late.deficiency_mail_sent_on)
		# the candidate uploads a new copy and submits: stage kept, the verifier checks it again
		d = next(x for x in late.documents if x.name == row.name)
		d.file, d.verification_status = "/private/files/late-corrected.pdf", "Pending"
		late.save_as_system()
		late.submit_form()
		late.reload()
		self.assertEqual(late.status, "Provisionally Accepted")
		self.assertEqual(late.document_verification_status, "Pending")
		self.assertFalse(late.portal_open_for_corrections)

	def test_other_documents_checked_during_review(self):
		"""While one document is with the reviewer the others can still be verified, but neither the
		document under review nor a new return can change until the review is done."""
		cand = make_candidate(self.round.name, "900000061")
		cand.send_form()
		fill_and_submit(cand)
		cand.reload()
		one, two = [d for d in cand.documents if d.file][:2]
		cand.action_return_document(one.name, "Blurred", 1)
		cand.reload()
		self.assertEqual(cand.status, "Correction Review")
		cand.action_set_document_status(two.name, "Verified")
		cand.reload()
		self.assertEqual(
			next(d for d in cand.documents if d.name == two.name).verification_status, "Verified"
		)
		for row, status in ((one.name, "Pending"), (two.name, "Not Verified")):
			frappe.db.savepoint("during_review")
			with self.assertRaises(frappe.ValidationError):
				cand.reload()
				cand.action_set_document_status(row, status, "x")
			frappe.db.rollback(save_point="during_review")

	def test_correction_reviewers_per_round(self):
		"""Round → Correction Reviewers: only the round's list may review; saving gives the role;
		the request opens a to-do for them, the review closes it."""
		listed = _user("clat-listed-reviewer@example.com", "Admission Officer")
		set_team(self.round, "correction_reviewer_team", [{"user": listed}])
		try:
			self.assertIn("CLAT Correction Reviewer", frappe.get_roles(listed))
			cand = make_candidate(self.round.name, "900000060")
			cand.send_form()
			fill_and_submit(cand)
			cand.reload()
			row = next(d for d in cand.documents if d.file)
			cand.action_return_document(row.name, "Blurred", 1)
			todo = {"reference_type": CANDIDATE, "reference_name": cand.name, "allocated_to": listed}
			self.assertTrue(frappe.db.exists("ToDo", {**todo, "status": "Open"}))
			# REVIEWER has the role but is not on the BA LLB list
			with self.assertRaises(frappe.PermissionError):
				approve_corrections(cand)
			frappe.set_user(listed)
			try:
				doc = frappe.get_doc(CANDIDATE, cand.name)
				doc.review_corrections(
					[{"row": d.name, "decision": "Approved"} for d in doc.rows_for_correction()]
				)
			finally:
				frappe.set_user("Administrator")
			cand.reload()
			self.assertEqual(cand.status, "Returned for Correction")
			self.assertFalse(frappe.db.exists("ToDo", {**todo, "status": "Open"}))
		finally:
			set_team(self.round, "correction_reviewer_team", [])

	def test_ask_for_documents_before_submission(self):
		cand = make_candidate(self.round.name, "900000055")
		with self.assertRaises(frappe.ValidationError):
			cand.request_documents("x")  # Allotted: the form has not even been sent
		cand.send_form()
		admit = next(d for d in cand.documents if d.document_type.startswith("CLAT Admit Card"))
		admit.verification_status = "Not Verified"
		admit.remarks = "Invigilator signature missing"
		cand.save_as_system()

		text = cand.deficiency_suggestion()
		self.assertIn("Invigilator signature missing", text)
		self.assertIn("Class X Marksheet: not uploaded yet", text)

		cand.request_documents()  # no text given: the suggestion is used
		approve_corrections(cand)
		self.assertEqual((cand.status, cand.portal_open_for_corrections), ("Returned for Correction", 1))
		self.assertIn("Invigilator signature missing", cand.deficiency_details)
		self.assertTrue(cand.deficiency_mail_sent_on)

		frappe.set_user("Guest")
		data = portal.get_portal_data(_tok(cand))
		self.assertTrue(data["editable"])
		row = next(d for d in data["documents"] if d["document_type"] == admit.document_type)
		self.assertEqual(row["remarks"], "Invigilator signature missing")
		other = next(d for d in data["documents"] if d["document_type"] == "Class X Marksheet")
		self.assertIsNone(other["remarks"])  # office remarks only for documents sent back
		portal.upload_document(_tok(cand), admit.document_type, "admit.pdf", PDF)
		row = next(
			d
			for d in portal.get_portal_data(_tok(cand))["documents"]
			if d["document_type"] == admit.document_type
		)
		self.assertEqual((row["verification_status"], row["remarks"]), ("Pending", None))

	# ------------------------------------------------------------------ fee, payment, reporting, student
	def _accepted(self, admit):
		cand = make_candidate(self.round.name, admit)
		cand.send_form()
		fill_and_submit(cand)
		cand.reload()
		cand.record_verification("Verified")
		cand.mark_provisionally_accepted()
		return cand

	def _send_transfer(self, cand, utr, amount):
		frappe.set_user("Guest")
		try:
			return portal.submit_offline_payment(
				_tok(cand),
				{
					"payment_date": today(),
					"utr": utr,
					"amount": amount,
					"account_holder_name": "Ravi Kumar",
					"bank_name": "SBI",
					"ifsc": "SBIN0001234",
				},
				"proof.pdf",
				PDF,
			)
		finally:
			frappe.set_user("Administrator")

	def test_fee_paid_in_parts_by_bank_transfer(self):
		"""A candidate pays in parts: several transfers, each checked by the office; the fee is booked
		as paid when the accepted ones reach the Net Fee Payable."""
		from slcm.admission.report.clat_outstanding_fee.clat_outstanding_fee import execute as outstanding

		cand = self._accepted("900000074")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "PARTUTR%"]})
		net = cand.net_fee_payable
		first, rest = 100000, net - 100000

		data = self._send_transfer(cand, "PARTUTR0001", first)
		fee = data["fee"]
		self.assertEqual((fee["offline"]["pending"], fee["offline"]["can_send"]), (first, rest))
		self.assertTrue(fee["can_submit_offline"])  # another transfer while the first is checked
		self.assertFalse(fee["can_pay"])  # no online payment on top of a transfer awaiting approval
		with self.assertRaisesRegex(frappe.ValidationError, "more than the fee still to be covered"):
			self._send_transfer(cand, "PARTUTR0002", rest + 1000)

		# the office accepts the first part: not paid yet, balance due
		one = frappe.get_doc("CLAT Offline Payment", {"utr": "PARTUTR0001"})
		pos = one.fee_position()
		self.assertEqual((pos["completes"], pos["balance_after"]), (False, rest))
		res = one.accept(send_mail=0)
		self.assertEqual((res["complete"], res["balance"]), (False, rest))
		cand.reload()
		self.assertEqual(
			(cand.university_fee_status, cand.status, cand.offline_received),
			("Pending", "Fee Pending", first),
		)
		self.assertFalse(cand.receipt_number)
		frappe.set_user("Guest")
		fee = portal.get_portal_data(_tok(cand))["fee"]
		frappe.set_user("Administrator")
		self.assertEqual((fee["offline"]["accepted"], fee["offline"]["balance"]), (first, rest))
		self.assertFalse(fee["can_pay"])
		self.assertIn("by bank transfer", fee["reason"])
		row = next(
			r for r in outstanding({"admission_round": self.round.name})[1] if r["student_id"] == cand.name
		)
		self.assertEqual((row["received"], row["balance"]), (first, rest))

		# the office's own "Record offline payment" can't book a part as the whole fee
		with self.assertRaisesRegex(frappe.ValidationError, "leaves"):
			cand.action_record_offline_payment(rest - 1000, "NEFT-X", send_mail=0)

		# second part: completes the fee
		self._send_transfer(cand, "PARTUTR0003", rest)
		two = frappe.get_doc("CLAT Offline Payment", {"utr": "PARTUTR0003"})
		self.assertTrue(two.fee_position()["completes"])
		res = two.accept(send_mail=0)
		self.assertTrue(res["complete"])
		cand.reload()
		self.assertEqual(
			(cand.university_fee_status, cand.status, cand.fee_paid_amount, cand.payment_mode),
			("Paid", "Fee Paid", net, "Offline"),
		)
		self.assertEqual(cand.payment_reference, "PARTUTR0001, PARTUTR0003")
		self.assertEqual(cand.payment_bank, "SBI")
		self.assertTrue(cand.receipt_number)
		frappe.set_user("Guest")
		fee = portal.get_portal_data(_tok(cand))["fee"]
		frappe.set_user("Administrator")
		self.assertFalse(fee["can_submit_offline"])

		# details accepted after the fee is paid would book it twice: refused (reject them instead)
		extra = frappe.get_doc(
			{
				"doctype": "CLAT Offline Payment",
				"candidate": cand.name,
				"payment_date": today(),
				"utr": "PARTUTR0009",
				"amount": 5000,
				"account_holder_name": "Ravi",
				"bank_name": "SBI",
				"ifsc": "SBIN0001234",
				"proof": one.proof,
			}
		).insert(ignore_permissions=True)
		self.assertTrue(extra.fee_position()["already_paid"])
		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			extra.accept(send_mail=0)

	def test_record_offline_payment_counts_accepted_parts(self):
		"""Finance records the rest of a fee paid partly by accepted transfers: both make up the fee."""
		cand = self._accepted("900000075")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "RESTUTR%"]})
		self._send_transfer(cand, "RESTUTR0001", 60000)
		frappe.get_doc("CLAT Offline Payment", {"utr": "RESTUTR0001"}).accept(send_mail=0)
		cand.reload()
		cand.action_record_offline_payment(
			cand.net_fee_payable - 60000, "NEFT-REST", send_mail=0, bank="HDFC"
		)
		cand.reload()
		self.assertEqual((cand.university_fee_status, cand.fee_paid_amount), ("Paid", cand.net_fee_payable))
		self.assertEqual((cand.payment_reference, cand.payment_bank), ("RESTUTR0001, NEFT-REST", "SBI, HDFC"))
		# correcting the transfer later swaps only its details; the directly recorded balance stays
		part = frappe.get_doc("CLAT Offline Payment", {"utr": "RESTUTR0001"})
		part.update({"utr": "RESTUTR0009", "bank_name": "Canara", "amount": 61000}).save()
		cand.reload()
		self.assertEqual(
			(cand.payment_reference, cand.payment_bank, cand.fee_paid_amount),
			("RESTUTR0009, NEFT-REST", "Canara, HDFC", cand.net_fee_payable + 1000),
		)
		part.reload()
		part.amount = 50000  # the direct part does not cover the rest: unpaid again, noted on the candidate
		part.save()
		cand.reload()
		self.assertEqual(
			(cand.university_fee_status, cand.offline_received, cand.payment_reference),
			("Pending", 50000, None),
		)
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{"reference_name": cand.name, "content": ["like", "%NEFT-REST%set back to unpaid%"]},
			)
		)

	def test_office_corrects_offline_payment_details(self):
		"""Admission Admin corrects a candidate's bank transfer details while it is open; other staff
		can't; after Accept the corrections reach the booked fee; the office app never creates, deletes
		or bulk-edits them."""
		from slcm.admission.clat import office

		cand = self._accepted("900000065")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "HDFC0000FIX%"]})
		form = {
			"payment_date": today(),
			"utr": "HDFC0000FIX111",
			"amount": cand.net_fee_payable - 1,
			"account_holder_name": "Ravi Kumar",
			"bank_name": "HDFC",
			"ifsc": "HDFC0000361",
		}
		frappe.set_user("Guest")
		portal.submit_offline_payment(_tok(cand), form, "proof.pdf", PDF)
		frappe.set_user("Administrator")
		name = frappe.db.get_value("CLAT Offline Payment", {"candidate": cand.name})

		# Admission Officer: sees the details, can't change them (Frappe puts them back)
		frappe.set_user(_user("clat-ofp-officer@example.com", "Admission Officer"))
		meta = office.get_record_meta("offline-payments")
		fields = {f["fieldname"]: f for f in meta["fields"]}
		self.assertTrue(fields["utr"].get("read_only"))
		self.assertTrue(fields["office_remarks"].get("read_only"))
		# the rejection reason is not a second "Remarks" box next to Receipt Remarks: shown once rejected
		self.assertEqual(fields["office_remarks"]["label"], "Rejection Reason")
		self.assertEqual(fields["office_remarks"]["depends_on"], "eval:doc.status=='Rejected'")
		self.assertTrue(meta["can"]["write"])  # Accept / Reject
		self.assertFalse(meta["can"]["create"] or meta["can"]["delete"] or meta["can"]["bulk_edit"])
		doc = frappe.get_doc("CLAT Offline Payment", name)
		doc.utr = "HDFC0000FIX999"
		doc.save()
		self.assertEqual(frappe.db.get_value("CLAT Offline Payment", name, "utr"), "HDFC0000FIX111")
		with self.assertRaises(frappe.PermissionError):
			office.bulk_update("offline-payments", [name], "bank_name", "X")
		with self.assertRaises(frappe.PermissionError):
			office.bulk_delete("offline-payments", [name])

		# Admission Admin: corrects them (checked like the portal's), logged on the payment
		admin = _user("clat-ofp-admin@example.com", "Admission Admin")
		frappe.set_user(admin)
		fields = {f["fieldname"]: f for f in office.get_record_meta("offline-payments")["fields"]}
		self.assertFalse(fields["utr"].get("read_only"))
		doc = frappe.get_doc("CLAT Offline Payment", name)
		doc.ifsc = "sbin0001234"
		with self.assertRaisesRegex(frappe.ValidationError, "IFSC"):
			doc.update({"ifsc": "BAD"}).save()
		doc.reload()
		doc.update({"utr": "hdfc0000fix222", "amount": cand.net_fee_payable, "ifsc": "sbin0001234"})
		doc.save()
		self.assertEqual((doc.utr, doc.ifsc), ("HDFC0000FIX222", "SBIN0001234"))
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{
					"reference_doctype": "CLAT Offline Payment",
					"reference_name": name,
					"content": ["like", "%corrected%"],
				},
			)
		)
		# a proof uploaded in the office app is linked to the payment (Frappe's attach_files_to_document),
		# so other staff can open it
		f = frappe.get_doc(
			{"doctype": "File", "file_name": "new-proof.pdf", "content": _pdf_bytes(300), "is_private": 1}
		).insert()
		doc.proof = f.file_url
		doc.save()
		self.assertEqual(frappe.db.get_value("File", f.name, "attached_to_name"), name)
		# whose payment it is never changes
		other = make_candidate(self.round.name, "900000066")
		doc.candidate = other.name
		with self.assertRaises(frappe.ValidationError):
			doc.save()

		# accepted with the corrected details
		doc = frappe.get_doc("CLAT Offline Payment", name)
		doc.accept(send_mail=0)
		cand.reload()
		self.assertEqual(
			(cand.payment_reference, cand.fee_paid_amount), ("HDFC0000FIX222", cand.net_fee_payable)
		)
		receipt = cand.receipt_number
		# still corrected after Accept: the fee booked on the candidate (and so the receipts) follows
		self.assertFalse(
			{f["fieldname"]: f for f in office.get_record_meta("offline-payments")["fields"]}["utr"].get(
				"read_only"
			)
		)
		doc.reload()
		doc.update(
			{"utr": "HDFC0000FIX333", "bank_name": "State Bank", "payment_date": add_days(today(), -2)}
		).save()
		cand.reload()
		self.assertEqual(
			(cand.payment_reference, cand.payment_bank, getdate(cand.fee_paid_on), cand.receipt_number),
			("HDFC0000FIX333", "State Bank", getdate(add_days(today(), -2)), receipt),
		)
		self.assertEqual(cand.university_fee_status, "Paid")
		# the bank statement shows less: the fee is set back to unpaid, the balance is due again
		doc.reload()
		doc.amount = 239
		doc.save()
		cand.reload()
		self.assertEqual(
			(cand.university_fee_status, cand.status, cand.offline_received, cand.fee_paid_amount),
			("Pending", "Fee Pending", 239, 0),
		)
		self.assertFalse(cand.payment_reference or cand.payment_mode or cand.fee_paid_on)
		self.assertEqual(cand.receipt_number, receipt)  # kept for the booking again
		self.assertEqual(portal._offline_position(cand)["balance"], cand.net_fee_payable - 239)
		# corrected back up: booked again, same receipt number
		doc.reload()
		doc.amount = cand.net_fee_payable + 500
		doc.save()
		cand.reload()
		self.assertEqual(
			(cand.university_fee_status, cand.status, cand.fee_paid_amount, cand.receipt_number),
			("Paid", "Fee Paid", cand.net_fee_payable + 500, receipt),
		)
		# once the candidate has moved on from Fee Paid the fee can't be un-booked
		frappe.db.set_value(CANDIDATE, cand.name, "status", "Admission Confirmed")
		doc.reload()
		doc.amount = 239
		with self.assertRaisesRegex(frappe.ValidationError, "already Admission Confirmed"):
			doc.save()
		frappe.db.set_value(CANDIDATE, cand.name, "status", "Fee Paid")
		# the Admission Officer still can't
		frappe.set_user(_user("clat-ofp-officer@example.com", "Admission Officer"))
		doc = frappe.get_doc("CLAT Offline Payment", name)
		doc.utr = "HDFC0000FIX999"
		doc.save()
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "payment_reference"), "HDFC0000FIX333")
		frappe.set_user("Administrator")

	def test_office_corrects_accepted_part_transfers(self):
		"""Corrections to accepted part payments update what was received; one that makes the transfers
		cover the fee books it; a rejected transfer stays as it was answered."""
		cand = self._accepted("900000076")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "PARTFIX%"]})
		self._send_transfer(cand, "PARTFIX0001", 60000)
		part = frappe.get_doc("CLAT Offline Payment", {"utr": "PARTFIX0001"})
		part.accept(send_mail=0)
		cand.reload()
		self.assertEqual((cand.offline_received, cand.university_fee_status), (60000, "Pending"))

		part.reload()
		part.amount = 70000
		part.save()
		cand.reload()
		self.assertEqual((cand.offline_received, cand.university_fee_status), (70000, "Pending"))

		part.reload()
		part.amount = cand.net_fee_payable
		part.save()
		cand.reload()
		self.assertEqual(
			(cand.university_fee_status, cand.fee_paid_amount, cand.payment_reference, cand.status),
			("Paid", cand.net_fee_payable, "PARTFIX0001", "Fee Paid"),
		)
		self.assertTrue(cand.receipt_number)

		# rejected: locked
		other = self._accepted("900000077")
		other.send_fee_link()
		self._send_transfer(other, "PARTFIX0002", 1000)
		rej = frappe.get_doc("CLAT Offline Payment", {"utr": "PARTFIX0002"})
		rej.reject("Not in the bank statement", send_mail=0)
		rej.reload()
		rej.bank_name = "Changed"
		with self.assertRaisesRegex(frappe.ValidationError, "already Rejected"):
			rej.save()

	def test_document_wording_preview(self):
		"""Settings → Wording on fee documents: the standard wording, a preview filled in for a candidate,
		a mistake in plain words, an unknown field refused, and no access without Settings read."""
		from slcm.admission.clat import office
		from slcm.admission.clat.receipt import DEFAULT_FEE_STRUCTURE_BANK_NOTE

		cand = make_candidate(self.round.name, "900000777", candidate_name="Wording Test")
		defaults = office.get_document_wording_defaults()
		self.assertEqual(defaults["fee_structure_bank_note"], DEFAULT_FEE_STRUCTURE_BANK_NOTE)
		self.assertEqual(
			set(defaults),
			{
				"fee_receipt_remarks",
				"fee_structure_intro",
				"fee_structure_bank_note",
				"fee_structure_note",
			},
		)

		out = office.preview_document_wording(
			"fee_structure_intro", "Dear {{ candidate_name }}, AY {{ academic_year }}.", cand.name
		)
		self.assertEqual(out["error"], "")
		self.assertIn("Dear Wording Test, AY ", out["text"])
		self.assertNotIn("{{", out["text"])
		# empty: the standard wording
		out = office.preview_document_wording("fee_structure_bank_note", "", cand.name)
		self.assertEqual(out["text"], DEFAULT_FEE_STRUCTURE_BANK_NOTE)
		# a mistake comes back in plain words, nothing breaks
		out = office.preview_document_wording("fee_receipt_remarks", "Hello {{ candidate_name", cand.name)
		self.assertIn("is not closed", out["error"])
		with self.assertRaises(frappe.ValidationError):
			office.preview_document_wording("receipt_series", "x", cand.name)

		# a user who may not read CLAT Admission Settings gets neither
		frappe.set_user(_user("clat-wording-nobody@example.com"))
		try:
			with self.assertRaises(frappe.PermissionError):
				office.get_document_wording_defaults()
			with self.assertRaises(frappe.PermissionError):
				office.preview_document_wording("fee_receipt_remarks", "x", cand.name)
		finally:
			frappe.set_user("Administrator")

	def test_prefill_receipt_remarks_patch(self):
		"""The patch fills an empty Fee Receipt Remarks with the default wording, keeps the office's own
		wording, and is safe to run twice."""
		from slcm.admission.clat.receipt import DEFAULT_FEE_RECEIPT_REMARKS
		from slcm.patches.v2_0 import clat_prefill_receipt_remarks

		settings, field = "CLAT Admission Settings", "fee_receipt_remarks"
		# CLAT tests commit mid-run (Student Master hook): put the site's own wording back afterwards
		before = frappe.db.get_single_value(settings, field) or ""
		self.addCleanup(frappe.db.set_single_value, settings, field, before)
		frappe.db.set_single_value(settings, field, "Our own note.")
		clat_prefill_receipt_remarks.execute()
		self.assertEqual(frappe.db.get_single_value(settings, field), "Our own note.")
		frappe.db.set_single_value(settings, field, "")
		clat_prefill_receipt_remarks.execute()
		clat_prefill_receipt_remarks.execute()
		self.assertEqual(frappe.db.get_single_value(settings, field), DEFAULT_FEE_RECEIPT_REMARKS)

	def _components(self, payment):
		payment.reload()
		return {r.component: r.amount for r in payment.fee_components}

	def _transfer(self, cand, utr, amount, accept=True):
		self._send_transfer(cand, utr, amount)
		doc = frappe.get_doc("CLAT Offline Payment", {"utr": utr})
		if accept:
			doc.accept(send_mail=0)
			cand.reload()
		return doc

	def test_offline_payment_fee_components(self):
		"""What a transfer pays for is filled in from the fee, up to what the other transfers left on each
		component; the office can change it (checked), and the filled-in transfers make room for it."""
		T, A, H, D = "Tuition and Facilities Fee", "Admission Fee", "Housing Fee", "Refundable Deposit"
		cand = self._accepted("900000086")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "COMPUTR%"]})
		net = {
			A: cand.admission_fee,
			T: cand.tuition_fee - cand.less_counselling_fee - cand.less_confirmation_fee,
			H: cand.housing_fee,
			D: cand.refundable_deposit,
		}
		self.assertEqual(net, {A: 50000, T: 150000, H: 60000, D: 10000})
		self.assertEqual(sum(net.values()), cand.net_fee_payable)

		# sent by the candidate: filled in before the office opens it
		one = self._transfer(cand, "COMPUTR001", 60000, accept=False)
		self.assertEqual(self._components(one), {A: 50000, T: 10000})
		# a second one waiting takes what the first leaves
		two = self._transfer(cand, "COMPUTR002", 150000, accept=False)
		self.assertEqual(self._components(two), {T: 140000, H: 10000})
		# the second is accepted first: it starts from what is really received
		two.accept(send_mail=0)
		self.assertEqual(self._components(two), {A: 50000, T: 100000})
		one.reload()
		one.accept(send_mail=0)
		self.assertEqual(self._components(one), {T: 50000, H: 10000})

		# a corrected amount is split again
		one.amount = 70000
		one.save()
		self.assertEqual(self._components(one), {T: 50000, H: 20000})
		self.assertFalse(one.components_by_hand)
		# other edits leave the split alone
		one.receipt_remarks = "Loan"
		one.save()
		self.assertEqual(self._components(one), {T: 50000, H: 20000})

		def refused(message, *rows):
			one.reload()
			one.set("fee_components", [{"component": c, "amount": a} for c, a in rows])
			with self.assertRaisesRegex(frappe.ValidationError, message):
				one.save()

		refused("add up to", (H, 60000))
		refused("more than the", (H, 70000))
		refused("listed twice", (H, 40000), (H, 30000))
		refused("negative", (A, -10000), (H, 80000))
		refused("Excess Amount is only", (H, 60000), ("Excess Amount", 10000))

		# the office picks several components by hand: the filled-in transfer moves off them
		one.reload()
		one.set("fee_components", [{"component": A, "amount": 50000}, {"component": H, "amount": 20000}])
		one.save()
		self.assertEqual(self._components(one), {A: 50000, H: 20000})
		self.assertTrue(one.components_by_hand)
		self.assertEqual(self._components(two), {T: 150000})
		# its split is kept, and an amount that no longer matches is refused
		one.amount = 60000
		with self.assertRaisesRegex(frappe.ValidationError, "add up to"):
			one.save()
		# a hand-made split is fixed for the other transfers
		two.set("fee_components", [{"component": A, "amount": 50000}, {"component": T, "amount": 100000}])
		with self.assertRaisesRegex(frappe.ValidationError, "more than the"):
			two.save()

		# the balance completes the fee: together the transfers pay every component exactly
		three = self._transfer(cand, "COMPUTR003", 50000)
		self.assertEqual(self._components(three), {H: 40000, D: 10000})
		self.assertEqual(cand.university_fee_status, "Paid")
		# every row removed: filled in again
		one.reload()
		one.set("fee_components", [])
		one.save()
		self.assertEqual(self._components(one), {A: 50000, H: 20000})
		self.assertFalse(one.components_by_hand)

		# more than the fee (corrected by the office): the rest is an Excess Amount, on the receipt too
		solo = self._accepted("900000087")
		solo.send_fee_link()
		pay = self._transfer(solo, "COMPUTR004", solo.net_fee_payable)
		self.assertEqual(self._components(pay), net)
		pay.amount = solo.net_fee_payable + 5000
		pay.save()
		self.assertEqual(self._components(pay), {**net, "Excess Amount": 5000})
		solo.reload()
		page = frappe.get_print(CANDIDATE, solo.name, "CLAT Electronic Fee Receipt", doc=solo)
		self.assertRegex(page, r'Excess Amount</td><td class="n">5,000')

	def test_offline_payment_components_access(self):
		"""The table's figures need read on the payment; a user without write can't change the split."""
		cand = self._accepted("900000088")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "COMPUTR%"]})
		pay = self._transfer(cand, "COMPUTR005", 60000, accept=False)
		rows = {r["component"]: r for r in pay.fee_position()["components"]}
		self.assertEqual(rows["Admission Fee"]["net"], 50000)
		self.assertEqual(rows["Admission Fee"]["due"], 50000)
		frappe.set_user(_user("clat-components-nobody@example.com"))
		try:
			with self.assertRaises(frappe.PermissionError):
				pay.fee_position()
			pay.set("fee_components", [{"component": "Housing Fee", "amount": 60000}])
			with self.assertRaises(frappe.PermissionError):
				pay.save()
		finally:
			frappe.set_user("Administrator")

	def test_offline_payment_components_patch(self):
		"""Existing transfers: a component the office had picked is kept, the others are filled in."""
		from slcm.patches.v2_0.clat_offline_payment_components import execute as patch

		cand = self._accepted("900000089")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "COMPUTR%"]})
		one = self._transfer(cand, "COMPUTR006", 40000)
		two = self._transfer(cand, "COMPUTR007", 60000)
		frappe.db.delete("CLAT Offline Payment Component", {"parent": ["in", [one.name, two.name]]})
		old_column = frappe.db.has_column("CLAT Offline Payment", "fee_component")
		if old_column:  # a site from before the table
			frappe.db.sql(
				"update `tabCLAT Offline Payment` set fee_component='Housing Fee' where name=%s", two.name
			)
		patch()
		patch()
		if old_column:
			self.assertEqual(self._components(one), {"Admission Fee": 40000})
			self.assertEqual(self._components(two), {"Housing Fee": 60000})
			self.assertTrue(two.components_by_hand)
		else:
			self.assertEqual(
				self._components(two), {"Admission Fee": 10000, "Tuition and Facilities Fee": 50000}
			)

	def test_offline_payment_receipt_number(self):
		"""Each approved bank transfer is a payment with its own receipt number and Electronic Fee Receipt,
		part payments included: mailed when approved, downloadable from the portal history and the office;
		the fee booked from transfers takes the first one's number; pending / rejected have none."""
		from slcm.admission.clat import receipt
		from slcm.admission.clat.office import get_record_meta
		from slcm.admission.report.clat_offline_payments.clat_offline_payments import execute as report
		from slcm.patches.v2_0.clat_offline_payment_own_receipts import execute as patch

		def mails():
			return frappe.get_all(
				"Email Queue",
				filters={"reference_doctype": CANDIDATE, "reference_name": cand.name},
				fields=["message"],
				order_by="creation desc",
			)

		def html(payment):
			cand.flags.receipt_payment = receipt.payment_context(cand, payment)
			try:
				return frappe.get_print(CANDIDATE, cand.name, "CLAT Electronic Fee Receipt", doc=cand)
			finally:
				cand.flags.pop("receipt_payment")

		def portal_pdf(kind, payment=None):
			frappe.set_user("Guest")
			try:
				portal.download_receipt(_tok(cand), kind, payment)
				return frappe.response.filecontent
			finally:
				frappe.set_user("Administrator")

		cand = self._accepted("900000083")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "RCPTUTR%"]})
		net = cand.net_fee_payable
		self._send_transfer(cand, "RCPTUTR0001", 100000)
		self._send_transfer(cand, "RCPTUTR0002", 500)
		two = frappe.get_doc("CLAT Offline Payment", {"utr": "RCPTUTR0002"})
		two.reject("Not in the statement", send_mail=0)
		before = len(mails())
		one = frappe.get_doc("CLAT Offline Payment", {"utr": "RCPTUTR0001"})
		one.accept(send_mail=1)
		one.reload()
		two.reload()
		cand.reload()

		# a part payment: its own receipt and mail with the e-receipt; the fee is not paid yet
		self.assertTrue((one.receipt_number or "").startswith("NLS-RPT-"))
		self.assertFalse(two.receipt_number)
		self.assertEqual((cand.university_fee_status, cand.receipt_number or ""), ("Pending", ""))
		self.assertEqual(len(mails()), before + 1)
		self.assertIn(f"Electronic-Fee-Receipt-{one.receipt_number}", mails()[0].message)
		self.assertTrue(cand.offline_payment_accepted_mail_sent_on)
		page = html(one)
		for text in (one.receipt_number, "RCPTUTR0001", "(part payment)"):
			self.assertIn(text, page)
		# what it pays for, filled in from the fee: one line per component
		self.assertRegex(page, r"Admission Fee, AY [^<]*</td><td class=\"n\">50,000")
		self.assertRegex(page, r"Tuition and Facilities Fee, AY [^<]*</td><td class=\"n\">50,000")
		self.assertNotIn("University Fee, AY", page)
		# 2026-12-29: no "Net Fee Payable | Received so far | Balance" line on the e-receipt
		self.assertNotIn("Received so far", page)
		self.assertNotIn("Remarks", page)  # no Receipt Remarks on the transfer: no Remarks line
		self.assertNotIn(frappe.utils.fmt_money(net - 100000, precision=0, currency=None), page)
		# the office picks what the transfer pays for and writes its remarks: both printed on its receipt
		one.set("fee_components", [{"component": "Tuition and Facilities Fee", "amount": 100000}])
		one.receipt_remarks = "Instalment 1 of the education loan."
		one.save(ignore_permissions=True)
		page = html(one)
		self.assertRegex(page, r"Tuition and Facilities Fee, AY [^<]*</td><td class=\"n\">[\d,]*00,000")
		self.assertNotIn("Admission Fee, AY", page)
		self.assertIn("<b>Remarks:</b> Instalment 1 of the education loan.", page)
		# a component the candidate is not charged is refused (here: no Refundable Deposit)
		frappe.db.set_value(CANDIDATE, cand.name, "refundable_deposit", 0, update_modified=False)
		one.set("fee_components", [{"component": "Refundable Deposit", "amount": 100000}])
		with self.assertRaisesRegex(frappe.ValidationError, "not charged"):
			one.save(ignore_permissions=True)
		frappe.db.set_value(
			CANDIDATE, cand.name, "refundable_deposit", cand.refundable_deposit, update_modified=False
		)
		one.reload()
		# remarks cleared: no Remarks line again
		one.receipt_remarks = ""
		one.save(ignore_permissions=True)
		self.assertNotIn("Remarks", html(one))
		self.assertTrue(receipt.payment_receipt_pdf(cand, one).startswith(b"%PDF"))

		# portal: in the history, downloadable; not a rejected or another candidate's transfer
		frappe.set_user("Guest")
		fee = portal.get_portal_data(_tok(cand))["fee"]
		frappe.set_user("Administrator")
		rows = {r["utr"]: r["receipt_number"] for r in fee["offline_payments"]}
		self.assertEqual(rows, {"RCPTUTR0001": one.receipt_number, "RCPTUTR0002": None})
		self.assertFalse(fee["e_receipt"])
		self.assertTrue(portal_pdf("e_receipt", one.name).startswith(b"%PDF"))
		with self.assertRaises(frappe.DoesNotExistError):
			portal_pdf("e_receipt", two.name)
		other = self._accepted("900000084")
		other.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "RCPTSOLO%"]})
		self._send_transfer(other, "RCPTSOLO01", other.net_fee_payable)
		solo = frappe.get_doc("CLAT Offline Payment", {"utr": "RCPTSOLO01"})
		solo.accept(send_mail=0)
		with self.assertRaises(frappe.DoesNotExistError):
			portal_pdf("e_receipt", solo.name)
		with self.assertRaisesRegex(frappe.ValidationError, "not been paid"):
			portal_pdf("e_receipt")

		# the balance completes the fee: own number; the fee takes the first transfer's
		self._send_transfer(cand, "RCPTUTR0003", net - 100000)
		three = frappe.get_doc("CLAT Offline Payment", {"utr": "RCPTUTR0003"})
		three.accept(send_mail=1)
		three.reload()
		cand.reload()
		self.assertEqual(cand.university_fee_status, "Paid")
		self.assertEqual(cand.receipt_number, one.receipt_number)
		self.assertTrue(three.receipt_number and three.receipt_number != one.receipt_number)
		self.assertIn(f"Electronic-Fee-Receipt-{three.receipt_number}", mails()[0].message)  # fee received
		ctx = receipt.payment_context(cand, three)
		self.assertEqual((ctx["received"], ctx["balance"], ctx["whole"]), (net, 0, False))
		self.assertEqual(receipt.clat_e_receipt_payment(cand)["name"], three.name)  # desk print
		self.assertEqual(
			[r["receipt"] for r in receipt.clat_fee_payment_rows(cand)],
			[one.receipt_number, three.receipt_number],
		)
		frappe.set_user("Guest")
		self.assertFalse(portal.get_portal_data(_tok(cand))["fee"]["e_receipt"])
		frappe.set_user("Administrator")
		with self.assertRaisesRegex(frappe.ValidationError, "each bank transfer"):
			portal_pdf("e_receipt")

		# one transfer for the whole fee: one receipt, listing the components as for an online payment
		other.reload()
		solo.reload()
		self.assertEqual(other.receipt_number, solo.receipt_number)
		self.assertTrue(receipt.payment_context(other, solo)["whole"])
		cand, keep = other, cand
		page = html(solo)
		self.assertIn("Admission Fee", page)
		self.assertNotIn("(part payment)", page)
		cand = keep

		# office: staff with read access download it; others are refused
		receipt.download_payment_receipt(one.name)
		self.assertTrue(frappe.response.filecontent.startswith(b"%PDF"))
		frappe.set_user(_user("clat-no-fee-access@example.com"))
		with self.assertRaises(frappe.PermissionError):
			receipt.download_payment_receipt(one.name)
		frappe.set_user("Administrator")
		meta = get_record_meta("offline-payments")
		self.assertIn("receipt_number", {f["fieldname"] for f in meta["fields"] if f.get("in_list_view")})
		cols, data = report({})
		self.assertIn("receipt_number", [c["fieldname"] for c in cols])
		self.assertEqual(
			{r.utr: r.receipt_number or "" for r in data if r.utr.startswith("RCPTUTR")},
			{"RCPTUTR0001": one.receipt_number, "RCPTUTR0002": "", "RCPTUTR0003": three.receipt_number},
		)

		# the patch: a transfer holding a copy of the candidate's number (earlier patch) gets its own
		frappe.db.set_value("CLAT Offline Payment", three.name, "receipt_number", cand.receipt_number)
		frappe.db.set_value("CLAT Offline Payment", two.name, "receipt_number", cand.receipt_number)
		patch()
		got = dict(
			frappe.get_all(
				"CLAT Offline Payment", {"candidate": cand.name}, ["utr", "receipt_number"], as_list=True
			)
		)
		self.assertEqual((got["RCPTUTR0001"], got["RCPTUTR0002"] or ""), (cand.receipt_number, ""))
		self.assertTrue(got["RCPTUTR0003"] and got["RCPTUTR0003"] != cand.receipt_number)
		patch()
		again = dict(
			frappe.get_all(
				"CLAT Offline Payment", {"candidate": cand.name}, ["utr", "receipt_number"], as_list=True
			)
		)
		self.assertEqual(again, got)

	def test_admin_sets_fee_by_hand(self):
		"""Admission Admin can edit the fee amounts (Edit fee by hand); other staff can't; a paid fee is locked."""
		from slcm.admission.clat.office import get_record_meta

		cand = self._accepted("900000064")
		self.assertEqual(
			(cand.total_fee, cand.net_fee_payable), (320000, 270000)
		)  # fee structure, with housing

		# Admission Officer writes the candidate but not the fee amounts (permlevel 1): they are put back
		officer = _user("clat-fee-officer@example.com", "Admission Officer")
		frappe.set_user(officer)
		meta = {f["fieldname"]: f for f in get_record_meta("candidates")["fields"]}
		self.assertTrue(meta["tuition_fee"].get("read_only"))
		self.assertIn("fee_set_by_hand", meta)  # still shown to them
		doc = frappe.get_doc(CANDIDATE, cand.name)
		doc.fee_set_by_hand, doc.tuition_fee = 1, 1
		doc.save()
		doc.reload()
		self.assertEqual((doc.fee_set_by_hand, doc.tuition_fee, doc.net_fee_payable), (0, 200000, 270000))

		# Admission Admin sets it by hand: kept, Total and Net added up from it
		admin = _user("clat-fee-admin@example.com", "Admission Admin")
		frappe.set_user(admin)
		meta = {f["fieldname"]: f for f in get_record_meta("candidates")["fields"]}
		self.assertFalse(meta["tuition_fee"].get("read_only"))
		doc = frappe.get_doc(CANDIDATE, cand.name)
		doc.fee_set_by_hand, doc.tuition_fee, doc.housing_fee = 1, 150000, 5000
		doc.save()
		self.assertEqual(
			(doc.total_fee, doc.net_fee_payable), (50000 + 150000 + 5000 + 10000, 215000 - 50000)
		)
		doc.tuition_fee = -1
		with self.assertRaisesRegex(frappe.ValidationError, "negative"):
			doc.save()
		doc.reload()
		doc.save()  # a later save keeps the amounts set by hand
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "tuition_fee"), 150000)
		# unticked: back to the fee structure
		doc.fee_set_by_hand = 0
		doc.save()
		self.assertEqual((doc.tuition_fee, doc.housing_fee, doc.net_fee_payable), (200000, 60000, 270000))

		# paid: the amounts are locked
		frappe.set_user("Administrator")
		cand.reload()
		cand.send_fee_link(send_mail=0)
		cand.record_fee_payment(cand.net_fee_payable, "Offline", "UTR-HAND-1", send_mail=0)
		frappe.set_user(admin)
		doc = frappe.get_doc(CANDIDATE, cand.name)
		doc.fee_set_by_hand, doc.tuition_fee = 1, 1000
		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			doc.save()
		frappe.set_user("Administrator")

	def test_financial_aid_waiver_reduces_net_fee(self):
		cand = self._accepted("900000062")
		due = cand.net_fee_payable
		# a waiver per component (2026-12-15): here all on Tuition and Facilities
		cand.financial_aid_status, cand.aid_tuition_fee = "Approved", 50000
		cand.save_as_system()
		self.assertEqual((cand.less_financial_aid, cand.net_fee_payable), (50000, due - 50000))
		self.assertEqual(cand.financial_aid_amount, 50000)
		html = frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Certificate", doc=cand, no_letterhead=1)
		self.assertIn("50,000", html)
		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTRAID000001", send_mail=0)
		cand.reload()
		# approved later (after payment): the paid fee stays as it is (reimbursed instead)
		cand.aid_tuition_fee = 80000
		cand.save_as_system()
		self.assertEqual(cand.net_fee_payable, due - 50000)
		html = frappe.get_print(
			CANDIDATE, cand.name, "CLAT Electronic Fee Receipt", doc=cand, no_letterhead=1
		)
		# tuition net of the CLAT fees and the waiver it was paid with (50,000, not the later 80,000)
		net = cand.tuition_fee - cand.less_counselling_fee - cand.less_confirmation_fee - 50000
		self.assertIn(
			f'Tuition and Facilities fee</td><td class="n">{frappe.utils.fmt_money(net, precision=0, currency=None)}',
			html,
		)

	def test_offline_payment_from_portal(self):
		"""Finance: the candidate enters bank transfer details + proof; the office accepts or rejects."""
		cand = self._accepted("900000063")
		frappe.db.delete(
			"CLAT Offline Payment", {"utr": ["like", "SBIN0000UTR%"]}
		)  # an earlier, interrupted run
		form = {
			"payment_date": today(),
			"utr": "SBIN0000UTR12345",
			"amount": cand.net_fee_payable,
			"account_holder_name": "Ravi Kumar",
			"bank_name": "State Bank of India",
			"ifsc": "SBIN0001234",
		}
		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):  # fee link not sent yet
			portal.submit_offline_payment(_tok(cand), form, "proof.pdf", PDF)
		frappe.set_user("Administrator")
		cand.send_fee_link()
		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):  # bad IFSC
			portal.submit_offline_payment(_tok(cand), {**form, "ifsc": "SBI123"}, "proof.pdf", PDF)
		data = portal.submit_offline_payment(_tok(cand), form, "proof.pdf", PDF)
		self.assertEqual([p["status"] for p in data["fee"]["offline_payments"]], ["Pending Verification"])
		self.assertFalse(data["fee"]["can_submit_offline"])  # one at a time
		frappe.set_user("Administrator")
		first = frappe.get_doc("CLAT Offline Payment", {"candidate": cand.name})
		self.assertTrue(first.proof)
		with self.assertRaises(frappe.ValidationError):
			first.reject("")  # a reason is required
		first.reload()
		first.reject("UTR not found in the bank statement", send_mail=1)
		self.assertTrue(frappe.db.get_value(CANDIDATE, cand.name, "offline_payment_rejected_mail_sent_on"))
		frappe.set_user("Guest")
		data = portal.submit_offline_payment(
			_tok(cand), {**form, "utr": "SBIN0000UTR99999"}, "proof.pdf", PDF
		)
		self.assertEqual(data["fee"]["offline_payments"][1]["remarks"], "UTR not found in the bank statement")
		frappe.set_user("Administrator")
		second = frappe.get_doc(
			"CLAT Offline Payment", {"candidate": cand.name, "status": "Pending Verification"}
		)
		second.accept(send_mail=0)
		cand.reload()
		self.assertEqual(
			(cand.status, cand.payment_mode, cand.payment_reference),
			("Fee Paid", "Offline", "SBIN0000UTR99999"),
		)
		self.assertEqual(cand.payment_bank, "State Bank of India")
		with self.assertRaises(frappe.ValidationError):
			second.reload()
			second.accept()  # already decided

		# Finance reports: offline report, fee collection (NLSAT format), Zoho journal upload
		from slcm.admission.report.clat_fee_collection.clat_fee_collection import execute as collection
		from slcm.admission.report.clat_offline_payments.clat_offline_payments import execute as offline

		_cols, rows = offline({"admission_round": self.round.name})
		# shown as the candidate sees it: Awaiting Approval / Approved / Rejected
		self.assertEqual({r.status for r in rows if r.candidate == cand.name}, {"Approved", "Rejected"})
		_cols, rows = offline({"admission_round": self.round.name, "status": "Approved"})
		self.assertEqual([r.utr for r in rows if r.candidate == cand.name], ["SBIN0000UTR99999"])
		_cols, rows = offline({"admission_round": self.round.name, "status": "Awaiting approval"})
		self.assertFalse([r for r in rows if r.candidate == cand.name])
		# several ticked values (the office app): any of them matches
		_cols, rows = offline({"admission_round": [self.round.name], "status": ["Approved", "Rejected"]})
		self.assertEqual({r.status for r in rows if r.candidate == cand.name}, {"Approved", "Rejected"})
		for filters, found in (
			({"status": ["Paid", "Failed"]}, 1),
			({"status": ["Requested", "Failed"]}, 0),
			({"settlement_status": ["Settled", "Failed"]}, 1),
			({"settlement_status": ["Processing", "Failed"]}, 0),
			({"clat_programme": [cand.clat_programme]}, 1),
		):
			_cols, rows, *_ = collection({"admission_round": [self.round.name], **filters})
			self.assertEqual(
				len([r for r in rows if r.application_number == cand.admit_card_number]), found, filters
			)
		cols, rows, *_ = collection({"admission_round": self.round.name})
		mine = [r for r in rows if r.application_number == cand.admit_card_number]
		self.assertEqual([(r.description, r.amount_paid) for r in mine], [("offline", cand.fee_paid_amount)])
		self.assertIn("student_id", [c["fieldname"] for c in cols])
		from slcm.slcm.report.fee_payment_zoho_journal_upload.journal_builders import (
			CLAT_LEDGER,
			append_request_rows,
			fetch_clat_offline,
		)

		reqs = [r for r in fetch_clat_offline({}) if r.name == cand.name]
		journal, warnings = [], []
		append_request_rows(journal, warnings, reqs, {}, is_online=False)
		credits = sum(r["credit"] for r in journal if r["is_credit"])
		debits = sum(r["debit"] for r in journal if not r["is_credit"])
		self.assertEqual((credits, debits), (cand.fee_paid_amount, cand.fee_paid_amount))
		self.assertEqual({r["account"] for r in journal if r["is_credit"]}, {CLAT_LEDGER})

	def test_fee_link_and_online_payment(self):
		cand = self._accepted("900000060")
		cand.send_fee_link()
		self.assertEqual((cand.status, cand.university_fee_status), ("Fee Pending", "Pending"))
		self.assertTrue(payment_window(cand)[0])

		pr = frappe.get_doc(
			{
				"doctype": "SLCM Payment Request",
				"reference_doctype": CANDIDATE,
				"reference_name": cand.name,
				"amount": cand.net_fee_payable,
				"currency": "INR",
				"email_to": cand.email,
				"status": "Draft",
			}
		)
		pr.insert(ignore_permissions=True)
		pr.db_set({"docstatus": 1, "razorpay_order_id": "order_TEST1", "status": "Requested"})

		short = {"status": "captured", "amount": 100, "currency": "INR", "order_id": "order_TEST1"}
		self.assertFalse(complete_from_gateway(cand.name, pr.name, "order_TEST1", "pay_SHORT", short))
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "university_fee_status"), "Pending")

		ok = {
			"status": "captured",
			"amount": int(cand.net_fee_payable * 100),
			"currency": "INR",
			"order_id": "order_TEST1",
			"method": "upi",
		}
		self.assertTrue(complete_from_gateway(cand.name, pr.name, "order_TEST1", "pay_TEST1", ok))
		self.assertTrue(
			complete_from_gateway(cand.name, pr.name, "order_TEST1", "pay_TEST1", ok)
		)  # idempotent
		cand.reload()
		self.assertEqual(
			(cand.status, cand.university_fee_status, cand.payment_mode), ("Fee Paid", "Paid", "Online")
		)
		self.assertEqual(frappe.db.get_value("SLCM Payment Request", pr.name, "status"), "Paid")
		self.assertTrue(cand.fee_received_mail_sent_on)

		# portal: the attempt and its status, and the receipt (rendered like the PDF, as Guest)
		frappe.set_user("Guest")
		tok = _tok(cand)
		fee = portal.check_fee_payment(tok)["fee"]  # nothing pending: just the current state
		self.assertEqual((fee["status"], fee["receipt"]), ("Paid", True))
		self.assertEqual(
			[(a["reference"], a["status"], a["payment_id"]) for a in fee["attempts"]],
			[(pr.name, "Paid", "pay_TEST1")],
		)
		frappe.flags.ignore_print_permissions = True
		try:
			html = frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Receipt", doc=cand)
			e_html = frappe.get_print(CANDIDATE, cand.name, "CLAT Electronic Fee Receipt", doc=cand)
		finally:
			frappe.flags.ignore_print_permissions = False
		for text in ("Fee Receipt", "pay_TEST1", cand.admit_card_number, "Online", cand.receipt_number):
			self.assertIn(text, html)
		# the Electronic Fee Receipt: the gateway's payment id is the instrument no.
		for text in ("ELECTRONIC FEE RECEIPT", "pay_TEST1", cand.receipt_number, "Razorpay"):
			self.assertIn(text, e_html)
		frappe.set_user("Administrator")

	def test_receipt_only_when_paid(self):
		cand = self._accepted("900000061")
		from slcm.admission.clat.receipt import receipt_pdf

		with self.assertRaises(frappe.ValidationError):
			receipt_pdf(cand)  # not paid yet
		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):
			portal.download_receipt(_tok(cand))

	def test_payment_closed_before_fee_opens(self):
		cand = self._accepted("900000061")
		cand.send_fee_link()
		self.round.db_set("fee_opens_on", add_days(today(), 3))
		frappe.clear_document_cache("CLAT Admission Round", self.round.name)
		ok, reason = payment_window(cand)
		self.assertFalse(ok)
		self.assertIn("opens", reason)

	def test_offline_payment_reporting_and_student(self):
		cand = self._accepted("900000062")
		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTR123", send_mail=0)
		self.assertEqual(cand.status, "Fee Paid")
		cand.send_reporting_mail()
		self.assertTrue(cand.reporting_mail_sent_on)
		with self.assertRaises(frappe.ValidationError):
			cand.mark_reported(originals_verified=0, parent_accompanied=1)
		cand.mark_reported(
			originals_verified=1, parent_accompanied=1, parent_name="Parent", parent_relation="Father"
		)
		self.assertEqual(cand.status, "Admission Confirmed")
		student = cand.create_student()
		self.assertEqual(cand.status, "Enrolled")
		sm = frappe.get_doc("Student Master", student)
		self.assertEqual(
			(sm.admission_type, sm.admit_card_number, sm.email), ("CLAT", "900000062", cand.email)
		)
		self.assertTrue(sm.passport_size_photo)
		# creating again returns the same student
		from slcm.admission.clat.student import create_student_from_candidate

		self.assertEqual(create_student_from_candidate(cand), student)

	def test_reporting_day_originals_and_parent(self):
		cand = self._accepted("900000064")
		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTR124", send_mail=0)
		cand.reload()
		uploaded = [d for d in cand.documents if d.file]
		mandatory = [d.name for d in uploaded if d.is_mandatory]
		self.assertTrue(mandatory)
		# the portal shows the day, the originals to bring and the accommodation
		frappe.set_user("Guest")
		rep = portal.get_portal_data(_tok(cand))["reporting"]
		self.assertEqual(str(rep["date"]), str(self.round.reporting_date))
		self.assertEqual(set(rep["bring"]), {d.document_type for d in uploaded})
		self.assertFalse(rep["reported_on"])
		frappe.set_user("Administrator")
		# the round's Reporting Day tab lists the candidate as still to come
		day = frappe.get_doc("CLAT Admission Round", self.round.name).get_reporting_day()
		self.assertIn(cand.name, [r.name for r in day["rows"]])
		self.assertEqual((day["expected"], day["pending"]), (1, 1))
		# every mandatory original must be seen; the parent needs a name
		with self.assertRaises(frappe.ValidationError):
			cand.action_mark_reported(
				1, 1, documents=frappe.as_json(mandatory[1:]), parent_name="Asha", parent_relation="Mother"
			)
		with self.assertRaises(frappe.ValidationError):
			cand.action_mark_reported(
				1, 1, documents=frappe.as_json(mandatory), parent_name="", parent_relation="Mother"
			)
		cand.action_mark_reported(1, 1, "All in order", frappe.as_json(mandatory), "Asha", "Mother")
		cand.reload()
		self.assertEqual(
			(cand.status, cand.reporting_parent_name, cand.reporting_parent_relation, cand.reported_by),
			("Admission Confirmed", "Asha", "Mother", "Administrator"),
		)
		self.assertTrue(all(d.original_verified for d in cand.documents if d.name in mandatory))
		frappe.set_user("Guest")
		rep = portal.get_portal_data(_tok(cand))["reporting"]
		self.assertEqual((str(rep["reported_on"]), rep["parent"]), (today(), "Asha"))

	def test_correction_deadline_in_mail_and_portal(self):
		frappe.db.set_value(
			"CLAT Admission Round",
			self.round.name,
			"verification_closes_on",
			add_to_date(now_datetime(), days=3),
		)
		frappe.clear_document_cache("CLAT Admission Round", self.round.name)
		cand = make_candidate(self.round.name, "900000065")
		cand.send_form()
		cand.reload()
		with self.assertRaises(frappe.ValidationError):
			cand.action_request_documents(
				"- Class X Marksheet: blurred", 0, str(add_to_date(now_datetime(), days=-1))
			)
		cand.action_request_documents("- Class X Marksheet: blurred", 0)  # default: verification closes
		approve_corrections(cand)
		closes = frappe.db.get_value("CLAT Admission Round", self.round.name, "verification_closes_on")
		self.assertEqual(str(cand.correction_deadline)[:16], str(closes)[:16])
		due = add_to_date(now_datetime(), days=2).replace(hour=14, minute=0, second=0, microsecond=0)
		cand.action_request_documents("- Class X Marksheet: blurred", 0, str(due))
		approve_corrections(cand, send_mail=0)
		from slcm.admission.clat import mailer

		subject, body = mailer.render_mail(cand, "deficiency")
		self.assertIn("Action Required", subject)
		self.assertIn("1400 hours", body)
		self.assertIn("<li>Class X Marksheet: blurred</li>", body)
		frappe.set_user("Guest")
		self.assertEqual(str(portal.get_portal_data(_tok(cand))["correction_deadline"])[:16], str(due)[:16])

	def test_fee_default_marks_overdue_or_cancels(self):
		cand = self._accepted("900000063")
		cand.send_fee_link()
		self.round.db_set("fee_deadline", add_to_date(now_datetime(), hours=-1))
		frappe.db.set_single_value("CLAT Admission Settings", "auto_cancel_on_fee_default", 0)
		frappe.clear_document_cache("CLAT Admission Round", self.round.name)
		handle_fee_default()
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "university_fee_status"), "Overdue")
		frappe.db.set_single_value("CLAT Admission Settings", "auto_cancel_on_fee_default", 1)
		handle_fee_default()
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "status"), "Cancelled")
		frappe.db.set_single_value("CLAT Admission Settings", "auto_cancel_on_fee_default", 0)

	def test_wrong_stage_actions_refused(self):
		cand = make_candidate(self.round.name, "900000070")
		with self.assertRaises(frappe.ValidationError):
			cand.send_fee_link()
		with self.assertRaises(frappe.ValidationError):
			cand.mark_reported(1, 1, parent_name="Parent")
		cand.close("Withdrawn", "Chose Exit at the Consortium")
		self.assertFalse(cand.cancellation_mail_sent_on)  # withdrawal: no mail unless asked
		with self.assertRaises(frappe.ValidationError):
			cand.close("Cancelled", "again")

	def test_bulk_actions_with_parameters(self):
		from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import bulk_action

		a = make_candidate(self.round.name, "900000090")
		b = make_candidate(self.round.name, "900000091")
		names = [a.name, b.name]
		self.assertEqual(bulk_action(names, "send_form")["done"], 2)

		res = bulk_action(
			names,
			"schedule_interview",
			{
				"interview_date": add_days(today(), 2),
				"interview_time": "11:00 - 12:00",
				"meeting_id": "999",
				"send_mail": 0,
				"status": "Enrolled",
			},
		)
		self.assertEqual(res["done"], 2)
		a.reload()
		self.assertEqual(
			(a.status, a.meeting_id), ("Interview Scheduled", "999")
		)  # unknown "status" param ignored

		self.assertEqual(bulk_action(names, "mark_confirmation_fee", {"paid_on": today()})["done"], 2)
		self.assertTrue(frappe.db.get_value(CANDIDATE, b.name, "confirmation_fee_paid"))

		res = bulk_action(names, "resend_mail", {"mail_type": "nope"})
		self.assertEqual((res["done"], len(res["failed"])), (0, 2))

		res = bulk_action([a.name], "close", {"outcome": "Withdrawn", "reason": "Exit at Consortium"})
		self.assertEqual(res["done"], 1)
		self.assertEqual(frappe.db.get_value(CANDIDATE, a.name, "status"), "Withdrawn")
		# a stage action on a closed candidate fails for that one only
		res = bulk_action(names, "send_fee_link")
		self.assertEqual((res["done"], len(res["failed"])), (0, 2))

	def test_actions_need_write_permission(self):
		cand = make_candidate(self.round.name, "900000080")
		user = "clat_noperm@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "No Perm", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		frappe.set_user(user)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(CANDIDATE, cand.name).action_send_form()
		from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import bulk_action

		with self.assertRaises(frappe.PermissionError):
			bulk_action([cand.name], "send_form")

	# ------------------------------------------------------------ interview slots by Excel
	def _slot_sheet(self, rows):
		"""An uploaded Slot Sheet (xlsx) with the download's headers."""
		import io

		from openpyxl import Workbook

		from slcm.admission.clat.interview_slots import HEADERS

		wb = Workbook()
		ws = wb.active
		ws.append(HEADERS)
		for r in rows:
			ws.append(r)
		buf = io.BytesIO()
		wb.save(buf)
		f = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": "slot_sheet.xlsx",
				"attached_to_doctype": "CLAT Admission Round",
				"attached_to_name": self.round.name,
				"is_private": 1,
				"content": buf.getvalue(),
			}
		).insert(ignore_permissions=True)
		return f.file_url

	def _waiting(self, n, start=500):
		names = []
		for i in range(n):
			c = make_candidate(self.round.name, f"900000{start + i}", rank=start + i)
			c.db_set({"status": "Form Submitted", "form_submitted_on": now_datetime()})
			names.append(c.name)
		return names

	def test_slot_sheet_import_and_assign_all_with_mail(self):
		from slcm.admission.clat.interview_slots import get_slot_overview, import_slot_sheet
		from slcm.admission.doctype.clat_admission_round import clat_admission_round as round_module

		day = add_days(today(), 3)
		ddmmyyyy = "-".join(reversed(str(day).split("-")))
		names = self._waiting(10)
		url = self._slot_sheet(
			[
				[ddmmyyyy, "10:00", "11:00", 8, "https://zoom.us/j/1001", "100 1", "p1", "Yes", "", 0],
				[ddmmyyyy, "11:00", "12:00", "", "https://zoom.us/j/1002", "100 2", "p2", "yes", "", 0],
				[ddmmyyyy, "12:00", "13:00", 8, "", "", "", "Yes", "", 0],  # no meeting yet: skipped
			]
		)
		res = import_slot_sheet(self.round.name, url)
		self.assertEqual((res["added"], res["updated"], res["skipped"]), (2, 0, 1))
		self.round.reload()
		new = [s for s in self.round.interview_slots if s.meeting_link.startswith("https://zoom.us/")]
		self.assertEqual([(s.capacity, s.waiting_room) for s in new], [(8, 1), (8, 1)])  # blank = the limit
		self.assertEqual(get_slot_overview(self.round.name)["waiting"], 10)

		# the same sheet again only updates (matched on date + start time)
		self.assertEqual(import_slot_sheet(self.round.name, url)["updated"], 2)

		# a whole round goes to the background job; run that job here
		original = round_module.SLOT_SYNC_LIMIT
		round_module.SLOT_SYNC_LIMIT = 5
		try:
			self.assertTrue(self.round.assign_interview_slots(send_mail=1)["queued"])
		finally:
			round_module.SLOT_SYNC_LIMIT = original
		out = round_module.run_slot_assignment(self.round.name, send_mail=1)
		self.assertEqual((out["assigned"], out["unassigned"], out["failed"]), (10, 0, []))

		links = {}
		for n in names:
			c = frappe.get_doc(CANDIDATE, n)
			self.assertEqual(c.status, "Interview Scheduled")
			links.setdefault(c.meeting_link, []).append(c.clat_rank)
		# rank order, each slot within its capacity; each candidate got their own slot's details
		self.assertEqual(len(links["https://teams.microsoft.com/l/test"]), 1)
		self.assertEqual(len(links["https://teams.microsoft.com/l/test2"]), 1)
		self.assertEqual(len(links["https://zoom.us/j/1001"]), 8)
		self.assertEqual(len(links.get("https://zoom.us/j/1002", [])), 0)  # 1 + 1 + 8 = 10: not needed
		mails = frappe.get_all(
			"Email Queue", filters={"reference_name": ["in", names]}, fields=["reference_name", "message"]
		)
		self.assertEqual(len({m.reference_name for m in mails}), 10)
		first = frappe.get_doc(CANDIDATE, names[2])
		mail = next(m for m in mails if m.reference_name == first.name)
		self.assertIn(first.meeting_link, mail.message)

	def test_slot_sheet_rejects_bad_rows_and_saves_nothing(self):
		from slcm.admission.clat.interview_slots import import_slot_sheet

		day = "-".join(reversed(str(add_days(today(), 3)).split("-")))
		before = len(self.round.interview_slots)
		url = self._slot_sheet(
			[
				[day, "10:00", "11:00", 9, "https://zoom.us/j/2001", "", "", "Yes", "", 0],  # over the limit
				[day, "11:00", "12:00", 8, "https://zoom.us/j/2002", "", "", "No", "", 0],  # no waiting room
				[day, "12:00", "13:00", 8, "http://zoom.us/j/2003", "", "", "Yes", "", 0],  # not https
				[day, "14:00", "15:00", 8, "https://zoom.us/j/2004", "", "", "Yes", "", 0],
				[
					day,
					"15:00",
					"16:00",
					8,
					"https://zoom.us/j/2004",
					"",
					"",
					"Yes",
					"",
					0,
				],  # same link is allowed
				["31/31/2027", "16:00", "15:00", 8, "https://zoom.us/j/2006", "", "", "Yes", "", 0],
			]
		)
		with self.assertRaises(frappe.ValidationError) as cm:
			import_slot_sheet(self.round.name, url)
		msg = str(cm.exception)
		for row in ("Row 2", "Row 3", "Row 4", "Row 7"):
			self.assertIn(row, msg)
		self.assertNotIn("Row 5:", msg)
		self.assertNotIn("Row 6:", msg)  # slots may share one meeting link
		self.round.reload()
		self.assertEqual(len(self.round.interview_slots), before)

		# a slot typed on the form keeps to the limit too
		self.round.append(
			"interview_slots",
			{"slot_date": add_days(today(), 4), "from_time": "10:00", "to_time": "11:00", "capacity": 12},
		)
		with self.assertRaises(frappe.ValidationError):
			self.round.save(ignore_permissions=True)

	def test_slot_sheet_download_has_rows_for_everyone_waiting(self):
		import io

		from openpyxl import load_workbook

		from slcm.admission.clat.interview_slots import HEADERS, download_slot_sheet

		self.round.db_set(
			{"verification_from": add_days(today(), 1), "verification_to": add_days(today(), 10)}
		)
		self._waiting(20, start=600)  # 2 seats in the round's slots: 18 more -> 3 new rows of 8
		download_slot_sheet(self.round.name)
		ws = load_workbook(io.BytesIO(frappe.response.filecontent)).active
		rows = list(ws.iter_rows(values_only=True))
		self.assertEqual(list(rows[0]), HEADERS)
		self.assertEqual(len(rows) - 1, 2 + 3)
		new = rows[3:]
		self.assertTrue(all(r[3] == 8 and r[7] == "Yes" and not r[4] for r in new))

	def test_assign_round_slots_from_the_list_needs_write(self):
		from slcm.admission.clat.interview_slots import assign_round_slots

		self._waiting(2, start=700)
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				assign_round_slots(self.round.name, send_mail=0)
		finally:
			frappe.set_user("Administrator")
		res = assign_round_slots(self.round.name, send_mail=0)
		self.assertEqual((res["assigned"], res["unassigned"]), (2, 0))

	def test_interview_schedule_report_lists_each_slot_with_its_candidates(self):
		from slcm.admission.clat.interview_slots import assign_round_slots, import_slot_sheet
		from slcm.admission.report.clat_interview_schedule.clat_interview_schedule import execute

		day = "-".join(reversed(str(add_days(today(), 3)).split("-")))
		import_slot_sheet(
			self.round.name,
			self._slot_sheet(
				[
					[day, "10:00", "11:00", 2, "https://zoom.us/j/3001", "111", "pc", "Yes", "", 0],
					[day, "11:00", "12:00", 2, "https://zoom.us/j/3001", "111", "pc", "Yes", "", 0],
				]
			),
		)
		self._waiting(3, start=800)
		assign_round_slots(self.round.name, send_mail=0)

		_cols, data, _m, _c, summary = execute({"admission_round": self.round.name})
		slots = [r for r in data if r.get("is_slot")]
		mine = [r for r in slots if r["meeting_link"] == "https://zoom.us/j/3001"]
		self.assertEqual(len(mine), 2)
		self.assertTrue(all(r["seats"].endswith("/ 2") for r in mine))
		kids = [r for r in data if r.get("indent") == 1 and r.get("meeting_link") == "https://zoom.us/j/3001"]
		# the "x / 2" counts of the two slots add up to the candidates listed under them
		self.assertEqual(sum(int(r["seats"].split("/")[0]) for r in mine), len(kids))
		self.assertTrue(kids)
		self.assertTrue(all(r["details_ok"] in ("All match", "") for r in mine))
		self.assertTrue(all(r["details_ok"] == "Yes" for r in kids))
		self.assertTrue(all(r["mailed"] == "Not sent" for r in kids))
		self.assertIn("Slot details match", [s["label"] for s in summary])

		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				execute({"admission_round": self.round.name})
		finally:
			frappe.set_user("Administrator")

	def test_assign_round_slots_only_the_ticked_candidates(self):
		import json

		from slcm.admission.clat.interview_slots import (
			assign_round_slots,
			get_slot_overview,
			import_slot_sheet,
		)

		day = "-".join(reversed(str(add_days(today(), 3)).split("-")))
		import_slot_sheet(
			self.round.name,
			self._slot_sheet([[day, "10:00", "11:00", 8, "https://zoom.us/j/4001", "", "", "Yes", "", 0]]),
		)
		names = self._waiting(5, start=900)
		done = make_candidate(self.round.name, "900000990", rank=990)  # ticked but not waiting
		picked = json.dumps([names[1], names[3], done.name])

		o = get_slot_overview(self.round.name, candidates=picked)
		self.assertEqual((o["selected"], o["selected_waiting"]), (3, 2))

		res = assign_round_slots(self.round.name, send_mail=0, candidates=picked)
		self.assertEqual((res["assigned"], res["selected"], res["not_waiting"]), (2, 3, 1))
		dates = {n: frappe.db.get_value("CLAT Admission Candidate", n, "interview_date") for n in names}
		self.assertEqual({n for n, d in dates.items() if d}, {names[1], names[3]})
		self.assertFalse(frappe.db.get_value("CLAT Admission Candidate", done.name, "interview_date"))

	# ------------------------------------------------------------------ fee documents (Finance formats)
	def _paid(self, admit):
		cand = self._accepted(admit)
		cand.send_fee_link()
		cand.action_record_offline_payment(
			cand.net_fee_payable, f"UTR{admit}", send_mail=0, bank="State Bank"
		)
		cand.reload()
		return cand

	def test_e_receipt_layout_and_no_general_remarks(self):
		"""Electronic Fee Receipt: Payment Reference / Payment Date, no row for a fee not charged, the
		computer-generated line at the bottom, and no Remarks line for a payment that is not a bank transfer
		(only a transfer's own Receipt Remarks are printed; there are no general ones in Settings)."""
		cand = self._accepted("900000071")
		cand.hostel_required = "No"  # no Housing Fee
		cand.save()
		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTR900000071", send_mail=0, bank="SBI")
		cand.reload()
		self.assertEqual(cand.housing_fee, 0)
		frappe.flags.ignore_print_permissions = True
		self.addCleanup(setattr, frappe.flags, "ignore_print_permissions", False)

		def receipt():
			return frappe.get_print(
				CANDIDATE, cand.name, "CLAT Electronic Fee Receipt", doc=cand, no_letterhead=1
			)

		e = receipt()
		self.assertIn("Payment Reference :", e)
		self.assertIn("Payment Date :", e)
		self.assertNotIn("Instrument", e)
		self.assertNotIn("Housing Fee", e)  # not charged: no row
		self.assertIn("Refundable Deposit", e)
		self.assertIn(
			"*** This is a computer generated receipt, hence it does not require signature/seal. ***", e
		)
		self.assertIn('class="nf-foot"', e)  # at the bottom of the page
		self.assertNotIn("Remarks", e)
		self.assertNotIn("Allotment List)", e)
		self.assertFalse(frappe.get_meta("CLAT Admission Settings").has_field("e_receipt_remarks"))
		# a print format cached during a deploy (or a custom one) that still asks for them prints none
		from slcm.admission.clat import receipt as receipts

		self.assertIn(
			"slcm.admission.clat.receipt.clat_e_receipt_remarks", frappe.get_hooks("jinja")["methods"]
		)
		self.assertEqual(receipts.clat_e_receipt_remarks(cand), "")
		self.assertEqual(receipts.clat_receipt_remarks(cand, "e_receipt"), "")

	def test_fee_receipt_aid_total_layout_and_remarks(self):
		"""Fee Receipt: rows only for charged fees, financial aid (University Scholarship) comes off so the
		rows add up to the Total, a payment table (one row per payment), signed (no computer-generated line), and
		remarks from Settings."""
		saved = {
			f: frappe.db.get_single_value("CLAT Admission Settings", f)
			for f in ("fee_receipt_remarks", "fee_doc_signature")
		}
		for f, v in saved.items():
			self.addCleanup(frappe.db.set_single_value, "CLAT Admission Settings", f, v)
			frappe.db.set_single_value("CLAT Admission Settings", f, "")
		cand = self._accepted("900000072")
		cand.hostel_required = "No"  # no Housing Fee
		cand.financial_aid_status, cand.aid_tuition_fee = "Approved", 50000  # waiver on tuition
		cand.save()
		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTR900000072", send_mail=0, bank="Canara")
		cand.reload()
		frappe.flags.ignore_print_permissions = True
		self.addCleanup(setattr, frappe.flags, "ignore_print_permissions", False)

		def receipt():
			return frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Receipt", doc=cand, no_letterhead=1)

		def amt(v):
			return frappe.utils.fmt_money(v, precision=0, currency=None)

		r = receipt()
		self.assertNotIn("Housing Fee", r)
		# the waiver against its component, in brackets (Finance, 2026-12-15)
		self.assertIn(
			f'Less: University Financial Aid \u2013 Tuition and Facilities fee</td><td class="n">({amt(50000)})',
			r,
		)
		# rows add up: admission + (tuition - CLAT fees) + deposit + CLAT fees - aid = total - aid
		paid_total = cand.total_fee - cand.less_financial_aid
		self.assertEqual(
			paid_total, cand.fee_paid_amount + cand.less_counselling_fee + cand.less_confirmation_fee
		)
		self.assertIn(f'<td>Total</td><td class="n">{amt(paid_total)}</td>', r)
		self.assertIn(
			'<td class="c">Offline</td><td class="ref">UTR900000072</td>'
			f'<td class="n">{amt(cand.fee_paid_amount)}</td><td>Canara</td></tr>',
			r,
		)
		self.assertNotIn("computer generated", r)  # signed by the CFO (Finance, 2026-12-18)
		self.assertIn('class="nf-sign"', r)
		self.assertIn("These amounts will be transferred to the University from CLAT", r)  # default remarks

		frappe.db.set_single_value(
			"CLAT Admission Settings",
			"fee_receipt_remarks",
			"Received {{ amt(amount_paid) }} for AY {{ academic_year }}.",
		)
		r = receipt()
		self.assertIn(f"Received {amt(cand.fee_paid_amount)} for AY 2027-28.", r)
		self.assertNotIn("transferred to the University from CLAT", r)
		settings = frappe.get_doc("CLAT Admission Settings")
		settings.fee_receipt_remarks = "{{ unclosed"
		with self.assertRaisesRegex(frappe.ValidationError, "Fee Receipt Remarks"):
			settings.save()

	def test_fee_components_receipt_number_and_formats(self):
		cand = self._paid("900000070")
		# components from the programme's fee structure row (housing opted in fill_and_submit)
		self.assertEqual(
			(cand.admission_fee, cand.tuition_fee, cand.housing_fee, cand.refundable_deposit),
			(50000, 200000, 60000, 10000),
		)
		series = frappe.db.get_single_value("CLAT Admission Settings", "receipt_series") or "NLS-RPT-.#####"
		self.assertTrue(cand.receipt_number.startswith(series.split(".")[0]))
		self.assertEqual(cand.payment_bank, "State Bank")

		frappe.flags.ignore_print_permissions = True
		self.addCleanup(setattr, frappe.flags, "ignore_print_permissions", False)
		html = lambda fmt: frappe.get_print(CANDIDATE, cand.name, fmt, doc=cand, no_letterhead=1)  # noqa: E731
		e = html("CLAT Electronic Fee Receipt")
		self.assertIn("ELECTRONIC FEE RECEIPT", e)
		self.assertIn(cand.receipt_number, e)
		# tuition net of the fees paid to CLAT (200000 - 30000 - 20000), total = amount paid
		self.assertIn("1,50,000", e)
		self.assertIn("State Bank", e)
		r = html("CLAT Fee Receipt")
		self.assertIn("Confirmation Fee paid to CLAT", r)
		self.assertIn("3,20,000", r)  # gross total incl. the CLAT fees
		cert = html("CLAT Fee Certificate")
		self.assertIn("FEE STRUCTURE", cert)
		self.assertIn("2031-32", cert)  # BA LLB: five academic years

		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):
			portal.download_receipt(_tok(cand), kind="something")

	def test_annexure_i_follows_university_undertaking(self):
		"""Annexure-I (2026-12-21, the University's "BA LLB - Undertaking for 12th Marksheet/ Transfer/ Migration"):
		a BA LLB candidate's copy is the Class XII / Migration / Transfer undertaking filled with their name,
		admit card number, the round's CLAT year and Class XII deadline; the LL.M. copy keeps the LL.B. text."""
		import io
		import re

		from frappe.utils import format_date
		from pypdf import PdfReader

		def text(cand):
			frappe.set_user("Guest")
			portal.download_annexure(_tok(cand))
			frappe.set_user("Administrator")
			self.assertEqual(frappe.response.filename, f"Annexure-I-Undertaking-{cand.admit_card_number}.pdf")
			raw = "".join(p.extract_text() for p in PdfReader(io.BytesIO(frappe.response.filecontent)).pages)
			return re.sub(r" ([,.])", r"\1", re.sub(r"\s+", " ", raw))  # bold runs extract with a stray space

		self.addCleanup(frappe.set_user, "Administrator")
		ug_round = make_round(round_title=f"_Test CLAT {self._testMethodName} UG")
		ug = text(make_candidate(ug_round.name, admit="900000081", candidate_name="Asha Rao"))
		deadline = format_date(ug_round.class_xii_deadline, "MMMM d, yyyy")
		for phrase in (
			"Annexure-I",
			"NATIONAL LAW SCHOOL OF INDIA UNIVERSITY, BENGALURU",
			"UNDERTAKING FOR CLASS XII MARKSHEET / CERTIFICATE / MIGRATION / TRANSFER CERTIFICATE",
			"I Asha Rao, CLAT Admit Card No. 900000081 have not appeared for my Class XII examination",
			"I acknowledge that the Class XII examination is the qualifying examination",
			f"fail to submit the Class XII marksheet and certificate by {deadline}.",
			"Kindly allow me to get myself provisionally admitted now.",
			"Signature of the candidate:",
			"Name of the Candidate: Asha Rao",
			"CLAT 2027 Admit Card No: 900000081",
		):
			self.assertIn(phrase, ug)

		pg_round = make_round(round_title=f"_Test CLAT {self._testMethodName} PG", programme_level="PG")
		pg = text(
			make_candidate(pg_round.name, admit="900000082", programme_level="PG", candidate_name="Ravi K")
		)
		for phrase in (
			"Annexure-I",
			"UNDERTAKING FOR LL.B. (OR EQUIVALENT) MARKSHEET / CERTIFICATE / TRANSFER CERTIFICATE",
			"I have not written the LLB Examination / have not received the marksheet of my LL.B. examination",
			f"fail to submit the LL.B. marksheet and certificate by {format_date(pg_round.class_xii_deadline, 'MMMM d, yyyy')}.",
			"Kindly allow me to be admitted provisionally now.",
			"Name of the candidate: Ravi K",
			"CLAT 2027 Admit Card Number: 900000082",
		):
			self.assertIn(phrase, pg)
		self.assertNotIn("MIGRATION", pg)

	def test_portal_offers_fee_documents(self):
		"""The portal offers the Fee Receipt, the Fee Structure and (2026-12-20, Finance: a receipt against
		each transaction) the Electronic Fee Receipt of the online payment; the default is the Fee Receipt;
		anything else is refused."""
		cand = self._paid("900000073")
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Guest")
		self.assertTrue(portal.get_portal_data(_tok(cand))["fee"]["e_receipt"])
		with self.assertRaisesRegex(frappe.ValidationError, "Unknown fee document"):
			portal.download_receipt(_tok(cand), kind="annexure")
		for kind, name in (
			("receipt", "Fee-Receipt"),
			("certificate", "Fee-Structure"),
			("e_receipt", "Electronic-Fee-Receipt"),
		):
			portal.download_receipt(_tok(cand), kind=kind)
			self.assertTrue(frappe.response.filecontent.startswith(b"%PDF"))
			self.assertTrue(frappe.response.filename.startswith(name))
		portal.download_receipt(_tok(cand))
		self.assertTrue(frappe.response.filename.startswith("Fee-Receipt"))
		# the office still has it, and the fee received mail still carries it
		frappe.set_user("Administrator")
		from slcm.admission.clat.receipt import receipt_pdf

		self.assertTrue(receipt_pdf(cand, "e_receipt").startswith(b"%PDF"))

	def test_fee_certificate_before_payment(self):
		cand = self._accepted("900000071")
		from slcm.admission.clat.receipt import FORMATS

		self.assertTrue(cand.total_fee)
		frappe.set_user("Guest")
		data = portal.get_portal_data(_tok(cand))
		self.assertTrue(data["fee"]["certificate"])
		self.assertFalse(data["fee"]["receipt"])
		self.assertIn("certificate", FORMATS)

	def test_outstanding_fee_report(self):
		from slcm.admission.report.clat_outstanding_fee.clat_outstanding_fee import execute

		unpaid = self._accepted("900000072")
		paid = self._paid("900000073")
		_cols, data = execute({"admission_round": self.round.name})
		ids = {r["student_id"]: r for r in data}
		self.assertIn(unpaid.name, ids)
		self.assertNotIn(paid.name, ids)
		row = ids[unpaid.name]
		self.assertEqual(row["total"], unpaid.net_fee_payable)
		# several ticked values (the office app): any of them matches
		for statuses, found in (([unpaid.status, "Fee Pending"], True), (["Allotted", "Form Sent"], False)):
			_cols, data = execute({"admission_round": [self.round.name], "status": statuses})
			self.assertEqual(unpaid.name in {r["student_id"] for r in data}, found, statuses)

	# ------------------------------------------------------------------ stage reminders
	def _set_rules(self, rules):
		settings = frappe.get_single("CLAT Admission Settings")
		before = [r.as_dict() for r in settings.reminder_rules]

		def restore():
			s = frappe.get_single("CLAT Admission Settings")
			s.set("reminder_rules", [])
			for r in before:
				s.append(
					"reminder_rules",
					{
						k: r[k]
						for k in (
							"enabled",
							"stage",
							"timing",
							"deadline",
							"days",
							"send_time",
							"email_template",
							"programme_level",
							"note",
						)
					},
				)
			s.flags.ignore_mandatory = True
			s.save(ignore_permissions=True)

		self.addCleanup(restore)
		settings.set("reminder_rules", [])
		for r in rules:
			settings.append("reminder_rules", r)
		settings.flags.ignore_mandatory = True
		settings.save(ignore_permissions=True)

	def test_stage_reminders_go_once(self):
		from slcm.admission.clat.scheduler import due_stage_reminders, send_stage_reminders

		self.round.db_set({"status": "Active", "form_deadline": add_to_date(now_datetime(), days=2)})
		frappe.clear_document_cache("CLAT Admission Round", self.round.name)
		cand = make_candidate(self.round.name, "900000080")
		cand.send_form(send_mail=0)
		cand.reload()
		self.assertEqual(cand.status, "Form Sent")
		self.assertTrue(cand.stage_since)
		self._set_rules(
			[
				{
					"enabled": 1,
					"stage": "Form Sent",
					"timing": "Days before a deadline",
					"deadline": "Form deadline",
					"days": "2",
					"email_template": "CLAT - Form Reminder",
				},
				{
					"enabled": 1,
					"stage": "Form Sent",
					"timing": "Days after reaching the stage",
					"days": "0",
					"email_template": "CLAT - Form Reminder",
				},
				{
					"enabled": 0,
					"stage": "Form Sent",
					"timing": "Days after reaching the stage",
					"days": "0",
					"email_template": "CLAT - Interview Reminder",
				},
				{
					"enabled": 1,
					"stage": "Fee Pending",
					"timing": "Days after reaching the stage",
					"days": "0",
					"email_template": "CLAT - Form Reminder",
				},
			]
		)
		mine = lambda: [d for d in due_stage_reminders() if d[0] == cand.name]  # noqa: E731
		self.assertEqual(
			sorted(d[2] for d in mine()), [0, 2]
		)  # two rules on, the off one and other stage skipped
		send_stage_reminders()
		self.assertEqual(frappe.db.count("CLAT Reminder Log", {"candidate": cand.name}), 2)
		self.assertTrue(frappe.db.exists("Email Queue", {"reference_name": cand.name}))
		self.assertEqual(mine(), [])  # each reminder once
		frappe.db.delete("CLAT Reminder Log", {"candidate": cand.name})

	def test_timed_form_reminder_same_evening(self):
		"""Office process: login mail ~12:00, first reminder the same day at 20:00 to candidates still at
		Form Sent; not before 20:00, not by the daily run, not to someone whose form went out after 20:00."""
		from slcm.admission.clat.scheduler import due_stage_reminders, send_stage_reminders

		self.round.db_set({"status": "Active", "form_deadline": add_to_date(now_datetime(), days=2)})
		frappe.clear_document_cache("CLAT Admission Round", self.round.name)
		self._set_rules(
			[
				{
					"enabled": 1,
					"stage": "Form Sent",
					"timing": "Days after reaching the stage",
					"days": "0",
					"send_time": "20:00:00",
					"email_template": "CLAT - Form Reminder",
				}
			]
		)
		day = getdate(today())
		noon, evening = f"{day} 12:00:00", f"{day} 20:05:00"
		early = make_candidate(self.round.name, "900000081")
		early.send_form(send_mail=0)
		early.db_set("stage_since", noon)
		late = make_candidate(self.round.name, "900000082")
		late.send_form(send_mail=0)
		late.db_set("stage_since", f"{day} 21:30:00")
		mine = lambda **kw: {d[0] for d in due_stage_reminders(**kw)} & {early.name, late.name}  # noqa: E731

		self.assertEqual(mine(timed=True, now=f"{day} 19:45:00"), set())  # not yet
		self.assertEqual(mine(timed=False, now=evening), set())  # the daily run leaves timed rules out
		self.assertEqual(mine(timed=True, now=evening), {early.name})
		self.assertEqual(mine(timed=True, now=f"{day} 23:50:00"), {early.name})  # the late one never
		send_stage_reminders(timed=True, now=evening)
		self.assertTrue(frappe.db.exists("CLAT Reminder Log", {"candidate": early.name}))
		self.assertEqual(mine(timed=True, now=f"{day} 23:50:00"), set())  # once
		frappe.db.delete("CLAT Reminder Log", {"candidate": ["in", [early.name, late.name]]})

	# ------------------------------------------------------------------ undertakings
	def test_undertakings_hidden_until_switched_on(self):
		from slcm.admission.clat import undertakings

		title = "_Test CLAT Undertaking"
		if frappe.db.exists("CLAT Undertaking", title):
			frappe.delete_doc("CLAT Undertaking", title, force=1)
		u = frappe.get_doc(
			{
				"doctype": "CLAT Undertaking",
				"undertaking_title": title,
				"show_on_portal": 0,
				"show_from_stage": "All active candidates",
				"response_type": "Accept online and upload signed copy",
			}
		).insert(ignore_permissions=True)
		self.addCleanup(frappe.delete_doc, "CLAT Undertaking", title, force=1)
		cand = make_candidate(self.round.name, "900000090")
		cand.send_form(send_mail=0)
		mine = lambda: [x["name"] for x in portal.get_portal_data(_tok(cand))["undertakings"]]  # noqa: E731

		self.assertNotIn(title, mine())  # switched off
		with self.assertRaises(frappe.PermissionError):
			undertakings.submit_undertaking(_tok(cand), title, 1, "u.pdf", PDF)
		u.db_set({"show_on_portal": 1, "visible_from": add_to_date(now_datetime(), days=5)})
		self.assertNotIn(title, mine())  # not yet
		u.db_set("visible_from", add_to_date(now_datetime(), days=-1))
		self.assertIn(title, mine())

		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):
			portal.submit_undertaking(_tok(cand), title, 0, "u.pdf", PDF)  # must agree
		with self.assertRaises(frappe.ValidationError):
			portal.submit_undertaking(_tok(cand), title, 1)  # and upload
		portal.submit_undertaking(_tok(cand), title, 1, "u.pdf", PDF)
		frappe.set_user("Administrator")
		cand.reload()
		row = next(r for r in cand.undertakings if r.undertaking == title)
		self.assertEqual((row.status, row.accepted), ("Submitted", 1))
		self.assertTrue(row.signed_file)
		from slcm.admission.clat.documents import candidate_file_urls

		self.assertIn(row.signed_file, candidate_file_urls(cand.name))  # kept for the audit trail
		# the office accepts it: the candidate cannot replace it any more
		row.status = "Accepted"
		cand.save(ignore_permissions=True)
		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):
			portal.submit_undertaking(_tok(cand), title, 1, "u.pdf", PDF)

	def test_office_app_endpoints(self):
		"""Staff app (/clat-office): boot, overview, and verifying one document; a verifier sees
		only their own candidates and cannot change someone else's."""
		from slcm.admission.clat import office

		email = "clat_test_office_verifier@example.com"
		_user(email, VERIFIER_ROLE, first_name="Office Verifier")
		mine = make_candidate(self.round.name, "900000701", rank=1)
		other = make_candidate(self.round.name, "900000702", rank=2)
		fill_and_submit(mine)
		mine.reload()
		frappe.db.set_value(CANDIDATE, mine.name, "verifier", email)

		boot = office.get_boot()
		self.assertIn("Provisionally Verified", boot["statuses"])
		self.assertTrue(boot["can"]["write"])
		self.assertIn("schedule_interview", [a["value"] for a in boot["bulk_actions"]])
		ov = office.get_overview(self.round.name)
		self.assertEqual(ov["total"], 2)
		self.assertEqual(ov["by_status"].get("Form Submitted"), 1)
		with self.assertRaises(frappe.ValidationError):
			office.get_overview("No Such Round")
		# several rounds (the Dashboard's Round filter): their candidates together, one line per round
		second = make_round(round_title="_Test CLAT 2027 UG Second")
		make_candidate(second.name, "900000703", rank=3)
		both = office.get_overview(frappe.as_json([self.round.name, second.name]))
		self.assertEqual(both["total"], 3)
		self.assertEqual(
			{r["name"]: r["total"] for r in both["rounds"]}, {self.round.name: 2, second.name: 1}
		)
		self.assertEqual(office.get_overview([second.name])["total"], 1)
		for bad in ([self.round.name, "No Such Round"], [["in", "x"]], '["No Such Round"]'):
			with self.assertRaises(frappe.ValidationError):
				office.get_overview(bad)

		row = next(d for d in mine.documents if d.file)
		doc = frappe.get_doc(CANDIDATE, mine.name)
		with self.assertRaises(frappe.ValidationError):  # only the second check returns a document
			doc.action_set_document_status(row.name, "Returned for Correction", "Blurred scan")
		with self.assertRaises(frappe.ValidationError):  # Not Verified needs a reason
			doc.action_set_document_status(row.name, "Not Verified")
		with self.assertRaises(frappe.ValidationError):
			doc.action_set_document_status(row.name, "Approved")
		with self.assertRaises(frappe.ValidationError):
			doc.action_set_document_status("not-a-row", "Verified")
		doc.action_set_document_status(row.name, "Not Verified", "Blurred scan")
		r = next(d for d in frappe.get_doc(CANDIDATE, mine.name).documents if d.name == row.name)
		self.assertEqual((r.verification_status, r.remarks), ("Not Verified", "Blurred scan"))

		frappe.set_user(email)
		try:
			self.assertTrue(office.get_boot()["verifier_scoped"])
			self.assertEqual(office.get_overview(self.round.name)["total"], 1)  # only their own
			self.assertEqual(office.get_overview([self.round.name, second.name])["total"], 1)
			frappe.get_doc(CANDIDATE, mine.name).action_set_document_status(row.name, "Verified")
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc(CANDIDATE, other.name).action_set_document_status("x", "Verified")
		finally:
			frappe.set_user("Administrator")
		r = next(d for d in frappe.get_doc(CANDIDATE, mine.name).documents if d.name == row.name)
		self.assertEqual(r.verification_status, "Verified")

	def test_office_app_records(self):
		"""Staff app add / edit / delete: only the CLAT record types, view-only ones stay read-only,
		bulk edits only editable fields, and a verifier can't delete candidates."""
		from slcm.admission.clat import office

		with self.assertRaises(frappe.ValidationError):
			office.get_record_meta("users")  # not a CLAT record type
		meta = office.get_record_meta("candidates")
		self.assertEqual(meta["doctype"], CANDIDATE)
		self.assertTrue(meta["can"]["delete"])
		self.assertIn("CLAT Candidate Document", meta["children"])
		status = next(f for f in meta["fields"] if f["fieldname"] == "status")
		self.assertTrue(status.get("read_only"))
		pay = office.get_record_meta("payments")
		self.assertFalse(pay["can"]["write"] or pay["can"]["delete"] or pay["can"]["create"])
		self.assertTrue(
			all(f.get("read_only") for f in pay["fields"] if f["fieldtype"] not in office.NO_VALUE)
		)
		self.assertFalse(office.get_record_meta("settings")["can"]["delete"])

		a = make_candidate(self.round.name, "900000711", rank=1)
		b = make_candidate(self.round.name, "900000712", rank=2)
		res = office.bulk_update("candidates", [a.name, b.name], "horizontal_category", "W")
		self.assertEqual(sorted(res["done"]), sorted([a.name, b.name]))
		self.assertEqual(frappe.db.get_value(CANDIDATE, a.name, "horizontal_category"), "W")
		with self.assertRaises(frappe.ValidationError):
			office.bulk_update("candidates", [a.name], "status", "Enrolled")  # workflow field, read-only
		with self.assertRaises(frappe.ValidationError):
			office.bulk_update("candidates", [a.name], "documents", "")  # child table
		with self.assertRaises(frappe.PermissionError):
			office.bulk_delete("payments", ["x"])
		with self.assertRaises(frappe.PermissionError):
			office.bulk_delete("settings", ["x"])
		with self.assertRaises(frappe.ValidationError):
			office.bulk_delete("candidates", [])

		email = "clat_test_office_verifier@example.com"
		_user(email, VERIFIER_ROLE, first_name="Office Verifier")
		frappe.db.set_value(CANDIDATE, a.name, "verifier", email)
		frappe.set_user(email)
		try:
			can_delete = bool(frappe.has_permission(CANDIDATE, "delete"))
			if can_delete:
				res = office.bulk_delete("candidates", [b.name])  # not theirs: refused per record
				self.assertEqual([f["name"] for f in res["failed"]], [b.name])
			else:
				with self.assertRaises(frappe.PermissionError):
					office.bulk_delete("candidates", [b.name])
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists(CANDIDATE, b.name))
		res = office.bulk_delete("candidates", [b.name])
		self.assertEqual(res["done"], [b.name])
		self.assertFalse(frappe.db.exists(CANDIDATE, b.name))

	def test_office_appearance_checked_and_in_boot(self):
		"""Settings → Appearance: a bad colour or a private logo is refused; the boot carries the look."""
		from slcm.admission.clat import office

		s = frappe.get_single("CLAT Admission Settings")
		s.brand_color = "maroon"
		with self.assertRaises(frappe.ValidationError):
			s.save()
		s.reload()
		s.app_logo = "/private/files/logo.png"
		with self.assertRaises(frappe.ValidationError):
			s.save()
		s.reload()
		s.update(
			{
				"app_name": "  NLSIU Admissions ",
				"brand_color": "#1e3a8a",
				"app_logo": "",
				"body_font": "Inter",
			}
		)
		s.save()
		self.assertEqual((s.app_name, s.brand_color), ("NLSIU Admissions", "#1E3A8A"))
		look = office.get_boot()["appearance"]
		self.assertEqual(look["app_name"], "NLSIU Admissions")
		self.assertEqual(look["brand_color"], "#1E3A8A")
		self.assertEqual(look["body_font"], "Inter")
		s.update({"app_name": "", "brand_color": ""})
		s.save()  # blanks fall back to the defaults
		self.assertEqual((s.app_name, s.brand_color), ("CLAT Admissions", "#920C24"))

	def test_field_change_request_approve_and_reject(self):
		"""A locked (Consortium) field: the candidate asks with a reason; an approver in Settings (or an
		admin) approves, which opens the field, or rejects with a reason, which keeps it locked."""
		from slcm.admission.clat import field_changes

		_import_rows(
			self.round.name,
			[
				(
					2,
					{
						"admit_card_number": "900000131",
						"candidate_name": "Change Request Candidate",
						"email": "clat900000131@example.com",
						"gender": "Female",
						"mobile": "9000000131",
					},
				)
			],
		)
		cand = frappe.get_doc(
			CANDIDATE, {"admission_round": self.round.name, "admit_card_number": "900000131"}
		)
		cand.send_form()
		approver = _user("fcr.approver@example.com", "Admission Manager")
		outsider = _user("fcr.outsider@example.com", "Admission Manager")
		settings = frappe.get_single("CLAT Admission Settings")
		before = [r.user for r in settings.field_change_approvers]
		settings.set("field_change_approvers", [{"user": approver}])
		settings.save()
		self.addCleanup(_set_field_change_approvers, before)  # portal logins commit: put it back by hand

		frappe.set_user("Guest")
		tok = _tok(cand)
		fc = portal.get_portal_data(tok)["field_changes"]
		self.assertTrue(fc["can_request"])
		self.assertEqual([f["field"] for f in fc["fields"]], ["gender", "mobile"])
		with self.assertRaises(frappe.ValidationError):  # not a locked field
			portal.request_field_change(tok, "city", "My city is spelt wrongly here.")
		with self.assertRaises(frappe.ValidationError):  # no real reason
			portal.request_field_change(tok, "mobile", "pls")
		data = portal.request_field_change(tok, "mobile", "My mobile number has changed to 9811111111.")
		self.assertEqual(data["field_changes"]["requests"][0]["status"], "Pending")
		self.assertTrue(next(f for f in data["field_changes"]["fields"] if f["field"] == "mobile")["pending"])
		with self.assertRaises(frappe.ValidationError):  # one waiting request per field
			portal.request_field_change(tok, "mobile", "Asking again for the same mobile change.")
		portal.request_field_change(tok, "gender", "The gender in my CLAT record is wrong.")
		mobile_req, gender_req = (
			frappe.db.get_value(field_changes.REQUEST, {"candidate": cand.name, "field_name": f}, "name")
			for f in ("mobile", "gender")
		)
		# the approvers hear of each request
		frappe.set_user("Administrator")
		office_mail = frappe.get_all(
			"Email Queue",
			filters={"reference_doctype": field_changes.REQUEST, "reference_name": mobile_req},
			pluck="name",
		)
		self.assertEqual(len(office_mail), 1)
		q = frappe.get_doc("Email Queue", office_mail[0])
		self.assertEqual([r.recipient for r in q.recipients], [approver])
		self.assertIn("My mobile number has changed", q.message)
		mails_before = _link_mails(cand.name)

		# someone not named in Settings may not decide (nor list)
		frappe.set_user(outsider)
		try:
			self.assertFalse(field_changes.may_decide())
			with self.assertRaises(frappe.PermissionError):
				field_changes.decide_request(mobile_req, "Approved")
			with self.assertRaises(frappe.PermissionError):
				field_changes.list_requests()
		finally:
			frappe.set_user("Administrator")

		# the approver approves the mobile: it opens for the candidate
		frappe.set_user(approver)
		try:
			mine = [r for r in field_changes.list_requests()["rows"] if r["candidate"] == cand.name]
			self.assertEqual(len(mine), 2)
			field_changes.decide_request(mobile_req, "Approved", "Please update it.")
			with self.assertRaises(frappe.ValidationError):  # decided once only
				field_changes.decide_request(mobile_req, "Rejected", "Changed my mind.")
		finally:
			frappe.set_user("Administrator")
		# the admin (not in Settings) rejects the gender: a reason is required, and it stays locked
		self.assertTrue(field_changes.may_decide())
		with self.assertRaises(frappe.ValidationError):
			field_changes.decide_request(gender_req, "Rejected")
		field_changes.decide_request(gender_req, "Rejected", "The CLAT record matches your admit card.")

		# the candidate hears of each decision
		decided = frappe.get_all(
			"Email Queue",
			filters={"reference_doctype": CANDIDATE, "reference_name": cand.name},
			fields=["message"],
			order_by="creation desc",
			limit=_link_mails(cand.name) - mails_before,
		)
		self.assertEqual(len(decided), 2)
		text = " ".join(m.message for m in decided)
		self.assertIn("has been approved", text)
		self.assertIn("could not be approved", text)
		self.assertIn("The CLAT record matches your admit card.", text)

		frappe.set_user("Guest")
		data = portal.get_portal_data(tok)
		self.assertEqual(data["locked_fields"], ["gender"])
		statuses = {r["field"]: (r["status"], r["decision_note"]) for r in data["field_changes"]["requests"]}
		self.assertEqual(statuses["mobile"], ("Approved", "Please update it."))
		self.assertEqual(statuses["gender"], ("Rejected", "The CLAT record matches your admit card."))
		c = portal.save_form(tok, {"mobile": "9811111111", "gender": "Male"}, 0)["candidate"]
		self.assertEqual((c["mobile"], c["gender"]), ("9811111111", "Female"))
		frappe.set_user("Administrator")

	# ------------------------------------------------------------------ CLAT Admin, document access
	def test_clat_admin_full_access(self):
		"""CLAT Admin alone: the same rights as System Manager on every CLAT DocType (permlevel 1 too),
		the reports, Mail Templates, every candidate (never verifier-scoped), and the review / approval steps."""
		from slcm.admission.clat import field_changes
		from slcm.admission.clat.permissions import can_review_corrections, is_verifier_scoped

		cand = make_candidate(self.round.name, "900000611")
		admin = _user("clat-admin-only@example.com", "CLAT Admin")
		frappe.set_user(admin)
		doctypes = frappe.get_all("DocType", filters={"name": ["like", "CLAT %"], "istable": 0}, pluck="name")
		self.assertIn(CANDIDATE, doctypes)
		for dt in doctypes:
			self.assertTrue(frappe.has_permission(dt, "read"), dt)
			sm = frappe.get_all(
				"DocPerm", filters={"parent": dt, "role": "System Manager", "permlevel": 0}, fields=["*"]
			)[0]
			for ptype in ("write", "create", "delete", "report", "export", "print", "email", "share"):
				# a Single cannot be deleted whatever the rule says
				expected = bool(sm[ptype]) and not (ptype == "delete" and frappe.get_meta(dt).issingle)
				self.assertEqual(bool(frappe.has_permission(dt, ptype)), expected, f"{dt}: {ptype}")
		for level in (0, 1):
			self.assertIn(level, frappe.get_meta(CANDIDATE).get_permlevel_access("write", user=admin))
		self.assertTrue(frappe.has_permission("Email Template", "write"))
		self.assertTrue(frappe.has_permission("SLCM Payment Request", "read"))
		for report in frappe.get_all("Report", filters={"name": ["like", "CLAT %"]}, pluck="name"):
			self.assertTrue(frappe.get_doc("Report", report).is_permitted(), report)
		self.assertFalse(is_verifier_scoped(admin))
		self.assertTrue(frappe.get_doc(CANDIDATE, cand.name).has_permission("write"))
		self.assertIn(cand.name, frappe.get_list(CANDIDATE, pluck="name"))
		self.assertTrue(can_review_corrections())
		self.assertTrue(field_changes.may_decide())

	def test_staff_upload_in_document_row_opens_for_other_staff(self):
		"""A file uploaded from the staff app (unattached, private) into a document row is attached to the
		candidate on save, so other office users can open it (it used to give them 403)."""
		from frappe.core.doctype.file.utils import find_file_by_url

		cand = make_candidate(self.round.name, "900000612")
		cand.send_form()
		uploader = _user("clat-officer-upload@example.com", "Admission Officer")
		viewer = _user("clat-admin-viewer@example.com", "CLAT Admin")
		frappe.set_user(uploader)
		f = frappe.get_doc(
			{"doctype": "File", "file_name": "staff_upload.pdf", "is_private": 1, "content": _pdf_bytes()}
		).insert()
		self.assertFalse(f.attached_to_doctype)
		doc = frappe.get_doc(CANDIDATE, cand.name)
		doc.documents[0].file = f.file_url
		doc.save()
		self.assertEqual(
			frappe.db.get_value("File", f.name, ["attached_to_doctype", "attached_to_name"]),
			(CANDIDATE, cand.name),
		)
		frappe.set_user(viewer)
		self.assertTrue(find_file_by_url(f.file_url))

		# a URL pasted from someone else's file is not attached: no access through a pasted link
		frappe.set_user("Administrator")
		other = frappe.get_doc(
			{"doctype": "File", "file_name": "not_mine.pdf", "is_private": 1, "content": _pdf_bytes(300)}
		).insert()
		frappe.set_user(uploader)
		doc = frappe.get_doc(CANDIDATE, cand.name)
		doc.documents[1].file = other.file_url
		doc.save()
		self.assertFalse(frappe.db.get_value("File", other.name, "attached_to_doctype"))

	def test_view_document_after_session_ended_goes_to_login(self):
		"""A portal View link opened after the session ended sends the candidate to the login page
		(it showed a bare 403 'not enough permissions' page)."""
		frappe.set_user("Guest")
		portal.view_document("x" * 43, "Class X Marksheet")
		self.assertEqual(frappe.local.response.get("type"), "redirect")
		self.assertEqual(frappe.local.response.get("location"), "/clat-admission")
		frappe.local.response.pop("type", None)
		frappe.local.response.pop("location", None)

	def test_clat_admin_opens_payment_proof_and_fee_pdfs(self):
		"""CLAT Admin alone opens a candidate's bank transfer proof (a private file) and prints the fee
		PDFs, and may correct the transfer details (permlevel 1)."""
		from frappe.core.doctype.file.utils import find_file_by_url

		from slcm.admission.clat.receipt import receipt_pdf

		cand = self._accepted("900000613")
		cand.send_fee_link()
		frappe.db.delete("CLAT Offline Payment", {"utr": ["like", "HDFC0000ADM%"]})
		form = {
			"payment_date": today(),
			"utr": "HDFC0000ADM111",
			"amount": cand.net_fee_payable - 1,
			"account_holder_name": "Ravi Kumar",
			"bank_name": "HDFC",
			"ifsc": "HDFC0000361",
		}
		frappe.set_user("Guest")
		portal.submit_offline_payment(_tok(cand), form, "proof.pdf", PDF)
		frappe.set_user("Administrator")
		ofp = frappe.get_doc("CLAT Offline Payment", {"candidate": cand.name})

		frappe.set_user(_user("clat-admin-fees@example.com", "CLAT Admin"))
		self.assertTrue(find_file_by_url(ofp.proof))
		self.assertTrue(frappe.has_permission(CANDIDATE, "print", cand.name))
		self.assertTrue(receipt_pdf(frappe.get_doc(CANDIDATE, cand.name), "certificate").startswith(b"%PDF"))
		self.assertIn(1, frappe.get_meta("CLAT Offline Payment").get_permlevel_access("write"))
