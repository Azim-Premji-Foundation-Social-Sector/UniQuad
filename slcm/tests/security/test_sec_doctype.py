# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Security regressions for slcm/slcm/doctype/* and slcm/slcm/rfid_sql_agent/*.

bench --site <site> run-tests --module slcm.tests.security.test_sec_doctype

  D1  Write endpoints are POST only (a GET link cannot trigger them).
  D2  Publishing a Student Result Publish writes the CGPA back to Student Master (on_update; the
      old after_save hook was never called by Frappe).
  D3  Attendance has_permission: faculty open only Student Attendance of their own classes' students.
  D4  Condonation has_permission follows the list rule (slcm_Registrar, slcm_Programme Chair) and
      a student's own record matched by official email.
  D5  Stored template text runs without frappe globals; bulk-email text is placeholders only.
  D6  Permission checks on endpoints that had none (CGPA scale, Exam Plan, marks import, bulk email).
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from slcm.tests.class_faculty_utils import set_class_faculty

POST_ONLY = [
	"slcm.slcm.doctype.attendance_session.attendance_session.update_attendance_summary_realtime",
	"slcm.slcm.doctype.bulk_email.bulk_email.create_and_queue",
	"slcm.slcm.doctype.bulk_email.bulk_email.request_stop",
	"slcm.slcm.doctype.bulk_email.bulk_email.resume_sending",
	"slcm.slcm.doctype.bulk_fee_structure_update.bulk_fee_structure_update.preview_bulk_fee_update",
	"slcm.slcm.doctype.cgpa_percentage_scale.cgpa_percentage_scale.save_scale",
	"slcm.slcm.doctype.cgpa_percentage_scale.cgpa_percentage_scale.populate_scale",
	"slcm.slcm.doctype.classes.class_time_table.update_class_time_table",
	"slcm.slcm.doctype.exam_plan.exam_plan_api.create_exam_plan",
	"slcm.slcm.doctype.promotion_run.promotion_run.create_and_queue",
	"slcm.slcm.doctype.student_course_marks.marks_bulk_import.parse_import_file",
	"slcm.slcm.doctype.student_master.enrollment_wizard.enroll_students",
	"slcm.slcm.doctype.student_master.student_master.update_registration_status",
	"slcm.slcm.doctype.student_result_publish.student_result_publish.bulk_publish_results",
	"slcm.slcm.doctype.time_table.time_table.update_attendance_session_realtime",
	"slcm.slcm.doctype.venue_booking.venue_booking.approve_booking",
	"slcm.slcm.rfid_sql_agent.poller.retry_unsynced_pushes",
	"slcm.slcm.rfid_sql_agent.student_map.manual_map",
]

# Controller methods called with frm.call (module path, class name, method)
POST_ONLY_DOC_METHODS = [
	("slcm.slcm.doctype.bulk_fee_collection.bulk_fee_collection", "BulkFeeCollection", "process_bulk_payment"),
	("slcm.slcm.doctype.fee_notification.fee_notification", "FeeNotification", "generate_demands"),
	(
		"slcm.slcm.doctype.parent_login_invite_tool.parent_login_invite_tool",
		"ParentLoginInviteTool",
		"send_invites",
	),
]

FACULTY = "sec-doctype-faculty@example.com"
PLAIN = "sec-doctype-plain@example.com"
REGISTRAR = "sec-doctype-registrar@example.com"
STUDENT = "sec-doctype-student@example.com"


def _user(email, *roles):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "Sec Doctype",
				"user_type": "System User",
				"send_welcome_email": 0,
			}
		).insert(ignore_permissions=True)
	user = frappe.get_doc("User", email)
	user.remove_roles(*[r.role for r in user.roles])
	if roles:
		user.add_roles(*roles)
	return email


class TestSecDoctypePostOnly(IntegrationTestCase):
	# D1
	def test_write_endpoints_are_post_only(self):
		for path in POST_ONLY:
			with self.subTest(path=path):
				fn = frappe.get_attr(path)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	def test_controller_write_methods_are_post_only(self):
		for module, cls, method in POST_ONLY_DOC_METHODS:
			with self.subTest(method=method):
				fn = getattr(getattr(frappe.get_module(module), cls), method)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])


