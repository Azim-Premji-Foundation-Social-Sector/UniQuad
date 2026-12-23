# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Security regressions for the Examination Planner / exam plan API follow-ups."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

PLANNER = "slcm.slcm.page.examination_planner.examination_planner."
PLAN_API = "slcm.slcm.doctype.exam_plan.exam_plan_api."

POST_ONLY = [
	*(
		PLANNER + fn
		for fn in (
			"create_plan save_mapping unmap carry_forward_all save_window enrol_students "
			"mark_registration_paid set_reexam_allowed save_reexam_timetable save_timetable "
			"import_timetable save_assessment_grid import_assessment_sheet create_assessment_schedule "
			"sync_all_students update_eligibility generate_barcodes apply_access set_status_all "
			"generate_results publish_all"
		).split()
	),
	*(
		PLAN_API + fn
		for fn in (
			"save_component save_assessment_type save_schema save_course_schema unmap_course_schema "
			"sync_course_schedule_from_assignments purge_old_change_logs"
		).split()
	),
	"slcm.slcm.doctype.bulk_fee_structure_update.bulk_fee_structure_update.apply_bulk_fee_update",
	"slcm.slcm.page.cgpa_scale_page.cgpa_scale_page.save_scale",
	"slcm.slcm.page.cgpa_scale_page.cgpa_scale_page.populate_scale",
]

# Second sweep: every remaining whitelisted write the Frappe semgrep rule flagged app-wide.
SWEEP_POST_ONLY = [
	"slcm.admission.doctype.admission_cycle_program.admission_cycle_program.save_program_media",
	"slcm.admission.doctype.applicant_fee_assignment.applicant_fee_assignment.bulk_convert_to_student",
	"slcm.admission.doctype.entrance_test_list.entrance_test_list.confirm_applicant_preference",
	"slcm.admission.doctype.entrance_test_list.entrance_test_list.confirm_rescheduled_preference",
	"slcm.admission.doctype.entrance_test_list.entrance_test_list.EntranceTestList.generate_next_preference_lists",
	"slcm.admission.doctype.entrance_test_list.entrance_test_list.publish_seat_allocations_for_test_list",
	"slcm.admission.doctype.entrance_test_seat_allocation.entrance_test_seat_allocation.publish_results",
	"slcm.admission.doctype.entrance_test_seat_allocation.entrance_test_seat_allocation.publish_seat_allocations",
	"slcm.admission.doctype.entrance_test_seat_allocation.entrance_test_seat_allocation.reject_and_allocate_applicants",
	"slcm.admission.doctype.entrance_test_seat_allocation.entrance_test_seat_allocation.reschedule_applicants",
	"slcm.admission.doctype.interview_seat_allocation.interview_seat_allocation.reschedule_applicants",
	"slcm.admission.doctype.merit_list.merit_list.publish_merit_list",
	"slcm.admission.doctype.merit_list.merit_list.unpublish_merit_list",
	"slcm.admission.web_form.applicant_form.applicant_form.switch_applicant_program",
	"slcm.admission_cancel_api.submit_admission_cancellation",
	"slcm.pace.doctype.pace_application.pace_application.fix_orphaned_pace_files",
	"slcm.pace.web_form.pace_application_form.pace_application_form.log_pace_payment_gateway_closed",
	"slcm.pace.web_form.pace_application_form.pace_application_form.submit_pace_application",
	"slcm.pace.web_form.pace_application_form.pace_application_form.verify_pace_payment_signature",
	"slcm.slcm.doctype.promotion_run.promotion_run.mark_as_exempt",
	"slcm.slcm.doctype.promotion_run.promotion_run.promote_anyway",
	"slcm.slcm.doctype.promotion_run.promotion_run.retry_unresolved",
	"slcm.slcm.doctype.student_course_marks.marks_bulk_import.retry_failed_rows",
	"slcm.slcm.doctype.student_course_marks.marks_bulk_import.start_bulk_import",
	"slcm.slcm.doctype.student_course_marks.marks_bulk_import.start_validation",
	"slcm.slcm.doctype.student_master.student_master.apply_student_ids",
	"slcm.slcm.doctype.student_master.student_master.change_fee_structure_admin",
	"slcm.slcm.doctype.student_master.student_master.upload_sections_bulk",
	"slcm.slcm.doctype.student_master.student_master.upload_student_ids_bulk",
	"slcm.slcm.doctype.student_result_publish.student_result_publish.recalculate_cgpa",
	"slcm.slcm.doctype.student_result_publish.student_result_publish.unpublish_results",
	"slcm.slcm.doctype.venue_booking.venue_booking.approve_venue_swap",
	"slcm.slcm.doctype.venue_booking.venue_booking.cancel_booking",
	"slcm.slcm.doctype.venue_booking.venue_booking.reject_booking",
	"slcm.slcm.doctype.venue_booking.venue_booking.reject_venue_swap",
	"slcm.slcm.page.improvement_exam.improvement_exam.bulk_save_improvement_setting",
	"slcm.slcm.page.improvement_exam.improvement_exam.mark_improvement_paid",
	"slcm.slcm.page.re_exam.re_exam.bulk_save_re_exam_setting",
	"slcm.slcm.page.re_exam.re_exam.enroll_upload",
	"slcm.slcm.page.re_exam.re_exam.mark_re_exam_paid",
	"slcm.slcm.page.re_exam.re_exam.set_student_re_exam_allowed",
	"slcm.slcm.page.result_settings.result_settings.save_access_setting",
	"slcm.slcm.rfid_sql_agent.poller.reset_watermark",
	"slcm.slcm.rfid_sql_agent.student_map.unmap_rows",
	"slcm.www.nlsat.eligibility.interview_management.save_feedback",
]

