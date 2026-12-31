# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Finance's CLAT fee items (2026-12-15):

- University Financial Aid as a fee waiver per component (Tuition and Facilities, Housing only), as
  SLCM's University Financial Aid: caps, net fee, portal, the three fee PDFs, Zoho, the Outstanding
  Fee report, the data patch and the hand-over to SLCM on conversion
- Fee Structure: intro, note and bank note from Settings; University Scholarship rows always, signature
  and bank account (Fee Certificate Settings when Settings has none), one A4 sheet (2026-12-18)
- Bulk Approve / Reject of bank transfers from an Excel sheet (preview, apply, permissions)
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt, today
from frappe.utils.xlsxutils import make_xlsx

from slcm.admission.clat import offline_bulk, portal
from slcm.admission.clat.defaults import apply_defaults
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	CANDIDATE,
	IGNORE_TEST_RECORD_DEPENDENCIES,  # read by the test runner
	PDF,
	_tok,
	_user,
	cleanup_test_data,
	fill_and_submit,
	make_candidate,
	make_round,
)

OFFLINE = "CLAT Offline Payment"
SETTINGS = "CLAT Admission Settings"
ROUND_DT = "CLAT Admission Round"
DASH = "\u2013"  # the en dash in Finance's row labels, e.g. Fee Waiver <dash> Housing fee


def amt(v) -> str:
	"""As the fee PDFs print an amount (the site's number format)."""
	return frappe.utils.fmt_money(v, precision=0, currency=None)


