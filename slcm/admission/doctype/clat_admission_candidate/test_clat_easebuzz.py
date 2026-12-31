# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT University Fee through Easebuzz: checkout from the candidate portal, the signed return /
webhook, failures, a stale second tab, paying twice, a gateway switch and "Check payment status".

Easebuzz's servers are never called: initiate / retrieve are patched and callbacks are signed with
a test salt (as in slcm.tests.payment.test_portal_gateway_routing). Commits are disabled and every
test rolls back.
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import flt

from payments.payment_gateways.doctype.easebuzz_settings import easebuzz_settings as ezs
from slcm.admission.clat import payment as clat_pay
from slcm.admission.clat import portal
from slcm.admission.clat.defaults import apply_defaults
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	CANDIDATE,
	IGNORE_TEST_RECORD_DEPENDENCIES,  # noqa: F401 read by the test runner
	_tok,
	fill_and_submit,
	make_candidate,
	make_round,
)
from slcm.api import easebuzz_payment as ez

SALT, KEY = "TESTSALT", "TESTMERCHANTKEY"
PR = "SLCM Payment Request"
SETTINGS = "CLAT Admission Settings"


def signed(txnid, amount, status="success", easepayid="EZCLAT0001", **extra):
	"""An Easebuzz callback payload with a valid response hash."""
	params = {
		"key": KEY,
		"txnid": txnid,
		"amount": f"{flt(amount):.2f}",
		"productinfo": "Fee",
		"firstname": "Test",
		"email": "t@example.com",
		"status": status,
		"easepayid": easepayid,
		"mode": "UPI",
		"bank_ref_num": "BRN1",
		**{f"udf{i}": "" for i in range(1, 11)},
		**extra,
	}
	params["hash"] = ezs.generate_response_hash(params, SALT)
	return params


