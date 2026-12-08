"""Student Portal app: Fees & Payments, Fee Certificate, Transcript Requests.

bench --site <site> run-tests --module slcm.tests.student_portal.test_fees
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from slcm.api import student_portal_fees as api
from slcm.student_portal import fees as fees_builder
from slcm.tests.student_portal.test_shell import _student, _user

STUDENT_USER = "sp-fees-student@example.com"
OTHER_STUDENT_USER = "sp-fees-other@example.com"
NOBODY_USER = "sp-fees-nobody@example.com"


def _component(name, ctype="Other"):
	if not frappe.db.exists("Fee Component", name):
		doc = frappe.get_doc({"doctype": "Fee Component", "component_name": name, "component_type": ctype})
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True)
	return frappe.db.get_value("Fee Component", {"component_name": name}) or name


def _insert(doc):
	doc = frappe.get_doc(doc)
	doc.flags.ignore_validate = True
	doc.flags.ignore_mandatory = True
	doc.flags.ignore_links = True
	doc.insert(ignore_permissions=True)
	return doc.name


def _demand(student, component, demand_type, amount, due_days, status="Pending"):
	return _insert({
		"doctype": "Fee Demand", "student": student, "fee_component": component, "demand_type": demand_type,
		"description": f"Test {component}", "demand_date": add_days(today(), -40), "due_date": add_days(today(), due_days),
		"original_amount": amount, "net_payable": amount, "outstanding_amount": amount, "paid_amount": 0,
		"status": status, "academic_year": "",
	})


def _invoice(student, amount, due_days, scholarship=0):
	return _insert({
		"doctype": "Fee Invoice", "student": student, "invoice_date": add_days(today(), -40),
		"due_date": add_days(today(), due_days), "total_amount": amount, "scholarship_amount": scholarship,
		"final_payable_amount": amount - scholarship, "outstanding_amount": amount - scholarship,
		"paid_amount": 0, "status": "Unpaid",
	})


class TestStudentPortalFees(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		_user(OTHER_STUDENT_USER, ["slcm_Student"])
		_user(NOBODY_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		self.other = _student(OTHER_STUDENT_USER)
		if not self.student or not self.other:
			self.skipTest("needs at least one Student Master to copy")
		for s in (self.student, self.other):
			for dt in ("Fee Demand", "Fee Invoice", "Transcript Request"):
				frappe.db.delete(dt, {"student": s})
			frappe.db.set_value("Student Master", s, {
				"total_program_fee": 0, "discount_amount": 0, "scholarship_amount": 0, "net_program_fee": 0,
				"total_paid_amount": 0, "fee_payment_status": "Unpaid", "applying_scholarship": "No",
			}, update_modified=False)
		self.saved = {
			k: frappe.db.get_single_value("Student Portal Settings", k) for k in ("menu_fees", "menu_transcript_request")
		}
		for k in self.saved:
			frappe.db.set_single_value("Student Portal Settings", k, 1)
		self.ac = _component("SP Test Tuition")
		self.na = _component("SP Test Library", "Library Fee")

	def tearDown(self):
		frappe.set_user("Administrator")
		for k, v in self.saved.items():
			frappe.db.set_single_value("Student Portal Settings", k, v if v is not None else 1)

	# ── access ─────────────────────────────────────────────────────────────
	def test_guest_refused(self):
		frappe.set_user("Guest")
		for fn in (api.get_fees, api.get_fee_certificate, api.get_transcript_requests):
			with self.assertRaises(frappe.AuthenticationError):
				fn()

	def test_non_student_refused(self):
		frappe.set_user(NOBODY_USER)
		for fn in (api.get_fees, api.get_fee_certificate, api.get_transcript_requests):
			with self.assertRaises(frappe.PermissionError):
				fn()

	def test_switched_off_pages_refused(self):
		frappe.db.set_single_value("Student Portal Settings", "menu_fees", 0)
		frappe.db.set_single_value("Student Portal Settings", "menu_transcript_request", 0)
		frappe.set_user(STUDENT_USER)
		for fn in (api.get_fees, api.get_fee_certificate, api.get_transcript_requests):
			with self.assertRaises(frappe.PermissionError):
				fn()

	def test_reads_are_get_only(self):
		for fn in (api.get_fees, api.get_fee_certificate, api.get_transcript_requests):
			self.assertEqual([m for m in frappe.allowed_http_methods_for_whitelisted_func[fn] if m != "QUERY"], ["GET"])

	# ── Fees page ──────────────────────────────────────────────────────────
	def test_fees_shape_and_figures(self):
		d1 = _demand(self.student, self.ac, "Academic", 4000, -5)  # overdue
		_demand(self.student, self.na, "Non Academic", 750, 10)
		_demand(self.other, self.ac, "Academic", 999, 5)  # another student's: never shown
		frappe.set_user(STUDENT_USER)
		d = api.get_fees()
		self.assertFalse(d["portal_error"])
		self.assertTrue(d["has_any_fee_records"])
		overall = d["cards"][0]
		self.assertEqual(overall["outstanding"], 4750)
		self.assertEqual(overall["overdue"], 1)
		self.assertEqual(overall["pending"], 1)
		self.assertEqual(next(r["demand_name"] for r in d["rows"] if r["kind"] == "demand"), d1)
		self.assertNotIn(999, [r.get("outstanding") for r in d["rows"]])
		self.assertEqual(d["pay_all"]["total"], 4750)
		self.assertEqual(len(d["pay_all"]["names"]), 2)
		self.assertEqual((d["counts"]["pending"], d["counts"]["overdue"]), (1, 1))
		# only display fields leave the server
		self.assertNotIn("trigger_ref_name", d["rows"][0])
		self.assertEqual(fees_builder.outstanding_summary(self.student), (4750, 2))

	def test_outstanding_summary_failure(self):
		self.assertEqual(fees_builder.outstanding_summary("NO-SUCH-STUDENT"), (None, 0))

	def test_single_invoice_pays_outstanding(self):
		_invoice(self.student, 10000, 10)
		frappe.set_user(STUDENT_USER)
		d = api.get_fees()
		self.assertEqual(d["programme_due"]["mode"], "single")
		self.assertEqual(d["programme_due"]["amount_fmt"], "₹10,000")
		self.assertFalse(any(r["can_pay_invoice"] for r in d["rows"]))

	def test_several_invoices_paid_per_row(self):
		"""Regression (audit S2): with several unpaid invoices "Pay Outstanding" showed the total of
		all of them but charged only the newest one; each invoice is now paid from its own row."""
		a = _invoice(self.student, 10000, -3)
		b = _invoice(self.student, 10000, 30)
		frappe.set_user(STUDENT_USER)
		d = api.get_fees()
		self.assertEqual(d["programme_due"]["mode"], "per_invoice")
		self.assertEqual({r["invoice"] for r in d["rows"] if r["can_pay_invoice"]}, {a, b})

	def test_several_invoices_with_unapplied_scholarship_wait_for_finance(self):
		"""Regression (audit S2): a programme scholarship not yet on the invoices was deducted from
		every invoice at checkout; with several unpaid invoices no online payment is offered."""
		_invoice(self.student, 10000, -3)
		_invoice(self.student, 10000, 30)
		frappe.db.set_value("Student Master", self.student, "discount_amount", 3000, update_modified=False)
		frappe.set_user(STUDENT_USER)
		d = api.get_fees()
		self.assertTrue(d["notices"]["scholarship_pending"])
		self.assertEqual(d["programme_due"]["mode"], "finance")
		self.assertFalse(any(r["can_pay_invoice"] for r in d["rows"]))

	def test_page_load_does_not_write_student_master(self):
		"""Regression (audit M2): the old page rewrote fee_payment_status / fee fields on every load."""
		frappe.db.set_value("Student Master", self.student, {
			"total_program_fee": 1000, "net_program_fee": 1000, "total_paid_amount": 1000, "fee_payment_status": "Unpaid",
		}, update_modified=False)
		frappe.set_user(STUDENT_USER)
		api.get_fees()
		self.assertEqual(frappe.db.get_value("Student Master", self.student, "fee_payment_status"), "Unpaid")

	def test_cannot_pay_another_students_invoice(self):
		from slcm.api import student_payment

		inv = _invoice(self.other, 5000, 10)
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			student_payment.create_payment_order(inv)

	def test_payment_writes_are_post_only(self):
		"""Regression (audit S4): payment, transcript and certificate writes accepted GET."""
		from slcm.api import fee_certificate, student_payment, transcript_request

		for fn in (
			student_payment.ensure_invoice_and_create_order, student_payment.create_payment_order,
			student_payment.confirm_fee_payment, student_payment.cancel_fee_payment, student_payment.mark_payment_failed,
			student_payment.sync_payment_status, student_payment.create_bulk_demand_payment_order,
			student_payment.confirm_bulk_demand_payment, student_payment.cancel_bulk_demand_payment,
			student_payment.mark_demand_payment_failed, student_payment.create_re_exam_payment_order,
			student_payment.confirm_re_exam_payment, transcript_request.create_request,
			transcript_request.initiate_payment, transcript_request.confirm_payment,
			transcript_request.cancel_payment_attempt, transcript_request.record_payment_failure,
			transcript_request.cancel_request, fee_certificate.generate_certificate,
		):
			self.assertEqual(list(frappe.allowed_http_methods_for_whitelisted_func[fn]), ["POST"], fn.__name__)

	# ── Fee Certificate ────────────────────────────────────────────────────
	def test_fee_certificate_shape(self):
		frappe.set_user(STUDENT_USER)
		d = api.get_fee_certificate()
		self.assertEqual(set(d), {"purposes", "outstanding_fmt", "academic_years", "default_academic_year"})
		for p in d["purposes"]:
			self.assertEqual(set(p), {"purpose", "certificate_type", "description", "locked"})
			self.assertFalse(p["locked"])  # nothing outstanding

	def test_fee_certificate_locked_while_fees_due(self):
		from slcm.slcm.doctype.fee_certificate_settings.fee_certificate_settings import get_purpose_options

		if not any(p.get("require_full_payment") for p in get_purpose_options()):
			self.skipTest("no purpose requires full payment")
		_demand(self.student, self.ac, "Academic", 500, 5)
		frappe.set_user(STUDENT_USER)
		d = api.get_fee_certificate()
		self.assertTrue(any(p["locked"] for p in d["purposes"]))
		self.assertTrue(d["outstanding_fmt"])

	# ── Transcript Requests ────────────────────────────────────────────────
	def test_transcript_shape_and_own_requests_only(self):
		mine = _insert({"doctype": "Transcript Request", "student": self.student, "transcript_type": "Interim Transcript",
		                "status": "Payment Pending", "payment_required": 1, "fee_amount": 300, "requested_on": today()})
		_insert({"doctype": "Transcript Request", "student": self.other, "transcript_type": "Interim Transcript",
		         "status": "Submitted", "requested_on": today()})
		frappe.set_user(STUDENT_USER)
		d = api.get_transcript_requests()
		self.assertEqual([r["name"] for r in d["requests"]], [mine])
		r = d["requests"][0]
		self.assertTrue(r["can_pay"] and r["can_cancel"] and not r["can_download"])
		self.assertEqual(d["pending_count"], 1)
		self.assertIn("has_published_results", d)

	def test_transcript_fee_is_the_charged_fee(self):
		"""Regression (audit M6): the old page showed ₹300 / 1000 / … when a fee was 0 in
		Transcript Fee Settings, and added tax the server never charges."""
		from slcm.slcm.doctype.transcript_request.transcript_request import _get_fee_for_type

		settings = frappe.get_doc("Transcript Fee Settings", "Transcript Fee Settings")
		saved = (settings.enable_payment, settings.interim_fee, settings.allow_interim)
		frappe.db.set_single_value("Transcript Fee Settings", {"enable_payment": 1, "interim_fee": 0, "allow_interim": 1})
		try:
			frappe.set_user(STUDENT_USER)
			d = api.get_transcript_requests()
			interim = next(t for t in d["types"] if t["value"] == "Interim Transcript")
			frappe.set_user("Administrator")
			self.assertEqual(interim["fee"], _get_fee_for_type(frappe.get_doc("Transcript Fee Settings"), "Interim Transcript"))
			self.assertEqual(interim["fee"], 0)
		finally:
			frappe.set_user("Administrator")
			frappe.db.set_single_value("Transcript Fee Settings", {"enable_payment": saved[0], "interim_fee": saved[1], "allow_interim": saved[2]})

	def test_cannot_cancel_another_students_request(self):
		from slcm.api import transcript_request

		theirs = _insert({"doctype": "Transcript Request", "student": self.other, "transcript_type": "Interim Transcript",
		                  "status": "Payment Pending", "requested_on": today()})
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			transcript_request.cancel_request(theirs)
		self.assertEqual(frappe.db.get_value("Transcript Request", theirs, "status"), "Payment Pending")
