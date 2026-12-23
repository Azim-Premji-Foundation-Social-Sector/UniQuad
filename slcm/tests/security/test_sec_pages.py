# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Security regressions for the desk pages and script reports (slcm/slcm/page, slcm/slcm/report)."""

import frappe
from frappe.tests import IntegrationTestCase

PAGE = "slcm.slcm.page."

# dotted path -> must accept POST only (writes reachable at /api/method/)
POST_ONLY = [
	"exam_barcode_sheet.exam_barcode_sheet.generate_barcodes",
	"examination_planner.examination_planner.set_timetable_published",
	*(
		"examination_result.examination_result." + fn
		for fn in (
			"save_access_settings assign_evaluator remove_evaluator save_exam_visibility "
			"update_attendance_eligibility sync_students_from_enrollment sync_students_from_class "
			"save_improvement_marks save_calc_settings download_grade_sample bulk_upload_grades "
			"save_student_remark save_status save_marks auto_generate_grades toggle_lock set_marks_status "
			"export_marks_excel import_marks_excel export_reexam_template import_reexam_marks_excel "
			"setup_repeat_exam_marks send_results_email add_students_to_course "
			"add_students_by_registration_ids remove_student_from_course"
		).split()
	),
	"fee_certificates.fee_certificates.bulk_download_fee_certificates",
	"fee_reminder_tool.fee_reminder_tool.send_manual_reminders",
	"improvement_exam.improvement_exam.save_improvement_setting",
	*(
		"promotion_management.promotion_management." + fn
		for fn in "confirm_promotion publish_promotion discard_draft save_override retry_enrollment".split()
	),
	*("publish_result.publish_result." + fn for fn in "toggle_publish bulk_publish send_bulk_publish_email".split()),
	"re_exam.re_exam.save_re_exam_setting",
	"result_settings.result_settings.save_publish_setting",
	*(
		"rfid_mapping.rfid_mapping." + fn
		for fn in "link_rfid_to_student pull_now unlink_rfid_from_student unmap_cards bulk_import_rfid".split()
	),
	"term_result.term_result.generate_term_results",
	*(
		"transcript_management_page.transcript_management_page." + fn
		for fn in (
			"generate_transcript download_year_based_transcript download_compact_transcript "
			"generate_and_download approve_request reject_request assign_request "
			"bulk_approve_requests bulk_reject_requests"
		).split()
	),
	*(
		"transcript_template_page.transcript_template_page." + fn
		for fn in "save_template delete_template set_default seed_default_templates".split()
	),
]

NOBODY = "sec.pages.nobody@example.com"
INJECT = "x' OR '1'='1"


def _nobody():
	"""A desk (System) user with no roles at all."""
	if not frappe.db.exists("User", NOBODY):
		frappe.get_doc(
			{"doctype": "User", "email": NOBODY, "first_name": "Sec Pages Nobody", "user_type": "System User",
			 "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	return NOBODY


class TestSecPages(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.user = _nobody()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.form_dict = frappe._dict()

	def _as_nobody(self, fn, *args, **kwargs):
		frappe.set_user(self.user)
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	# ── 1. writes are POST only ──────────────────────────────────────────────────
	def test_writes_are_post_only(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for path in POST_ONLY:
			fn = frappe.get_attr(PAGE + path)
			self.assertEqual(allowed.get(fn), ["POST"], path)

	# ── 1. transcript requests need Transcript Request permission ────────────────
	def test_transcript_request_actions_need_permission(self):
		from slcm.slcm.page.transcript_management_page import transcript_management_page as tm

		calls = [
			(tm.approve_request, ("TR-SEC-NONE",)),
			(tm.reject_request, ("TR-SEC-NONE", "no reason")),
			(tm.assign_request, ("TR-SEC-NONE", "Administrator")),
			(tm.bulk_approve_requests, ('["TR-SEC-NONE"]',)),
			(tm.bulk_reject_requests, ('["TR-SEC-NONE"]', "no reason")),
			(tm.get_payment_details, ("TR-SEC-NONE",)),
			(tm.get_requests, ()),
			(tm.get_request_stats, ()),
			(tm.get_students, ()),
			(tm.get_transcript_stats, ()),
			(tm.generate_transcript, ('["STU-SEC-NONE"]',)),
			(tm.download_compact_transcript_pdf, ("STU-SEC-NONE",)),
			(tm.download_year_based_transcript_pdf, ("STU-SEC-NONE",)),
		]
		for fn, args in calls:
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
				self._as_nobody(fn, *args)

	def test_transcript_request_admin_still_allowed(self):
		from slcm.slcm.page.transcript_management_page import transcript_management_page as tm

		# Administrator passes the permission check and reaches the existence check
		with self.assertRaises(frappe.ValidationError) as ctx:
			tm.approve_request("TR-SEC-NONE")
		self.assertNotIsInstance(ctx.exception, frappe.PermissionError)
		self.assertIn("total", tm.get_requests())

	# ── 1. publish result readers apply the page's access check ──────────────────
	def test_publish_result_readers_need_access(self):
		from slcm.slcm.page.publish_result import publish_result as pr

		for fn in (pr.get_publish_stats, pr.get_publish_students, pr.get_programmes_for_exam_plan,
				pr.get_courses_for_exam_plan, pr.get_publish_inst_filter_options):
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
				self._as_nobody(fn, "EP-SEC-NONE")

	def test_fee_reminder_tool_needs_page_access(self):
		from slcm.slcm.page.fee_reminder_tool import fee_reminder_tool as frt

		for fn, args in ((frt.get_pending_demands, ()), (frt.get_filter_options, ()),
				(frt.send_manual_reminders, ('["FD-SEC-NONE"]', "overdue"))):
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
				self._as_nobody(fn, *args)
		# Administrator still sees the tool
		self.assertIn("programs", frt.get_filter_options())

	def test_transcript_template_set_default_needs_write(self):
		from slcm.slcm.page.transcript_template_page import transcript_template_page as ttp

		name = frappe.db.get_value("Transcript Template", {}, "name")
		if not name:
			self.skipTest("no Transcript Template on this site")
		with self.assertRaises(frappe.PermissionError):
			self._as_nobody(ttp.set_default, name)

	def test_rfid_import_reads_only_readable_files(self):
		from slcm.slcm.page.rfid_mapping import rfid_mapping as rf

		f = frappe.get_doc(
			{"doctype": "File", "file_name": "sec-pages-private.csv", "is_private": 1,
			 "content": b"student_id,rfid_uid\nL0,SECRET\n"}
		).insert(ignore_permissions=True)
		with self.assertRaises(frappe.PermissionError):
			self._as_nobody(rf._read_file_rows, f.file_url)
		# the owner (Administrator) still reads it
		self.assertEqual(rf._read_file_rows(f.file_url)[1], ["L0", "SECRET"])

	# ── 2. report filters are bound parameters ───────────────────────────────────
	def test_daily_absentees_date_filter_is_parameterised(self):
		from slcm.slcm.report.daily_absentees.daily_absentees import execute

		for value in ("x'", INJECT):
			_columns, data = execute(frappe._dict(date=value))
			self.assertEqual(data, [], value)

	def test_consecutive_absents_program_filter_is_parameterised(self):
		from slcm.slcm.report.consecutive_absents.consecutive_absents import execute

		for value in ("x'", INJECT):
			_columns, data = execute(frappe._dict(program=value, threshold=1))
			self.assertEqual(data, [], value)