class TestSecResultPublishCgpa(IntegrationTestCase):
	# D2
	def test_publish_updates_student_master_cgpa(self):
		from slcm.slcm.doctype.student_result_publish import student_result_publish as srp

		frappe.set_user("Administrator")
		plan = frappe.get_all("Exam Plan", pluck="name", limit=1)
		students = frappe.get_all("Student Master", pluck="name", limit=50)
		taken = set(frappe.get_all("Student Result Publish", pluck="student"))
		student = next((s for s in students if s not in taken), None)
		if not plan or not student:
			self.skipTest("needs an Exam Plan and a Student Master without a Result Publish")
		frappe.db.set_value("Student Master", student, "current_cgpa", 0, update_modified=False)

		with (
			patch.object(srp, "_calculate_sgpa", return_value=(6.5, 70.0)),
			patch.object(srp, "_calculate_cgpa", return_value=(6.75, 72.5)),
		):
			frappe.get_doc(
				{"doctype": "Student Result Publish", "student": student, "exam_plan": plan[0], "is_published": 1}
			).insert(ignore_permissions=True)

		self.assertEqual(frappe.db.get_value("Student Master", student, "current_cgpa"), 6.75)


class TestSecAttendanceHasPermission(IntegrationTestCase):
	# D3
	def setUp(self):
		from slcm.permissions import _get_faculty_assigned_students

		frappe.set_user("Administrator")
		rows = frappe.db.sql(
			"""SELECT ces.parent AS class_name, se.student
			FROM `tabClass Enrolled Student` ces
			JOIN `tabStudent Enrollment` se ON se.name = ces.student_enrollment
			WHERE ces.parenttype = 'Classes' AND ces.status = 'Enrolled' AND se.status = 'Enrolled'
			LIMIT 1""",
			as_dict=True,
		)
		faculty = frappe.get_all(
			"Faculty", filters={"user_id": ["is", "not set"]}, pluck="name", limit=1
		) or frappe.get_all("Faculty", pluck="name", limit=1)
		if not rows or not faculty:
			self.skipTest("needs a student on a class roster, and a Faculty")
		self.faculty = str(faculty[0])
		frappe.db.set_value("Faculty", self.faculty, "user_id", _user(FACULTY, "slcm_Faculty"))
		set_class_faculty(rows[0].class_name, self.faculty)
		own = set(_get_faculty_assigned_students(self.faculty))
		self.assertIn(rows[0].student, own)
		outsider = frappe.db.get_value("Student Master", {"name": ["not in", list(own)]})
		if not outsider:
			self.skipTest("needs a Student Master outside the class")
		self.own_record = self._attendance("SEC-SA-OWN", rows[0].student)
		self.other_record = self._attendance("SEC-SA-OTHER", outsider)
		frappe.clear_cache()

	def tearDown(self):
		frappe.set_user("Administrator")

	@staticmethod
	def _attendance(name, student):
		"""A bare Student Attendance row (controller validation is not under test here)."""
		frappe.db.delete("Student Attendance", {"name": name})
		doc = frappe.new_doc("Student Attendance")
		doc.update({"student": student, "status": "Present", "attendance_date": frappe.utils.today()})
		doc.name = name
		doc.db_insert()
		return name

	def test_faculty_opens_only_own_class_records(self):
		self.assertTrue(
			frappe.has_permission("Student Attendance", "read", doc=self.own_record, user=FACULTY)
		)
		self.assertFalse(
			frappe.has_permission("Student Attendance", "read", doc=self.other_record, user=FACULTY)
		)
		self.assertFalse(
			frappe.has_permission("Student Attendance", "write", doc=self.other_record, user=FACULTY)
		)

	def test_faculty_rest_get_of_other_class_record_refused(self):
		frappe.set_user(FACULTY)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc("Student Attendance", self.other_record, check_permission=True)

	def test_hook_unrestricted_and_role_less(self):
		from slcm.slcm.doctype.student_attendance.student_attendance import has_permission

		doc = frappe.get_doc("Student Attendance", self.other_record)
		self.assertIs(has_permission(doc, "read", "Administrator"), True)
		self.assertIs(has_permission(doc, "read", _user(REGISTRAR, "System Manager")), True)
		# Roles the list rule does not scope are left to Role Permissions, which refuse a role-less user.
		self.assertIs(has_permission(doc, "read", _user(PLAIN)), True)
		self.assertFalse(frappe.has_permission("Student Attendance", "read", doc=doc, user=PLAIN))