class TestCLATEasebuzz(unittest.TestCase):
	def setUp(self):
		self._commit = patch.object(frappe.db, "commit", lambda *a, **k: None)
		self._commit.start()
		self.calls, self.retrieved = [], {}
		calls, retrieved = self.calls, self.retrieved
		for p in (
			patch.object(ezs.EasebuzzSettings, "get_salt", lambda self: SALT),
			patch.object(
				ezs.EasebuzzSettings, "initiate_payment", lambda self, **kw: (calls.append(kw), f"AK{len(calls)}")[1]
			),
			patch.object(
				ezs.EasebuzzSettings, "retrieve_transaction", lambda self, txnid: {"msg": [retrieved[txnid]]}
			),
		):
			p.start()
			self.addCleanup(p.stop)
		self._user = frappe.session.user
		frappe.set_user("Administrator")
		frappe.local.response = frappe._dict()
		if not frappe.db.get_value("Programme", {}, "name"):
			self.skipTest("needs at least one Programme")
		apply_defaults()
		frappe.db.set_single_value("Easebuzz Settings", {"enabled": 1, "merchant_key": KEY, "environment": "Test"})
		self.set_gateway("Easebuzz")
		self.round = make_round(round_title=f"_Test CLAT {self._testMethodName}")
		self.cand = self.fee_pending("900000801")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		self._commit.stop()
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		frappe.set_user(self._user)

	# ── helpers ──
	def set_gateway(self, gateway):
		frappe.db.set_single_value(SETTINGS, "payment_gateway", gateway)
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def fee_pending(self, admit):
		cand = make_candidate(self.round.name, admit, mobile="+91 98765 43210")
		cand.send_form()
		fill_and_submit(cand)
		cand.reload()
		cand.record_verification("Verified")
		cand.mark_provisionally_accepted()
		cand.send_fee_link()
		cand.reload()
		self.assertEqual(cand.status, "Fee Pending")
		return cand

	def pay(self, cand=None):
		"""The portal's Pay button (create_fee_order runs as Guest)."""
		cand = frappe.get_doc(CANDIDATE, (cand or self.cand).name)
		frappe.set_user("Guest")
		try:
			return clat_pay.create_order(cand)
		finally:
			frappe.set_user("Administrator")

	def callback(self, fn, params):
		frappe.set_user("Guest")
		frappe.local.response = frappe._dict()
		try:
			return fn(**params)
		finally:
			frappe.set_user("Administrator")

	def requests(self, cand=None):
		return frappe.get_all(
			PR,
			filters={"reference_doctype": CANDIDATE, "reference_name": (cand or self.cand).name},
			fields=["name", "status", "docstatus", "payment_gateway", "gateway_order_id", "gateway_payment_id"],
			order_by="creation asc",
		)

	def fee(self, cand=None):
		return frappe.db.get_value(
			CANDIDATE,
			(cand or self.cand).name,
			["status", "university_fee_status", "payment_mode", "payment_reference", "fee_paid_amount"],
			as_dict=True,
		)

	# ── tests ──
	def test_checkout_then_signed_return_books_the_fee_once(self):
		order = self.pay()
		self.assertEqual(order["gateway"], "Easebuzz")
		self.assertTrue(order["checkout_url"].endswith("/AK1"))
		txnid = order["txnid"]
		self.assertEqual(self.calls[0]["phone"], "9876543210")
		self.assertTrue(self.calls[0]["surl"].endswith("/api/method/slcm.api.easebuzz_payment.complete"))
		(pr,) = self.requests()
		self.assertEqual((pr.status, pr.payment_gateway, pr.gateway_order_id), ("Requested", "Easebuzz", txnid))
		intent = ez._intent(txnid)
		self.assertEqual(
			(intent.flow, intent.candidate, intent.payment_request, flt(intent.amount)),
			("clat_fee", self.cand.name, pr.name, flt(self.cand.net_fee_payable)),
		)

		# unsigned or tampered callbacks change nothing
		bad = signed(txnid, self.cand.net_fee_payable)
		bad["hash"] = "0" * 128
		self.callback(ez.complete, bad)
		self.assertEqual(self.fee().university_fee_status, "Pending")

		self.callback(ez.complete, signed(txnid, self.cand.net_fee_payable))
		self.assertEqual(frappe.local.response.get("type"), "redirect")
		self.assertIn("/clat-admission/fee?payment_ref=", frappe.local.response.get("location"))
		fee = self.fee()
		self.assertEqual(
			(fee.status, fee.university_fee_status, fee.payment_mode, fee.payment_reference),
			("Fee Paid", "Paid", "Online", "EZCLAT0001"),
		)
		self.assertEqual(flt(fee.fee_paid_amount), flt(self.cand.net_fee_payable))
		(pr,) = self.requests()
		self.assertEqual((pr.status, pr.gateway_payment_id), ("Paid", "EZCLAT0001"))
		self.assertEqual(frappe.db.get_value("Integration Request", txnid, "status"), "Completed")

		# the webhook for the same payment: nothing booked twice, no extra ledger request
		self.assertEqual(self.callback(ez.webhook, signed(txnid, self.cand.net_fee_payable)), "ok")
		self.assertEqual(len(self.requests()), 1)
		with self.assertRaisesRegex(frappe.ValidationError, "already paid"):
			self.pay()

	def test_amount_mismatch_fails_and_flags_refund(self):
		txnid = self.pay()["txnid"]
		self.callback(ez.complete, signed(txnid, 1))
		self.assertEqual(self.fee().university_fee_status, "Pending")
		self.assertEqual(frappe.db.get_value("Integration Request", txnid, "status"), "Failed")
		(pr,) = self.requests()
		self.assertEqual(pr.status, "Failed")
		self.assertIn("refund", frappe.db.get_value(PR, pr.name, "failure_message"))

	def test_cancelled_then_paid_on_a_new_attempt(self):
		first = self.pay()["txnid"]
		self.callback(ez.complete, signed(first, self.cand.net_fee_payable, status="userCancelled", easepayid=""))
		(pr,) = self.requests()
		self.assertEqual(pr.status, "Failed")
		self.assertEqual(frappe.db.get_value(PR, pr.name, "failure_message"), "Payment cancelled.")
		second = self.pay()["txnid"]
		self.assertNotEqual(first, second)
		old, new = self.requests()
		self.assertEqual((old.docstatus, new.status, new.gateway_order_id), (2, "Requested", second))
		self.callback(ez.complete, signed(second, self.cand.net_fee_payable, easepayid="EZCLAT0002"))
		self.assertEqual(self.fee().payment_reference, "EZCLAT0002")

	def test_stale_tab_failure_keeps_the_live_checkout(self):
		first = self.pay()["txnid"]
		second = self.pay()["txnid"]  # Pay pressed again in another tab: same request, new checkout
		(pr,) = self.requests()
		self.assertEqual(pr.gateway_order_id, second)
		self.callback(ez.complete, signed(first, self.cand.net_fee_payable, status="failure", easepayid=""))
		self.assertEqual(self.requests()[0].status, "Requested")
		self.callback(ez.complete, signed(second, self.cand.net_fee_payable, easepayid="EZCLAT0003"))
		self.assertEqual(self.fee().university_fee_status, "Paid")

	def test_paid_twice_is_flagged_for_refund(self):
		first = self.pay()["txnid"]
		second = self.pay()["txnid"]
		self.callback(ez.complete, signed(second, self.cand.net_fee_payable, easepayid="EZCLAT0004"))
		self.callback(ez.complete, signed(first, self.cand.net_fee_payable, easepayid="EZCLAT0005"))
		self.assertEqual(self.fee().payment_reference, "EZCLAT0004")  # the first booking stays
		self.assertIn("refund", frappe.db.get_value("Integration Request", first, "error") or "")

	def test_switching_gateway_starts_a_new_request(self):
		pr = frappe.get_doc(
			{
				"doctype": PR,
				"reference_doctype": CANDIDATE,
				"reference_name": self.cand.name,
				"payment_gateway": "Razorpay",
				"amount": self.cand.net_fee_payable,
				"currency": "INR",
				"email_to": self.cand.email,
			}
		).insert(ignore_permissions=True)
		pr.submit()
		self.pay()
		old, new = self.requests()
		self.assertEqual((old.name, old.docstatus), (pr.name, 2))
		self.assertEqual(new.payment_gateway, "Easebuzz")

	def test_check_payment_status_asks_easebuzz(self):
		"""Back from Easebuzz without a return (browser closed): the portal's check books it."""
		txnid = self.pay()["txnid"]
		self.retrieved[txnid] = signed(txnid, self.cand.net_fee_payable, easepayid="EZCLAT0006")
		token = _tok(self.cand)
		frappe.set_user("Guest")
		try:
			data = portal.check_fee_payment(token)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(data["fee"]["status"], "Paid")
		self.assertEqual(self.fee().payment_reference, "EZCLAT0006")
		self.assertEqual(data["fee"]["attempts"][0]["payment_id"], "EZCLAT0006")

	def test_settings_refuse_a_gateway_that_is_not_set_up(self):
		self.set_gateway("Razorpay")
		frappe.db.set_single_value("Easebuzz Settings", "enabled", 0)
		settings = frappe.get_single(SETTINGS)
		settings.payment_gateway = "Easebuzz"
		with self.assertRaisesRegex(frappe.ValidationError, "not set up"):
			settings.save(ignore_permissions=True)
		# and the Pay button refuses rather than starting a checkout that cannot work
		self.set_gateway("Easebuzz")
		with self.assertRaises(frappe.ValidationError):
			self.pay()
