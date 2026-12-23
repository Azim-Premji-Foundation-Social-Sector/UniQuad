# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Security regressions for slcm/api/*, slcm/payment.py, slcm/slcm/api.py, erpnext_bridge and fee endpoints.

bench --site <site> run-tests --module slcm.tests.security.test_sec_api
"""

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

POST_ONLY = [
	"slcm.api.attendance.create_attendance_log",
	"slcm.api.bulk_attendance.mark_attendance",
	"slcm.api.fix_reports.reset_prepared_report_flags",
	"slcm.api.parent_payment.create_payment_order",
	"slcm.api.parent_payment.confirm_fee_payment",
	"slcm.api.parent_payment.sync_payment_status",
	"slcm.api.student_portal.submit_fa_mfa_application",
	"slcm.api.student_portal.backfill_swap_log",
	"slcm.api.student_portal.bulk_update_venue_booking_status",
	"slcm.api.sync_settlements.backfill_contact_names",
	"slcm.api.sync_settlements.run_sync_background",
	"slcm.api.sync_settlements.sync_single_payment_settlement",
	"slcm.api.sync_settlements.enqueue_bulk_sync",
	"slcm.api.sync_settlements.run_sync",
	"slcm.api.razorpay_webhook.handle_razorpay_webhook",
	"slcm.payment.create_payment_order",
	"slcm.payment.razorpay_webhook",
	"slcm.slcm.api.razorpay_webhook",
	"slcm.slcm.api.fle_sign_up",
	"slcm.erpnext_bridge.company.save_fee_mapping",
	"slcm.erpnext_bridge.company.create_fee_ledgers",
	"slcm.erpnext_bridge.company.post_pending_now",
	"slcm.erpnext_bridge.company.repost",
	"slcm.slcm.fee.counter_payment.record_counter_payment",
	"slcm.slcm.fee.payment_ledger.record_refund",
	"slcm.slcm.fee.easebuzz_settlement.sync_for_request",
	"slcm.slcm.fee.easebuzz_settlement.sync_dates",
]

SYNC_ENDPOINTS = [
	("diagnose_quick", {}),
	("diagnose_missing_matches", {}),
	("backfill_contact_names", {}),
	("run_sync_background", {}),
	("get_sync_status", {"job_id": "x"}),
	("enqueue_bulk_sync", {}),
	("run_sync", {}),
]


def _user(email, roles=()):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	user = frappe.get_doc("User", email)
	if roles:
		user.add_roles(*roles)
	return email


def _student(first_name, user=None):
	doc = frappe.get_doc(
		{
			"doctype": "Student Master",
			"first_name": first_name,
			"email": user or f"{frappe.scrub(first_name)}@example.com",
			"student_status": "Active",
		}
	).insert(ignore_permissions=True)
	if user:
		frappe.db.set_value("Student Master", doc.name, "user", user)
	return doc.name


def _intent_ir(student, status="Queued"):
	from slcm.api.razorpay_reconcile import INTENT_KEY

	return (
		frappe.get_doc(
			{
				"doctype": "Integration Request",
				"integration_request_service": "Razorpay",
				"status": status,
				"data": json.dumps(
					{INTENT_KEY: {"flow": "demands", "student": student, "order_id": "order_x"}}
				),
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestSecApi(IntegrationTestCase):
	def setUp(self):
		# Several endpoints commit mid-request; keep every fixture inside the test's rolled-back transaction
		patcher = patch.object(frappe.db, "commit")
		patcher.start()
		self.addCleanup(patcher.stop)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_write_endpoints_are_post_only(self):
		for path in POST_ONLY:
			fn = frappe.get_attr(path)
			with self.subTest(path=path):
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	def test_sync_settlements_refuse_non_admin(self):
		from slcm.api import sync_settlements

		user = _user("sec-api-plain@example.com")
		frappe.set_user(user)
		try:
			for name, kwargs in SYNC_ENDPOINTS:
				with self.subTest(endpoint=name):
					self.assertRaises(frappe.PermissionError, getattr(sync_settlements, name), **kwargs)
		finally:
			frappe.set_user("Administrator")

	def test_create_attendance_log_refuses_student_on_device_without_api_user(self):
		from slcm.api.attendance import create_attendance_log

		device = frappe.get_doc(
			{"doctype": "RFID Device", "device_id": "SEC-API-DEV-1", "is_active": 1}
		).insert(ignore_permissions=True)
		user = _user("sec-api-student@example.com", ["slcm_Student"])
		frappe.set_user(user)
		try:
			frappe.local.form_dict = frappe._dict(rfid_uid="SEC-UID-1", device_id=device.name)
			self.assertRaises(frappe.PermissionError, create_attendance_log)
		finally:
			frappe.set_user("Administrator")
			frappe.local.form_dict = frappe._dict()
		self.assertFalse(frappe.db.exists("Attendance Log", {"rfid_uid": "SEC-UID-1"}))

	def test_mark_attendance_refuses_role_less_user(self):
		from slcm.api.bulk_attendance import mark_attendance

		user = _user("sec-api-norole@example.com")
		frappe.set_user(user)
		try:
			self.assertRaises(
				frappe.PermissionError,
				mark_attendance,
				students_present="[]",
				students_absent="[]",
				date=add_days(today(), -1),
				based_on="Class",
			)
		finally:
			frappe.set_user("Administrator")

	def test_mark_attendance_refuses_faculty_of_another_class(self):
		from slcm.api.bulk_attendance import mark_attendance

		schedule = frappe.db.get_value("Time Table", {"docstatus": ["<", 2]}, "name")
		if not schedule:
			self.skipTest("no Time Table on this site")
		user = _user("sec-api-faculty@example.com", ["slcm_Faculty"])
		frappe.get_doc(
			{
				"doctype": "Faculty",
				"faculty_id": "SEC-API-FAC-1",
				"first_name": "SecApi",
				"email": user,
				"user_id": user,
				"status": "Active",
				"photo": "/assets/slcm/pwa/faculty/icon-192.png",
			}
		).insert(ignore_permissions=True)
		before = frappe.db.count("Attendance Session")
		frappe.set_user(user)
		try:
			self.assertRaises(
				frappe.PermissionError,
				mark_attendance,
				students_present="[]",
				students_absent="[]",
				class_schedule=schedule,
				date=add_days(today(), -1),
				based_on="Class",
			)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Attendance Session"), before)

	def test_cancel_demand_payment_refuses_other_students_ir(self):
		from slcm.api.student_payment import cancel_bulk_demand_payment, cancel_demand_payment

		user = _user("sec-api-payer@example.com", ["slcm_Student"])
		mine = _student("SecApi Payer", user)
		other = _student("SecApi Other")
		demand = frappe.get_doc(
			{"doctype": "Fee Demand", "student": mine, "status": "Pending", "outstanding_amount": 100}
		)
		demand.db_insert()
		foreign_ir = _intent_ir(other)

		frappe.set_user(user)
		try:
			self.assertRaises(frappe.PermissionError, cancel_demand_payment, demand.name, foreign_ir)
			self.assertRaises(
				frappe.PermissionError, cancel_bulk_demand_payment, json.dumps([demand.name]), foreign_ir
			)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Integration Request", foreign_ir, "status"), "Queued")

	def test_cancel_demand_payment_own_ir_and_completed(self):
		from slcm.api.student_payment import cancel_demand_payment

		user = _user("sec-api-payer2@example.com", ["slcm_Student"])
		mine = _student("SecApi Payer Two", user)
		demand = frappe.get_doc(
			{"doctype": "Fee Demand", "student": mine, "status": "Pending", "outstanding_amount": 100}
		)
		demand.db_insert()
		own_ir = _intent_ir(mine)
		done_ir = _intent_ir(mine, status="Completed")

		frappe.set_user(user)
		try:
			self.assertEqual(cancel_demand_payment(demand.name, own_ir)["status"], "cancelled")
			cancel_demand_payment(demand.name, done_ir)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Integration Request", own_ir, "status"), "Cancelled")
		self.assertEqual(frappe.db.get_value("Integration Request", done_ir, "status"), "Completed")

	def test_fle_sign_up_rejects_invalid_email(self):
		from slcm.slcm.api import fle_sign_up

		fn = getattr(fle_sign_up, "__wrapped__", fle_sign_up)
		self.assertRaises(frappe.InvalidEmailAddressError, fn, "not-an-email", "9999999999")

	def test_fle_sign_up_does_not_reveal_existing_account(self):
		from slcm.slcm.api import fle_sign_up

		fn = getattr(fle_sign_up, "__wrapped__", fle_sign_up)
		existing = _user("sec-api-fle@example.com")
		self.assertEqual(fn(existing, "9999999999")[0], 1)