class TestSecCondonationHasPermission(IntegrationTestCase):
	# D4
	def setUp(self):
		frappe.set_user("Administrator")
		student = frappe.get_all("Student Master", pluck="name", limit=1)
		if not student:
			self.skipTest("needs a Student Master")
		self.student = student[0]
		self.doc = frappe.get_doc(
			{"doctype": "Student Attendance Condonation", "student": self.student, "name": "SEC-COND-TEST"}
		)

	def _check(self, user):
		from slcm.slcm.doctype.student_attendance_condonation.student_attendance_condonation import (
			has_permission,
		)

		return has_permission(self.doc, "read", user)

	def test_list_rule_roles_allowed(self):
		self.assertIs(self._check(_user(REGISTRAR, "slcm_Registrar")), True)
		self.assertIs(self._check(_user(REGISTRAR, "slcm_Programme Chair")), True)
		self.assertIs(self._check(_user(REGISTRAR, "AAD Staff")), True)
		self.assertIs(self._check(_user(PLAIN)), False)

	def test_frappe_passes_ptype_as_keyword(self):
		# has_controller_permissions calls frappe.call(method, doc=, ptype=, user=, debug=)
		from frappe.permissions import has_controller_permissions

		self.assertTrue(has_controller_permissions(self.doc, "read", user=_user(REGISTRAR, "slcm_Registrar")))
		self.assertFalse(has_controller_permissions(self.doc, "read", user=_user(PLAIN)))

	def test_student_matched_by_official_email(self):
		_user(STUDENT, "slcm_Student")
		frappe.db.set_value(
			"Student Master", self.student, {"user": None, "email": None, "official_email_id": STUDENT}
		)
		frappe.local.slcm_own_students = {}
		self.assertIs(self._check(STUDENT), True)


class TestSecTemplatesAndChecks(IntegrationTestCase):
	# D5
	def test_stored_text_has_no_frappe_globals(self):
		from slcm.slcm.doctype.fee_certificate_request.fee_certificate_request import _render_stored_text

		self.assertEqual(_render_stored_text("{% if is_paid %}paid{% else %}due{% endif %}", {"is_paid": 1}), "paid")
		self.assertEqual(_render_stored_text("{{ frappe }}", {}), "")
		with self.assertRaises(Exception):
			_render_stored_text("{{ frappe.db.sql('select 1') }}", {})

	# D6
	def test_role_less_user_refused(self):
		from slcm.slcm.doctype.bulk_email.bulk_email import create_and_queue
		from slcm.slcm.doctype.cgpa_percentage_scale.cgpa_percentage_scale import populate_scale, save_scale
		from slcm.slcm.doctype.exam_plan.exam_plan_api import create_exam_plan
		from slcm.slcm.doctype.student_course_marks.marks_bulk_import import parse_import_file

		frappe.set_user(_user(PLAIN))
		# These endpoints commit. Without the permission check each must stop before writing, so the
		# inputs are invalid and the write paths raise RuntimeError instead of touching data.
		blocked = RuntimeError("write path reached")
		try:
			with (
				patch.object(frappe, "get_single", side_effect=blocked),
				patch.object(frappe, "new_doc", side_effect=blocked),
			):
				for call in (
					lambda: save_scale("not json"),
					lambda: populate_scale(),
					lambda: create_exam_plan("SEC-TEST-PLAN", "x"),
					lambda: parse_import_file("/private/files/sec-test-missing.xlsx", "x", "y"),
					lambda: create_and_queue("Student Master", "[]", "x", "s", message="m"),
				):
					with self.subTest(call=call):
						self.assertRaises(frappe.PermissionError, call)
		finally:
			frappe.set_user("Administrator")
