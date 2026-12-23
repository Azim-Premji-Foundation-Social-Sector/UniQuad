# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Regressions the 2026-12 security pass introduced, and their fixes.

bench --site <site> run-tests --module slcm.tests.security.test_sec_regressions
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

PREFIX = "sec-regr-"


def _user(email, roles=()):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"user_type": "System User",
				"send_welcome_email": 0,
			}
		).insert(ignore_permissions=True)
	user = frappe.get_doc("User", email)
	if roles:
		user.add_roles(*roles)
	return email


def _applicant(name):
	"""A bare Applicant row to link to: db_insert skips the full application form's validation."""
	if not frappe.db.exists("Applicant", name):
		app = frappe.new_doc("Applicant")
		app.name = name
		app.candidate_name = "Sec Regr"
		# Already at the status an allocation save syncs to, so that sync does not re-save it.
		app.status = "Entrance Test Scheduled"
		app.db_insert()
	return name


def _test_city():
	name = PREFIX + "city"
	if not frappe.db.exists("Entrance Test City", name):
		frappe.get_doc({"doctype": "Entrance Test City", "entrance_test_city_name": name}).insert(
			ignore_permissions=True
		)
	return name


class TestSecRegressions(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	# 1. Condonation emails: the shipped templates call frappe.* and must still render.
	def test_condonation_email_renders_frappe_calls(self):
		from slcm.slcm.doctype.student_attendance_condonation.student_attendance_condonation import (
			send_condonation_email,
		)

		template = frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": PREFIX + "condonation",
				"subject": "Condonation {{ doc.student_name }}",
				"response": "{% set u = frappe.utils.get_url('/x') %}Dear {{ student_name }} {{ u }}",
			}
		).insert(ignore_permissions=True)
		frappe.db.set_single_value("Attendance Settings", "l1_assignment_email_template", template.name)
		doc = frappe.get_doc(
			{"doctype": "Student Attendance Condonation", "student_name": "Asha", "final_status": "Pending"}
		)
		before = frappe.db.count("Email Queue")
		with patch.object(frappe.db, "commit"):
			send_condonation_email("l1_assignment_email_template", doc, [PREFIX + "aad@example.com"])
		self.assertEqual(frappe.db.count("Email Queue"), before + 1)
		queued = frappe.get_last_doc("Email Queue")
		self.assertIn("Dear Asha", queued.message)
		self.assertIn(frappe.utils.get_url("/x"), queued.message)

	# 2. Applicants choose their test centre through the portal; Applicant has read only.
	def test_applicant_can_choose_centre_via_portal(self):
		from slcm.admission.doctype.entrance_test_list import entrance_test_list as etl
		from slcm.www.nlsat.eligibility.entrance_test_seat_allocation import save_provider

		applicant = _user(PREFIX + "applicant@example.com", ["Applicant"])
		frappe.db.delete("Has Role", {"parent": applicant, "role": ["!=", "Applicant"]})
		frappe.clear_cache(user=applicant)

		provider = frappe.get_doc(
			{
				"doctype": "Entrance Test Provider",
				"center_name": PREFIX + "Centre",
				"provider_code": "SECRG",
				"center_address": "Addr",
				"campus": frappe.db.get_value("Campus", {}, "name"),
				"city": _test_city(),
				"contact_person": "Test Person",
				"user": "Administrator",
				"email": "sec-regr-centre@example.com",
				"total_capacity": 5,
				"available_capacity": 5,
				"active": 1,
			}
		)
		provider.flags.ignore_mandatory = True
		provider.flags.ignore_links = True
		provider.insert(ignore_permissions=True)

		alloc = frappe.new_doc("Entrance Test Seat Allocation")
		alloc.applicant = _applicant("SEC-REGR-APP-1")
		alloc.email = applicant
		for field, doctype in (
			("academic_year", "Academic Year"),
			("admission_cycle", "Admission Cycle"),
			("campus", "Campus"),
			("program", "Programme"),
		):
			value = frappe.db.get_value(doctype, {}, "name")
			if not value:
				self.skipTest(f"no {doctype} on this site")
			alloc.set(field, value)
		alloc.candidate_name = "Sec Regr"
		alloc.allocation_status = "Preferences Assigned"
		alloc.seat_allocation_published = 1
		alloc.append("assigned_preferences", {"provider": provider.name, "preference_order": 1})
		alloc.flags.ignore_mandatory = True
		alloc.flags.ignore_links = True
		alloc.insert(ignore_permissions=True)

		frappe.set_user(applicant)
		with patch.object(etl, "generate_and_store_admit_card"), patch.object(frappe.db, "commit"):
			res = save_provider(alloc.name, provider.name)
		frappe.set_user("Administrator")

		self.assertEqual(res["center_name"], provider.center_name)
		self.assertEqual(
			frappe.db.get_value("Entrance Test Seat Allocation", alloc.name, "allocation_status"), "Allocated"
		)

	def test_desk_confirm_still_needs_write(self):
		from slcm.admission.doctype.entrance_test_list.entrance_test_list import confirm_applicant_preference

		alloc = frappe.new_doc("Entrance Test Seat Allocation")
		alloc.applicant = _applicant("SEC-REGR-APP-2")
		alloc.candidate_name = "Sec Regr Desk"
		alloc.flags.ignore_mandatory = True
		alloc.flags.ignore_links = True
		alloc.insert(ignore_permissions=True)
		frappe.set_user(_user(PREFIX + "applicant2@example.com", ["Applicant"]))
		with self.assertRaises(frappe.PermissionError):
			confirm_applicant_preference(alloc.name, "x")

	def test_portal_save_provider_is_post_only(self):
		from slcm.www.nlsat.eligibility.entrance_test_seat_allocation import save_provider

		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func.get(save_provider), ["POST"])

	# 3. Bulk Email bodies copied from Email Templates use Jinja logic and must render.
	def test_bulk_email_renders_template_logic(self):
		from slcm.slcm.doctype.bulk_email.bulk_email import _render_message

		doc = frappe._dict(
			subject="Hi {{ first_name or 'Applicant' }}",
			use_html=0,
			message="{% if first_name %}Dear {{ first_name }}{% endif %}",
		)
		self.assertEqual(_render_message(doc, {"first_name": "Asha"}), ("Hi Asha", "Dear Asha"))
		self.assertEqual(_render_message(doc, {"first_name": ""})[0], "Hi Applicant")

	# 4. Roles the attendance list rules do not name keep their Role Permissions access.
	def test_attendance_records_follow_docperm_for_unscoped_roles(self):
		admin = _user(PREFIX + "nlsiu@example.com", ["NLSIU Admin"])
		academics = _user(PREFIX + "academics@example.com", ["Academics User"])
		faculty = _user(PREFIX + "faculty@example.com", ["slcm_Faculty"])
		cases = [(admin, "Time Table"), (admin, "Student Attendance"), (academics, "Time Table")]
		for user, doctype in cases:
			name = frappe.db.get_value(doctype, {}, "name")
			if not name:
				continue
			self.assertTrue(frappe.has_permission(doctype, "read", doc=name, user=user), (user, doctype))
		# Faculty with no linked Faculty record stay scoped out.
		name = frappe.db.get_value("Time Table", {}, "name")
		if name:
			self.assertFalse(frappe.has_permission("Time Table", "read", doc=name, user=faculty))

	# 5. Accounts Manager (read on SLCM Payment Request) may run the single-request sync.
	def test_sync_settlement_allows_accounts_manager(self):
		from slcm.api.sync_settlements import sync_single_payment_settlement

		pr = frappe.db.get_value("SLCM Payment Request", {"razorpay_payment_id": ["in", ["", None]]}, "name")
		if not pr:
			self.skipTest("no SLCM Payment Request without a Razorpay id on this site")
		frappe.set_user(_user(PREFIX + "accounts@example.com", ["Accounts Manager"]))
		# Past the permission check, it stops on the missing Razorpay Payment ID.
		with self.assertRaises(frappe.ValidationError) as ctx:
			sync_single_payment_settlement(pr)
		self.assertNotIsInstance(ctx.exception, frappe.PermissionError)

		frappe.set_user(_user(PREFIX + "nobody@example.com"))
		with self.assertRaises(frappe.PermissionError):
			sync_single_payment_settlement(pr)

	# 6. Marks import logs hold raw marks: reads and deletes need access to the log.
	def test_marks_import_log_endpoints_check_access(self):
		from slcm.slcm.doctype.student_course_marks import marks_bulk_import as mbi

		log = frappe.new_doc("Marks Import Log")
		log.flags.ignore_mandatory = True
		log.flags.ignore_links = True
		log.insert(ignore_permissions=True)
		frappe.set_user(_user(PREFIX + "nobody@example.com"))
		for fn in (mbi.get_preview_page, mbi.get_errors_page, mbi.get_validation_summary, mbi.delete_import_log):
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
				fn(log.name)
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("Marks Import Log", log.name))
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		self.assertEqual(allowed.get(mbi.delete_import_log), ["POST"])
		self.assertEqual(allowed.get(mbi.discard_import_draft), ["POST"])

	# 7. Transcript request list: page roles (Academics User) yes, students no.
	def test_transcript_request_list_uses_page_roles(self):
		from slcm.slcm.page.transcript_management_page.transcript_management_page import (
			get_request_stats,
			get_requests,
		)

		frappe.set_user(_user(PREFIX + "academics@example.com", ["Academics User"]))
		self.assertIn("requests", get_requests())
		get_request_stats()

		frappe.set_user("Administrator")
		student = _user(PREFIX + "student@example.com", ["Student"])
		frappe.set_user(student)
		self.assertTrue(frappe.has_permission("Transcript Request", "read"))  # own-records DocPerm
		for fn in (get_requests, get_request_stats):
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
				fn()