class TestCLATFeeFinanceItems(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		apply_defaults()
		cls._auto_mails = frappe.db.get_single_value(SETTINGS, "auto_send_mails")
		if not frappe.db.get_value("Programme", {}, "name"):
			raise cls.skipTest(cls, "needs at least one Programme")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.set_single_value(SETTINGS, "auto_send_mails", cls._auto_mails)
		cleanup_test_data()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value(SETTINGS, "auto_send_mails", 0)
		self.round = make_round(round_title=f"_Test CLAT {self._testMethodName}")

	def tearDown(self):
		frappe.set_user("Administrator")

	# ------------------------------------------------------------------ helpers
	def _accepted(self, admit):
		cand = make_candidate(self.round.name, admit)
		cand.send_form()
		fill_and_submit(cand)  # opts for University accommodation: Housing Fee charged
		cand.reload()
		cand.record_verification("Verified")
		cand.mark_provisionally_accepted()
		return cand

	def _with_aid(self, admit, tuition=40000, housing=10000):
		cand = self._accepted(admit)
		cand.financial_aid_status = "Approved"
		cand.aid_tuition_fee, cand.aid_housing_fee = tuition, housing
		cand.save_as_system()
		return cand

	def _transfer(self, cand, utr, amount):
		frappe.set_user("Guest")
		try:
			portal.submit_offline_payment(
				_tok(cand),
				{
					"payment_date": today(),
					"utr": utr,
					"amount": amount,
					"account_holder_name": "Ravi Kumar",
					"bank_name": "HDFC Bank",
					"ifsc": "HDFC0000361",
				},
				"proof.pdf",
				PDF,
			)
		finally:
			frappe.set_user("Administrator")
		return frappe.get_doc(OFFLINE, {"utr": utr})

	def _sheet(self, rows) -> str:
		content = make_xlsx(rows, "Awaiting Approval").getvalue()
		f = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"clat-review-{frappe.generate_hash(length=6)}.xlsx",
				"is_private": 1,
				"content": content,
			}
		).insert(ignore_permissions=True)
		return f.file_url

	# ------------------------------------------------------------------ financial aid by component
	def test_aid_by_component_caps_and_net_fee(self):
		"""The waiver is per component (tuition and housing only), capped at the fee it waives, and
		comes off the Net Fee Payable; the total is the two together."""
		cand = self._accepted("900000201")
		due = cand.net_fee_payable
		clat_fees = flt(cand.less_counselling_fee) + flt(cand.less_confirmation_fee)
		tuition_left = flt(cand.tuition_fee) - clat_fees
		self.assertTrue(cand.housing_fee, "the test candidate opted for accommodation")

		cand.financial_aid_status = "Approved"
		cand.aid_tuition_fee, cand.aid_housing_fee = 40000, 10000
		cand.save_as_system()
		self.assertEqual(
			(
				cand.less_aid_tuition_fee,
				cand.less_aid_housing_fee,
				cand.less_financial_aid,
				cand.financial_aid_amount,
			),
			(40000, 10000, 50000, 50000),
		)
		self.assertEqual(cand.net_fee_payable, due - 50000)

		# more than the fee it waives: refused when the office enters it
		cand.aid_tuition_fee = tuition_left + 1
		with self.assertRaisesRegex(frappe.ValidationError, "more than the fee it waives"):
			cand.save_as_system()
		cand.reload()
		cand.aid_housing_fee = cand.housing_fee + 1
		with self.assertRaisesRegex(frappe.ValidationError, "more than the fee it waives"):
			cand.save_as_system()
		cand.reload()
		cand.aid_tuition_fee = -5
		with self.assertRaisesRegex(frappe.ValidationError, "can't be negative"):
			cand.save_as_system()
		cand.reload()

		# the fee drops later (accommodation given up): the housing waiver is only capped, no error
		cand.hostel_required = "No"
		cand.save_as_system()
		self.assertEqual(
			(cand.housing_fee, cand.less_aid_housing_fee, cand.less_financial_aid), (0, 0, 40000)
		)
		self.assertEqual(cand.aid_housing_fee, 10000)  # what the office approved is kept

		# not approved: nothing comes off
		cand.financial_aid_status = "Rejected"
		cand.save_as_system()
		self.assertEqual((cand.less_financial_aid, cand.less_aid_tuition_fee), (0, 0))

	def test_aid_after_payment_keeps_the_paid_fee(self):
		cand = self._with_aid("900000202")
		paid_net = cand.net_fee_payable
		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTRAID0202", send_mail=0)
		cand.reload()
		cand.aid_tuition_fee = 60000  # raised after payment: reimbursed, the paid fee stays
		cand.save_as_system()
		self.assertEqual(
			(cand.net_fee_payable, cand.less_aid_tuition_fee, cand.financial_aid_amount),
			(paid_net, 40000, 70000),
		)

	def test_aid_on_portal_pdfs_zoho_and_outstanding(self):
		from slcm.admission.report.clat_outstanding_fee.clat_outstanding_fee import execute as outstanding
		from slcm.slcm.report.fee_payment_zoho_journal_upload.journal_builders import _clat_credits

		cand = self._with_aid("900000203")
		clat_fees = flt(cand.less_counselling_fee) + flt(cand.less_confirmation_fee)
		tuition_net = flt(cand.tuition_fee) - clat_fees - 40000
		housing_net = flt(cand.housing_fee) - 10000

		frappe.set_user("Guest")
		fee = portal.get_portal_data(_tok(cand))["fee"]
		frappe.set_user("Administrator")
		self.assertEqual(fee["aid"], {"tuition_fee": 40000, "housing_fee": 10000})

		# unpaid: the Outstanding Fee report nets each waiver off its own component
		row = next(
			r for r in outstanding({"admission_round": self.round.name})[1] if r["student_id"] == cand.name
		)
		self.assertEqual((row["tuition_fee"], row["housing_fee"]), (tuition_net, housing_net))
		self.assertEqual(row["total"], cand.net_fee_payable)

		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTRAID0203", send_mail=0)
		cand.reload()
		frappe.flags.ignore_print_permissions = True
		self.addCleanup(setattr, frappe.flags, "ignore_print_permissions", False)
		e = frappe.get_print(CANDIDATE, cand.name, "CLAT Electronic Fee Receipt", doc=cand, no_letterhead=1)
		# each component net of its own waiver; the rows add up to the amount paid
		self.assertIn(f'Tuition and Facilities fee</td><td class="n">{amt(tuition_net)}', e)
		self.assertIn(f'Housing Fee</td><td class="n">{amt(housing_net)}', e)
		self.assertEqual(
			flt(cand.admission_fee) + tuition_net + housing_net + flt(cand.refundable_deposit),
			cand.fee_paid_amount,
		)
		self.assertNotIn("Remarks", e)  # 2026-12-31: no general remarks on the e-receipt
		r = frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Receipt", doc=cand, no_letterhead=1)
		# Finance 2026-12-29: "University Financial Aid" on the Fee Receipt (was University Scholarship)
		self.assertIn(f"Less: University Financial Aid {DASH} Tuition and Facilities fee", r)
		self.assertIn(f"Less: University Financial Aid {DASH} Housing Fee", r)
		self.assertNotIn("University Scholarship", r)
		self.assertIn(f"({amt(10000)})", r)
		self.assertNotIn("- " + amt(50000), r)  # no minus sign: brackets

		# Zoho: one credit per component, each net of its waiver, adding up to the amount
		credits = _clat_credits(cand, cand.fee_paid_amount)
		self.assertAlmostEqual(sum(a for _l, a in credits), cand.fee_paid_amount, places=2)
		self.assertIn(round(housing_net, 2), [round(a, 2) for _l, a in credits])

		# Fee Structure (printed last: a print in a test drops the writes that follow it): heading and
		# the waiver against each component (first year)
		cert = frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Certificate", doc=cand, no_letterhead=1)
		self.assertNotIn("For Education Loan Purpose", cert)  # Finance, 2026-12-18
		self.assertIn(f"Less: University Financial Aid {DASH} Tuition and Facilities fee", cert)
		self.assertIn(f"Less: University Financial Aid {DASH} Housing fee", cert)
		self.assertNotIn("University Scholarship", cert)  # renamed 2026-12-29
		self.assertIn(f"({amt(40000)})", cert)
		self.assertIn(f"({amt(10000)})", cert)

	def test_fee_structure_intro_and_bank_note_from_settings(self):
		saved = {
			f: frappe.db.get_single_value(SETTINGS, f)
			for f in ("fee_structure_intro", "fee_structure_bank_note", "bank_account_number")
		}
		self.addCleanup(lambda: [frappe.db.set_single_value(SETTINGS, f, v) for f, v in saved.items()])
		cand = self._accepted("900000204")

		def html():
			return frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Certificate", doc=cand, no_letterhead=1)

		default = html()
		self.assertNotIn("For Education Loan Purpose", default)
		self.assertIn("is required to pay following fee", default)
		frappe.db.set_single_value(
			SETTINGS, "fee_structure_intro", "Finance intro for {{ candidate_name }}, AY {{ academic_year }}."
		)
		frappe.db.set_single_value(
			SETTINGS, "fee_structure_bank_note", "Remit by bank transfer to the HDFC account below."
		)
		frappe.db.set_single_value(SETTINGS, "bank_account_number", "50200000000000")
		custom = html()
		self.assertIn(f"Finance intro for {cand.candidate_name}, AY ", custom)
		self.assertNotIn("is required to pay following fee", custom)
		self.assertIn("Remit by bank transfer to the HDFC account below.", custom)

	def test_patch_moves_single_aid_to_tuition(self):
		from slcm.patches.v2_0 import clat_aid_by_component

		cand = self._accepted("900000205")
		due = cand.net_fee_payable
		# as before the change: one approved amount, no component waiver
		frappe.db.set_value(
			CANDIDATE,
			cand.name,
			{
				"financial_aid_status": "Approved",
				"financial_aid_amount": 30000,
				"aid_tuition_fee": 0,
				"aid_housing_fee": 0,
			},
		)
		clat_aid_by_component.execute()
		clat_aid_by_component.execute()  # safe to run twice
		cand.reload()
		self.assertEqual(
			(cand.aid_tuition_fee, cand.aid_housing_fee, cand.less_aid_tuition_fee), (30000, 0, 30000)
		)
		self.assertEqual(cand.net_fee_payable, due - 30000)

	def test_conversion_records_slcm_university_financial_aid(self):
		from slcm.admission.clat.student import record_financial_aid

		student = frappe.db.get_value("Student Master", {}, "name")
		if not student:
			self.skipTest("needs a Student Master")
		taken = frappe.get_all("University Financial Aid", {"student": student}, pluck="academic_year")
		year = frappe.db.get_value("Academic Year", {"name": ["not in", taken or [""]]}, "name")
		if not year:
			self.skipTest("needs an Academic Year without aid for that student")
		cand = self._with_aid("900000206")
		cand.academic_year = year
		name = record_financial_aid(cand, student)
		ufa = frappe.get_doc("University Financial Aid", name)
		self.assertEqual(
			(ufa.tuition_facilities, ufa.hostel_mess, ufa.total_financial_aid), (40000, 10000, 50000)
		)
		self.assertEqual(ufa.status_of_acceptance, "Accepted")
		self.assertEqual(record_financial_aid(cand, student), name)  # once per student and year

	# ------------------------------------------------------------------ bulk approve from Excel
	def test_bulk_review_preview_and_apply(self):
		one = self._accepted("900000207")
		two = self._accepted("900000208")
		for c in (one, two):
			c.send_fee_link()
		frappe.db.delete(OFFLINE, {"utr": ["like", "BULKUTR%"]})
		p1 = self._transfer(one, "BULKUTR0001", one.net_fee_payable)  # full fee: books it
		p2 = self._transfer(two, "BULKUTR0002", 100000)  # wrong details: rejected
		p3 = self._transfer(two, "BULKUTR0003", 50000)  # left for later (no action)

		head = offline_bulk.HEADERS
		url = self._sheet(
			[
				head,
				[p1.name, "", "", p1.utr, p1.amount, "", "", "Approve", ""],
				[p2.name, "", "", p2.utr, p2.amount, "", "", "reject", "Not in the bank statement"],
				[p3.name, "", "", p3.utr, p3.amount, "", "", "", ""],
				["", "", "", "BULKUTR0003", 49000, "", "", "Approve", ""],  # amount differs
				["", "", "", "NOSUCHUTR99", 1, "", "", "Approve", ""],  # unknown
				[p2.name, "", "", "", "", "", "", "Reject", ""],  # same payment again, no reason
				[p3.name, "", "", "", "", "", "", "Maybe", ""],  # bad action
			]
		)
		preview = offline_bulk.review_offline_sheet(url, apply=0)
		self.assertEqual(preview["summary"], {"approve": 1, "reject": 1, "skipped": 1, "errors": 4})
		errors = {r["row"]: r["error"] for r in preview["rows"] if r["error"]}
		self.assertIn("not the payment's amount", errors[5])
		self.assertIn("No bank transfer", errors[6])
		self.assertIn("Same payment as row 3", errors[7])
		self.assertIn("Approve or Reject", errors[8])
		self.assertEqual(
			frappe.db.get_value(OFFLINE, p1.name, "status"), "Pending Verification"
		)  # preview only

		done = offline_bulk.review_offline_sheet(url, apply=1, send_mail=0)
		self.assertEqual(
			(done["approved"], done["rejected"], done["fee_paid"], done["failed"]), (1, 1, 1, [])
		)
		self.assertEqual(frappe.db.get_value(OFFLINE, p1.name, "status"), "Accepted")
		self.assertEqual(
			frappe.db.get_value(OFFLINE, p2.name, ["status", "office_remarks"]),
			("Rejected", "Not in the bank statement"),
		)
		self.assertEqual(frappe.db.get_value(OFFLINE, p3.name, "status"), "Pending Verification")
		self.assertEqual(frappe.db.get_value(CANDIDATE, one.name, "university_fee_status"), "Paid")

		# the same sheet again: nothing left to do, each row says why
		again = offline_bulk.review_offline_sheet(url, apply=0)
		self.assertEqual(again["summary"]["approve"] + again["summary"]["reject"], 0)
		self.assertIn("Already Approved", {r["row"]: r["error"] for r in again["rows"]}[2])

	def test_bulk_review_needs_write_permission(self):
		user = "clat-bulk-noaccess@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "No Access", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		url = self._sheet([offline_bulk.HEADERS])
		frappe.set_user(user)
		with self.assertRaises(frappe.PermissionError):
			offline_bulk.review_offline_sheet(url, apply=0)
		with self.assertRaises(frappe.PermissionError):
			offline_bulk.download_offline_review_sheet()

	def test_review_sheet_download_lists_awaiting_transfers(self):
		cand = self._accepted("900000209")
		cand.send_fee_link()
		frappe.db.delete(OFFLINE, {"utr": ["like", "DLUTR%"]})
		p = self._transfer(cand, "DLUTR00001", 1000)
		offline_bulk.download_offline_review_sheet()
		from io import BytesIO

		from openpyxl import load_workbook

		ws = load_workbook(BytesIO(frappe.response.filecontent)).active
		values = [[c.value for c in row] for row in ws.iter_rows()]
		self.assertEqual(values[0][:2], ["Payment ID", "Admit Card No."])
		self.assertIn(p.name, [r[0] for r in values[1:]])

	# ------------------------------------------------------------------ Bulk Approval page
	def test_bulk_approval_page_lists_and_decides(self):
		one = self._accepted("900000221")
		two = self._accepted("900000222")
		for c in (one, two):
			c.send_fee_link()
			c.reload()
		frappe.db.delete(OFFLINE, {"utr": ["like", "PAGEUTR%"]})
		p1 = self._transfer(one, "PAGEUTR0001", one.net_fee_payable)  # full fee
		p2 = self._transfer(two, "PAGEUTR0002", 50000)  # part payment
		p3 = self._transfer(two, "PAGEUTR0003", 1000)  # not in the bank statement

		mine = {p1.name, p2.name, p3.name}
		listed = {r.name: r for r in offline_bulk.list_awaiting()["rows"] if r.name in mine}
		self.assertEqual(set(listed), mine)
		self.assertTrue(listed[p1.name].fee["completes"])
		self.assertFalse(listed[p2.name].fee["completes"])
		self.assertEqual(listed[p2.name].fee["balance_after"], flt(two.net_fee_payable) - 50000)

		done = offline_bulk.decide_selected([p2.name, p1.name], "Accept", send_mail=0)
		self.assertEqual(
			(done["approved"], done["rejected"], done["fee_paid"], done["failed"], done["skipped"]),
			(2, 0, 1, [], 0),
		)
		self.assertEqual(frappe.db.get_value(CANDIDATE, one.name, "university_fee_status"), "Paid")
		self.assertEqual(flt(frappe.db.get_value(CANDIDATE, two.name, "offline_received")), 50000)

		with self.assertRaises(frappe.ValidationError):
			offline_bulk.decide_selected([p3.name], "Reject", "")  # the candidate must see a reason
		# p1 is already decided: skipped, not rejected
		done = offline_bulk.decide_selected(f'["{p3.name}", "{p1.name}"]', "Reject", "Not found", send_mail=0)
		self.assertEqual((done["rejected"], done["skipped"]), (1, 1))
		self.assertEqual(frappe.db.get_value(OFFLINE, p3.name, "office_remarks"), "Not found")
		self.assertEqual(frappe.db.get_value(OFFLINE, p1.name, "status"), "Accepted")
		self.assertFalse(mine & {r.name for r in offline_bulk.list_awaiting()["rows"]})

	def test_bulk_approval_page_needs_write_permission(self):
		user = "clat-bulk-noaccess@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc(
				{"doctype": "User", "email": user, "first_name": "No Access", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		frappe.set_user(user)
		with self.assertRaises(frappe.PermissionError):
			offline_bulk.list_awaiting()
		with self.assertRaises(frappe.PermissionError):
			offline_bulk.decide_selected(["CLAT-OP-00001"], "Accept")

	# ------------------------------------------------------------------ component-wise fee report
	def test_fee_components_report(self):
		from slcm.admission.report.clat_fee_components import clat_fee_components as report

		paid = self._accepted("900000223")
		aided = self._with_aid("900000224", tuition=40000, housing=10000)
		for c in (paid, aided):
			c.send_fee_link()
			c.reload()
		frappe.db.delete(OFFLINE, {"utr": ["like", "COMPUTR%"]})
		self._transfer(paid, "COMPUTR0001", paid.net_fee_payable).accept(send_mail=0)
		self._transfer(aided, "COMPUTR0002", 20000).accept(send_mail=0)
		paid.reload()
		aided.reload()
		self.assertEqual(paid.university_fee_status, "Paid")

		self.assertEqual(len(report.execute({})), 5)  # runs for every candidate (no round filter)
		cands = frappe.get_list(
			CANDIDATE,
			filters={"name": ["in", [paid.name, aided.name]]},
			fields=["name", "university_fee_status", *report.FIELDS],
		)
		data, summary = report.build_rows(cands), report.summary(cands)
		rows = {r["component"]: r for r in data}
		total = rows["Total"]
		self.assertEqual(total["candidates"], 2)
		self.assertEqual(total["net"], flt(paid.net_fee_payable) + flt(aided.net_fee_payable))
		self.assertEqual(total["collected"], flt(paid.net_fee_payable) + 20000)
		self.assertEqual(total["outstanding"], flt(aided.net_fee_payable) - 20000)
		self.assertEqual(rows["Tuition and Facilities Fee"]["waiver"], 40000)
		self.assertEqual(rows["Housing Fee"]["waiver"], 10000)
		self.assertEqual(
			rows["Tuition and Facilities Fee"]["clat_fees"],
			sum(flt(c.less_counselling_fee) + flt(c.less_confirmation_fee) for c in (paid, aided)),
		)
		self.assertEqual(rows["Part payments by bank transfer (not split by component)"]["collected"], 20000)
		self.assertEqual([s["value"] for s in summary], [2, 1, 1])

	# ------------------------------------------------------------------ settlement (office check)
	def test_offline_payment_settlement_fields(self):
		"""The portal's transfer gets the default University Bank Account (HDFC Bank General); the office
		records the settlement date and can pick another listed account, not one off the list. A record
		whose account was emptied gets the default again on save; the report shows both."""
		from slcm.admission.report.clat_offline_payments.clat_offline_payments import execute

		hdfc = "HDFC Bank General 50100508244465"
		cand = self._accepted("900000231")
		cand.send_fee_link()
		frappe.db.delete(OFFLINE, {"utr": "SETTLEUTR0001"})
		pay = self._transfer(cand, "SETTLEUTR0001", 1000)
		self.assertEqual(pay.university_bank_account, hdfc)
		self.assertFalse(pay.settlement_date)

		pay.settlement_date, pay.university_bank_account = today(), "UBI Bank PACE 520101045120011"
		pay.save()
		pay.reload()
		self.assertEqual(str(pay.settlement_date), today())
		self.assertEqual(pay.university_bank_account, "UBI Bank PACE 520101045120011")

		pay.university_bank_account = "SBI 123"
		self.assertRaises(frappe.ValidationError, pay.save)
		pay.reload()

		pay.university_bank_account = ""
		pay.save()
		self.assertEqual(pay.university_bank_account, hdfc)

		row = next(r for r in execute({})[1] if r.name == pay.name)
		self.assertEqual((str(row.settlement_date), row.university_bank_account), (today(), hdfc))

	# ------------------------------------------------------------------ fee structure by allotted seat
	def _sheet_fees(self):
		from slcm.admission.clat.defaults import default_fee_rows
		from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
			set_test_fees,
		)

		set_test_fees("UG", default_fee_rows())
		return frappe.get_doc("CLAT Programme", frappe.db.get_value(ROUND_DT, self.round.name, "clat_programme"))

	def test_fee_structure_sheet_columns(self):
		"""Finance's sheet: Net Tuition and Facilities Fee = Tuition - Counselling - Confirmation; Total and
		Net Fee Payable as before. One row per own category on each allotted seat."""
		programme = self._sheet_fees()
		rows = {(r.fee_category, r.allotted_category): r for r in programme.fee_structure}
		self.assertEqual(len(rows), 6)
		general = rows[("General/OBC/BC/EWS/PwD/SC/ST", "General")]
		self.assertEqual(
			(general.net_tuition_fee, general.total_fee, general.net_payable), (268200, 488600, 438600)
		)
		obc_ka = rows[("OBC/BC/EWS/PwD", "KA-Students")]
		self.assertEqual((obc_ka.net_tuition_fee, obc_ka.net_payable), (278200, 448600))
		sc = rows[("SC/ST", "SC/ST")]
		self.assertEqual((sc.net_tuition_fee, sc.total_fee, sc.net_payable), (278200, 483700, 443700))

		# the same category may sit on two seats, but not twice on one
		programme.append("fee_structure", {"fee_category": "SC/ST", "allotted_category": "SC/ST"})
		self.assertRaises(frappe.ValidationError, programme.save)

	def test_fee_row_by_own_category_and_allotted_seat(self):
		"""The candidate's own category on the allotted seat picks the row: anyone on a General seat pays
		the General row (an SC candidate too), KA-Students by own category, PwD with OBC/EWS."""
		self._sheet_fees()
		cases = [
			# (category, allotted, pwd) -> (counselling, deposit, net payable)
			("SC", "General", 0, (30000, 23700, 438600)),
			("General", "KA-Students", 0, (30000, 23700, 438600)),
			("OBC", "OBC", 0, (20000, 23700, 448600)),
			("EWS", "EWS", 0, (20000, 23700, 448600)),
			("OBC", "KA-Students", 0, (20000, 23700, 448600)),
			("General", "KA-Students", 1, (20000, 23700, 448600)),
			("SC", "SC", 0, (20000, 18800, 443700)),
			("ST", "KA-Students", 0, (20000, 18800, 443700)),
		]
		for i, (category, allotted, pwd, want) in enumerate(cases):
			cand = make_candidate(
				self.round.name,
				f"9000003{i:02d}",
				category=category,
				allotted_category=allotted,
				is_pwd=pwd,
			)
			cand.compute_fee()
			# the sheet's Net Fee Payable includes the Housing Fee, charged only on opting for housing
			unopted_housing = 132800 - flt(cand.housing_fee)
			got = (
				flt(cand.less_counselling_fee),
				flt(cand.refundable_deposit),
				flt(cand.net_fee_payable) + unopted_housing,
			)
			self.assertEqual(got, want, f"{category} on {allotted} (PwD {pwd})")

		# no row for a General candidate on an SC/ST seat: the office is told which row is missing
		cand = make_candidate(self.round.name, "900000399", category="General", allotted_category="SC")
		with self.assertRaisesRegex(frappe.ValidationError, "General on a SC/ST seat"):
			cand.compute_fee()

	def test_default_fee_structure_patch(self):
		"""The patch sets the sheet on a programme still in the older shape, and keeps the office's edits
		once it is by allotted seat (safe to run again)."""
		from slcm.patches.v2_0 import clat_default_fee_structure

		programme = frappe.get_doc("CLAT Programme", frappe.db.get_value(ROUND_DT, self.round.name, "clat_programme"))
		self.assertFalse(any(r.allotted_category for r in programme.fee_structure))  # make_round's older rows
		clat_default_fee_structure.execute()
		programme.reload()
		self.assertEqual(len(programme.fee_structure), 6)

		programme.fee_structure[0].admission_fee = 15000
		programme.save()
		clat_default_fee_structure.execute()
		programme.reload()
		self.assertEqual(flt(programme.fee_structure[0].admission_fee), 15000)

	# ------------------------------------------------------------------ Fee Structure / Fee Receipt (2026-12-18)
	def _png_file(self) -> str:
		from io import BytesIO

		from PIL import Image

		buf = BytesIO()
		Image.new("RGB", (40, 20), (20, 20, 120)).save(buf, format="PNG")
		f = frappe.get_doc(
			{"doctype": "File", "file_name": "_test_cfo_sign.png", "is_private": 1, "content": buf.getvalue()}
		).insert(ignore_permissions=True)
		return f.file_url

	def _keep_settings(self, doctype, fields):
		saved = {f: frappe.db.get_single_value(doctype, f) for f in fields}

		def restore():
			for f, v in saved.items():
				frappe.db.set_single_value(doctype, f, v)
			frappe.clear_document_cache(doctype, doctype)

		self.addCleanup(restore)

	def _set(self, doctype, values):
		for f, v in values.items():
			frappe.db.set_single_value(doctype, f, v)
		frappe.clear_document_cache(doctype, doctype)

	def test_fee_structure_and_receipt_finance_changes(self):
		"""Finance's review of the Fee Structure: no "For Education Loan Purpose", the note and the bank
		account, signed (no computer-generated line), University Scholarship rows even at 0, the space before
		the name, one A4 sheet. Signature and bank account come from Fee Certificate Settings when CLAT
		Settings has none; CLAT Settings wins when set. The Fee Receipt is signed and lists the scholarship."""
		fc = "Fee Certificate Settings"
		self._keep_settings(
			SETTINGS,
			("fee_doc_signature", "bank_account_number", "bank_ifsc", "fee_structure_intro", "fee_structure_note"),
		)
		self._keep_settings(
			fc,
			("cfo_signature", "seal_image", "signature_includes_designation", "cfo_designation")
			+ ("bank_account_name", "bank_account_no", "bank_ifsc_code", "bank_name", "bank_branch"),
		)
		self._set(
			SETTINGS,
			{"fee_doc_signature": "", "bank_account_number": "", "fee_structure_intro": "", "fee_structure_note": ""},
		)
		self._set(
			fc,
			{
				"cfo_signature": self._png_file(),
				"seal_image": "",
				"signature_includes_designation": 1,
				"bank_account_name": "NLSIU",
				"bank_account_no": "50100508244465",
				"bank_ifsc_code": "HDFC0000361",
				"bank_name": "HDFC BANK",
				"bank_branch": "Basaveshwaranagar Branch",
			},
		)
		cand = self._accepted("900000241")  # opts for accommodation: Housing Fee charged, no aid
		self.assertTrue(cand.housing_fee)
		frappe.flags.ignore_print_permissions = True
		self.addCleanup(setattr, frappe.flags, "ignore_print_permissions", False)

		def cert():
			return frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Certificate", doc=cand, no_letterhead=1)

		html = cert()
		self.assertNotIn("For Education Loan Purpose", html)  # 1
		self.assertIn("Note: The fees / charges are provisional and subject to ratification &amp; revision", html)  # 2
		self.assertIn("<td>50100508244465</td>", html)
		self.assertIn("<td>HDFC0000361</td>", html)
		self.assertNotIn("computer generated", html)  # 3, 7
		self.assertIn('<div class="nf-sign"><img src="data:image/png;base64,', html)
		self.assertNotIn('class="nf-desig"', html)  # the signature image carries the designation
		for label in ("Tuition and Facilities fee", "Housing fee"):  # 4: there even at 0
			self.assertIn(f'Less: University Financial Aid {DASH} {label}</td><td class="n">0</td>', html)
		# 2026-12-29: signature as on the Fee Receipt (space above, 34 mm); Particulars wider (both programmes)
		self.assertIn(".nf-sign{margin-top:56px;text-align:right;", html)
		self.assertIn('style="height:34mm;width:auto', html)
		for level, width in (("PG", "66%"), ("UG", "50%")):  # LL.M: one year column; BA LLB: five
			cand.programme_level = level
			self.assertIn(f'<th style="width:8%">Sl. No.</th><th style="width:{width}">Particulars</th>', cert())
		cand.reload()
		# every fee component is listed, 0 when not charged: Housing too
		cand.housing_fee = 0
		self.assertIn(f'<td>Housing fee {DASH} per annum</td><td class="n">0</td>', cert())
		cand.reload()
		self.assertIn("This is to certify that&nbsp;<b>", html)  # 5
		# 6: one A4 sheet (was 335mm), footer at the foot of the page, sized for this server's wkhtmltopdf
		from slcm.admission.clat.receipt import clat_pdf_true_scale

		self.assertIn(".nf{position:relative;min-height:278mm;", html)  # true size (Frappe Cloud)
		self.assertIn(".nf.nf-shrunk{min-height:363mm}", html)  # unpatched build, CSS at 0.765
		# 2026-12-31: footer lower on the page, space between the letterhead, the date and the title
		self.assertIn("body .print-format{margin-top:0;margin-bottom:0}", html)
		self.assertIn(".nf-date{text-align:right;margin:16px 0 14px}", html)
		# ... and the aid is the same every year of the programme (BA LLB: five), off each year's fee
		def row(label, page):
			cells = page.split(f"<td>{label}</td>")[1].split("</tr>")[0]
			return [c.split("</td>")[0] for c in cells.split('<td class="n">')[1:]]

		def amt(v):
			return frappe.utils.fmt_money(v, precision=0, currency=None)

		cand.programme_level = "UG"
		self.assertEqual(row(f"Less: University Financial Aid {DASH} Housing fee", cert()), ["0"] * 5)
		cand.less_aid_tuition_fee, cand.less_aid_housing_fee, cand.less_financial_aid = 40000, 10000, 50000
		page = cert()
		self.assertEqual(
			row(f"Less: University Financial Aid {DASH} Tuition and Facilities fee", page), ["(40,000)"] * 5
		)
		self.assertEqual(row(f"Less: University Financial Aid {DASH} Housing fee", page), ["(10,000)"] * 5)
		later = cand.tuition_fee + cand.housing_fee - 50000
		self.assertEqual(
			row("Net Fee payable", page),
			[amt(later + cand.admission_fee + cand.refundable_deposit)] + [amt(later)] * 4,
		)
		cand.reload()
		self.assertEqual('class="nf nf-shrunk"' in html, not clat_pdf_true_scale())
		self.assertNotIn("min-height:335mm", html)

		# CLAT Settings' own account and wording win; no signature anywhere: the designation, signed by hand
		self._set(SETTINGS, {"bank_account_number": "50200000000000", "bank_ifsc": "ICIC0000001"})
		self._set(SETTINGS, {"fee_structure_note": "Note: fees for {{ academic_year }} as ratified."})
		self._set(fc, {"cfo_signature": "", "cfo_designation": "Chief Finance Officer"})
		html = cert()
		self.assertIn("<td>50200000000000</td>", html)
		self.assertNotIn("50100508244465", html)
		self.assertIn("Note: fees for 2027-28 as ratified.", html)
		self.assertIn('<span class="nf-sign-space"></span><div class="nf-desig">Chief Finance Officer</div>', html)
		self.assertNotIn("computer generated", html)

		# Fee Receipt: signed, scholarship row at 0; the Electronic Fee Receipt keeps its own line
		self._set(fc, {"cfo_signature": self._png_file()})
		cand.send_fee_link()
		cand.action_record_offline_payment(cand.net_fee_payable, "UTRSIGN0241", send_mail=0)
		cand.reload()
		r = frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Receipt", doc=cand, no_letterhead=1)
		self.assertNotIn("computer generated", r)
		self.assertIn('<div class="nf-sign"><img src="data:image/png;base64,', r)
		# 2026-12-29: no aid, no aid row (it was printed at 0); the Fee Structure keeps its rows at 0
		self.assertNotIn("University Financial Aid", r)
		# 2026-12-29: "Payment Details" title with space above the second table; space before a bigger signature
		self.assertIn('<div class="nf-sub">Payment Details</div>\n<table class="nf-t nf-pay">', r)
		self.assertIn(".nf-sub{font-weight:bold;font-size:11pt;margin:16px 0 4px}", r)
		self.assertIn(".nf-sign{margin-top:56px;text-align:right}", r)
		self.assertIn('style="height:34mm;width:auto', r)
		self.assertIn("This is to certify that&nbsp;<b>", r)
		e = frappe.get_print(CANDIDATE, cand.name, "CLAT Electronic Fee Receipt", doc=cand, no_letterhead=1)
		self.assertIn("computer generated receipt", e)
		# 2026-12-31: footer line at the foot of the page, the computer-generated line 15mm above it
		self.assertIn("min-height:278mm", e)
		self.assertIn("margin:0 0 16.5mm", e)

	def test_fee_documents_are_one_page(self):
		"""Every fee PDF is one page: one that runs over (here: long remarks, many payments) is printed again
		smaller; the usual one keeps its size. Staff download them through the same code."""
		from io import BytesIO
		from unittest.mock import patch

		from pypdf import PdfReader

		from slcm.admission.clat import receipt

		def pages(pdf):
			return len(PdfReader(BytesIO(pdf)).pages)

		cand = self._accepted("900000243")
		cand.send_fee_link()
		frappe.db.delete(OFFLINE, {"utr": ["like", "ONEPAGE%"]})
		pay = self._transfer(cand, "ONEPAGE001", cand.net_fee_payable)
		pay.accept(send_mail=0)
		pay.reload()
		cand.reload()

		fits = []
		get_print = frappe.get_print

		def spy(*args, **kwargs):
			fits.append(cand.flags.page_fit)
			return get_print(*args, **kwargs)

		with patch.object(frappe, "get_print", spy):
			self.assertEqual(pages(receipt.payment_receipt_pdf(cand, pay)), 1)
			self.assertEqual(fits, [1])  # as designed, printed once
			pay.receipt_remarks = "Paid by education loan, instalment. " * 100
			self.assertEqual(pages(receipt.payment_receipt_pdf(cand, pay)), 1)
			self.assertGreater(len(fits), 2)  # ran over: again, smaller
			self.assertLess(fits[-1], 1)
			rows = receipt.clat_fee_payment_rows(cand) * 40
			with patch.dict(frappe.utils.jinja.get_jenv().globals, clat_fee_payment_rows=lambda doc: rows):
				self.assertEqual(pages(receipt.receipt_pdf(cand, "receipt")), 1)
		self.assertNotIn("page_fit", cand.flags)
		self.assertEqual(pages(receipt.receipt_pdf(cand, "certificate")), 1)

		# the office's and the desk's buttons
		receipt.download_fee_document(cand.name, "receipt")
		self.assertEqual(frappe.response.type, "pdf")
		self.assertEqual(pages(frappe.response.filecontent), 1)
		with self.assertRaisesRegex(frappe.ValidationError, "Unknown fee document"):
			receipt.download_fee_document(cand.name, "other")
		frappe.set_user(_user("clat-fee-pdf-nobody@example.com"))
		try:
			with self.assertRaises(frappe.PermissionError):
				receipt.download_fee_document(cand.name, "receipt")
		finally:
			frappe.set_user("Administrator")

	def test_fee_receipt_lists_each_payment(self):
		"""Finance: the Fee Receipt shows the payment details as a table in Finance's format (Sl No, Receipt No,
		Payment Date, Payment mode, Payment Reference No, Fee Amount, Bank Name), one row per part payment (each accepted
		bank transfer, then the balance recorded directly); the rows add up to the fee paid."""
		from slcm.admission.clat.receipt import clat_fee_payment_rows

		cand = self._accepted("900000242")
		cand.send_fee_link()
		self.assertEqual(clat_fee_payment_rows(cand), [])  # not paid yet: no rows
		frappe.db.delete(OFFLINE, {"utr": ["like", "PAYROW%"]})
		self._transfer(cand, "PAYROW0001", 60000).accept(send_mail=0)
		self._transfer(cand, "PAYROW0002", 40000).accept(send_mail=0)
		cand.reload()
		rest = flt(cand.net_fee_payable) - 100000
		cand.action_record_offline_payment(rest, "NEFT-PAYROW", send_mail=0, bank="Canara Bank")
		cand.reload()
		rows = clat_fee_payment_rows(cand)
		self.assertEqual(
			[(r["reference"], r["bank"], r["amount"], r["mode"]) for r in rows],
			[
				("PAYROW0001", "HDFC Bank", 60000, "Offline"),
				("PAYROW0002", "HDFC Bank", 40000, "Offline"),
				("NEFT-PAYROW", "Canara Bank", rest, "Offline"),
			],
		)
		self.assertEqual(sum(r["amount"] for r in rows), flt(cand.fee_paid_amount))

		frappe.flags.ignore_print_permissions = True
		self.addCleanup(setattr, frappe.flags, "ignore_print_permissions", False)
		html = frappe.get_print(CANDIDATE, cand.name, "CLAT Fee Receipt", doc=cand, no_letterhead=1)
		self.assertIn('<table class="nf-t nf-pay">', html)
		self.assertIn(
			'<tr><th style="width:7%">Sl No</th><th style="width:16%">Receipt No</th>'
			'<th style="width:13%">Payment Date</th><th style="width:11%">Payment mode</th>'
			'<th>Payment Reference No</th><th style="width:13%">Fee Amount</th>'
			'<th style="width:18%">Bank Name</th></tr>',
			html,
		)
		# each transfer its own receipt (2026-12-20); the balance Finance recorded, the fee's own number
		receipts = [r["receipt"] for r in rows]
		self.assertEqual(len(set(receipts)), 3)
		self.assertEqual(receipts[2], cand.receipt_number)
		for i, r in enumerate(rows, 1):
			self.assertIn(
				f'<tr><td class="c">{i}</td><td class="c">{r["receipt"]}</td><td class="c">{r["date"]}</td>'
				f'<td class="c">Offline</td><td class="ref">{r["reference"]}</td>'
				f'<td class="n">{frappe.utils.fmt_money(r["amount"], precision=0, currency=None)}</td>'
				f'<td>{r["bank"]}</td></tr>',
				html,
			)
		self.assertNotIn("Payment Reference:", html)  # the one-line summary is replaced by the table
		self.assertNotIn("Receipt No.:", html)  # the receipt number is a column, not a line above

		# online: the one gateway payment
		cand.db_set(
			{"payment_mode": "Online", "payment_reference": "pay_ONLINEROW1", "payment_request": None}
		)
		self.assertEqual(
			[(r["mode"], r["reference"], r["bank"]) for r in clat_fee_payment_rows(cand)],
			[("Online", "pay_ONLINEROW1", "Razorpay")],
		)