NOBODY = "sec.followups.nobody@example.com"


class TestSecFollowups(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		if not frappe.db.exists("User", NOBODY):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": NOBODY,
					"first_name": "Sec Followups Nobody",
					"user_type": "System User",
					"send_welcome_email": 0,
				}
			).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_writes_are_post_only(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for path in POST_ONLY:
			self.assertEqual(allowed.get(frappe.get_attr(path)), ["POST"], path)

	def test_sweep_writes_are_post_only(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for path in SWEEP_POST_ONLY:
			mod, _, attr = path.rpartition(".")
			try:
				fn = frappe.get_attr(path)
			except (ImportError, AttributeError):
				# Document method: <module>.<Class>.<method>
				mod_path, _, cls = mod.rpartition(".")
				fn = getattr(getattr(frappe.get_module(mod_path), cls), attr)
			self.assertEqual(allowed.get(fn), ["POST"], path)

	def test_reschedule_refuses_roleless_desk_user(self):
		from slcm.admission.doctype.entrance_test_seat_allocation import entrance_test_seat_allocation as etsa
		from slcm.admission.doctype.interview_seat_allocation import interview_seat_allocation as isa

		with patch.object(frappe.db, "commit"):
			for fn, args in (
				(etsa.reschedule_applicants, ("[]", "[]", "2099-01-01", "x")),
				(isa.reschedule_applicants, ("[]", None, None, None, "x")),
			):
				frappe.set_user(NOBODY)
				try:
					with self.assertRaises(frappe.PermissionError, msg=fn.__module__):
						fn(*args)
				finally:
					frappe.set_user("Administrator")

	def test_downloads_stay_get(self):
		# Opened with window.open: they must keep accepting GET.
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for fn in ("download_timetable", "download_assessment_sheet", "download_log_issues"):
			self.assertIn("GET", allowed.get(frappe.get_attr(PLANNER + fn)), fn)

	def test_exam_plan_api_writes_refuse_roleless_desk_user(self):
		from slcm.slcm.doctype.exam_plan import exam_plan_api as api

		calls = [
			(api.save_component, ("Sec Comp", "Internal")),
			(api.save_assessment_type, ("Sec Type", "Internal")),
			(api.save_schema, ("{}",)),
			(api.save_course_schema, ("NO-PLAN", "[]")),
			(api.unmap_course_schema, ("NO-PLAN", "[]")),
			(api.sync_course_schedule_from_assignments, ("NO-PLAN",)),
			(api.purge_old_change_logs, ()),
		]
		# Nothing may be written even if a check were missing.
		with patch.object(frappe.db, "commit"):
			for fn, args in calls:
				frappe.set_user(NOBODY)
				try:
					with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
						fn(*args)
				finally:
					frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("Exam Component", "Sec Comp"))
