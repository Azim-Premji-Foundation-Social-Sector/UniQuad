# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Faculty Portal Attendance API (slcm/api/faculty_portal.py, attendance region) and its page
builder (slcm/faculty_portal/attendance.py).

Run:  bench --site <site> run-tests --module slcm.tests.test_faculty_portal_attendance

Uses an existing Attendance Session that has a class and a roster (skipped on a site without
one). Its class is pointed at a test faculty user for the test; everything is rolled back.

Rules:
  A1  The page lists only sessions of the faculty member's own classes (Active academic years).
  A2  Another faculty member's session is refused (roster, participation, save, RFID).
  A3  A session with no class is allowed only for its instructor (before: for every faculty).
  A4  Writes are POST only and reads GET only; the Faculty Portal role is required.
  A5  Saving records attendance and counts; a locked session is refused.
  A6  "Enable Attendance Marking" off in Faculty Portal Settings: save is refused.
  A7  An administrator's preview cannot save.
  A9  A Cancelled / Postponed session or one on a later day can't be saved or have RFID opened.
  A10 Only Present / Absent are accepted.
  A11 The session's own instructor may open it (a substitute), and RFID opens for the class's
      faculty member even when the session names another instructor.
  A8  Condonation: the faculty member's recommendation is stored (it was silently lost) and
      only on requests of their own classes.
"""

import json

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from slcm.api import faculty_portal as api
from slcm.tests.class_faculty_utils import set_class_faculty

USER = "fp-att-test@example.com"
OTHER = "fp-att-other@example.com"


def _user(email):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": "FP Att", "user_type": "Website User",
						"send_welcome_email": 0}).insert(ignore_permissions=True)
	frappe.get_doc("User", email).add_roles("slcm_Faculty")
	return email


class TestFacultyPortalAttendance(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		row = frappe.db.sql(
			"""SELECT s.name, s.class_name FROM `tabAttendance Session` s
			JOIN `tabAttendance Session Student` r ON r.parent = s.name
			WHERE IFNULL(s.class_name, '') != '' GROUP BY s.name ORDER BY s.name LIMIT 1""",
			as_dict=True,
		)
		faculties = frappe.get_all("Faculty", pluck="name", limit=2, order_by="name")
		years = frappe.get_all("Academic Year", filters={"status": "Active"}, pluck="name", limit=1)
		if not row or len(faculties) < 2 or not years:
			self.skipTest("needs an Attendance Session with a roster, two Faculty and an Active Academic Year")
		self.session, self.class_name = row[0].name, row[0].class_name
		self.faculty, self.other_faculty = (str(f) for f in faculties)
		for fac, email in ((self.faculty, _user(USER)), (self.other_faculty, _user(OTHER))):
			frappe.db.set_value("Faculty", fac, "user_id", email)
		frappe.db.set_value("Classes", self.class_name, "academic_year", years[0])
		set_class_faculty(self.class_name, self.faculty)
		# The session's instructor may open it too (A11): make it the class's faculty member
		frappe.db.set_value("Attendance Session", self.session, "instructor", self.faculty)
		frappe.db.set_single_value("Faculty Portal Settings", "enable_attendance_marking", 1)
		frappe.clear_cache()
		frappe.set_user(USER)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _make_editable(self):
		"""Today's session that started an hour ago (inside the lock window)."""
		frappe.set_user("Administrator")
		start = add_to_date(now_datetime(), hours=-1)
		frappe.db.set_value("Attendance Session", self.session, {
			"session_date": start.date(),
			"session_start_time": start.strftime("%H:%M:%S"),
			"session_end_time": add_to_date(start, minutes=50).strftime("%H:%M:%S"),
			"session_status": "Scheduled",
			"attendance_reopened": 0,
		})
		frappe.set_user(USER)

	def _roster(self):
		return [r.student for r in frappe.get_doc("Attendance Session", self.session).students if r.student]

	# A1
	def test_page_lists_own_sessions(self):
		page = api.get_attendance_page()
		names = {s["name"] for s in page["sessions"]}
		self.assertIn(self.session, names)
		self.assertTrue(all(s["class_name"] == self.class_name for s in page["sessions"]))
		row = next(s for s in page["sessions"] if s["name"] == self.session)
		for key in ("computed_status", "seq", "seq_total", "tasks", "locked", "rfid_seconds_left", "term_key"):
			self.assertIn(key, row)
		frappe.set_user(OTHER)
		self.assertNotIn(self.session, {s["name"] for s in api.get_attendance_page()["sessions"]})

	# A2
	def test_other_faculty_refused(self):
		frappe.set_user(OTHER)
		for call in (
			lambda: api.get_session_students(self.session),
			lambda: api.get_class_participation(self.session),
			lambda: api.save_attendance(self.session, "[]"),
			lambda: api.activate_session_rfid(self.session),
		):
			with self.assertRaises(frappe.PermissionError):
				call()

	# A3
	def test_session_without_class_only_for_instructor(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Attendance Session", self.session, {"class_name": None, "instructor": self.faculty})
		frappe.set_user(OTHER)
		with self.assertRaises(frappe.PermissionError):
			api.get_session_students(self.session)
		frappe.set_user(USER)
		self.assertEqual(api.get_session_students(self.session)["session_name"], self.session)

	# A4
	def test_http_methods_and_portal_role(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for fn in (api.save_attendance, api.activate_session_rfid, api.save_condonation_recommendation):
			self.assertEqual(allowed[fn], ["POST"])
		for fn in (api.get_attendance_page, api.get_session_students, api.get_class_participation,
				   api.get_attendance_history, api.get_condonation_requests):
			self.assertEqual(allowed[fn], ["GET"])
		frappe.set_user("Administrator")
		frappe.get_doc("User", USER).remove_roles("slcm_Faculty")
		frappe.set_user(USER)
		with self.assertRaises(frappe.PermissionError):
			api.get_attendance_page()

	# A5
	def test_save_marks_attendance(self):
		self._make_editable()
		students = self._roster()
		absent = students[0]
		payload = [{"student": s, "status": "Absent" if s == absent else "Present"} for s in students]
		result = api.save_attendance(self.session, json.dumps(payload))
		self.assertEqual(result["absent"], 1)
		self.assertEqual(result["present"], len(students) - 1)
		self.assertEqual(frappe.db.get_value("Attendance Session", self.session, "attendance_marked"), 1)
		self.assertEqual(
			frappe.db.get_value("Student Attendance", {"attendance_session": self.session, "student": absent}, "status"),
			"Absent",
		)

	def test_locked_session_refused(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Attendance Session", self.session, {
			"session_date": "2020-01-01", "session_start_time": "09:00:00", "session_end_time": "10:00:00",
			"attendance_reopened": 0,
		})
		frappe.set_user(USER)
		self.assertTrue(api.get_session_students(self.session)["lock"]["locked"])
		with self.assertRaises(frappe.ValidationError):
			api.save_attendance(self.session, "[]")

	# A9 (regression: the server saved these; only the page made them read-only)
	def test_not_held_and_future_sessions_refused(self):
		students = self._roster()
		payload = json.dumps([{"student": s, "status": "Present"} for s in students])
		for values in ({"session_status": "Cancelled"}, {"session_status": "Postponed"},
					   {"session_date": add_to_date(now_datetime(), days=2).date()}):
			self._make_editable()
			frappe.set_user("Administrator")
			frappe.db.set_value("Attendance Session", self.session, {**values, "rfid_activation_time": None})
			frappe.set_user(USER)
			with self.assertRaises(frappe.ValidationError, msg=str(values)):
				api.save_attendance(self.session, payload)
			with self.assertRaises(frappe.ValidationError, msg=str(values)):
				api.activate_session_rfid(self.session)
		self.assertNotEqual(frappe.db.get_value("Attendance Session", self.session, "session_status"), "Conducted")

	# A10 (regression: any string was stored, e.g. "Late" saved but counted absent)
	def test_only_present_or_absent(self):
		self._make_editable()
		students = self._roster()
		for status in ("Late", "On Leave", "", None):
			payload = [{"student": s, "status": status if i == 0 else "Present"} for i, s in enumerate(students)]
			with self.assertRaises(frappe.ValidationError, msg=repr(status)):
				api.save_attendance(self.session, json.dumps(payload))

	# A11 (regression: RFID refused the class's faculty when the session named another instructor,
	# and that instructor couldn't open the session)
	def test_instructor_and_class_faculty(self):
		self._make_editable()
		frappe.set_user("Administrator")
		frappe.db.set_value("Attendance Session", self.session, {"instructor": self.other_faculty, "rfid_activation_time": None})
		frappe.set_user(OTHER)
		self.assertEqual(api.get_session_students(self.session)["session_name"], self.session)
		frappe.set_user(USER)
		self.assertGreater(api.activate_session_rfid(self.session)["rfid_seconds_left"], 0)

	# A6
	def test_marking_switched_off(self):
		self._make_editable()
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Faculty Portal Settings", "enable_attendance_marking", 0)
		frappe.set_user(USER)
		self.assertFalse(api.get_session_students(self.session)["can_mark"])
		with self.assertRaises(frappe.PermissionError):
			api.save_attendance(self.session, "[]")

	# A7
	def test_admin_preview_cannot_save(self):
		self._make_editable()
		frappe.set_user("Administrator")
		from slcm.faculty_portal.identity import is_admin_preview

		if not is_admin_preview():
			self.skipTest("Administrator has a Faculty record on this site")
		with self.assertRaises(frappe.PermissionError):
			api.save_attendance(self.session, "[]")

	# A8
	def _condonation(self):
		frappe.set_user("Administrator")
		student = self._roster()[0]
		doc = frappe.get_doc({
			"doctype": "Student Attendance Condonation",
			"student": student,
			"class_name": self.class_name,
			"programme": frappe.db.get_value("Classes", self.class_name, "programme"),
			"number_of_sessions": 2,
			"number_of_hours": 2,
			"condonation_reason": frappe.db.get_value("Condonation Reason", {}, "name") or "Medical",
			"final_status": "Pending",
		})
		doc.db_insert()
		frappe.set_user(USER)
		return doc.name

	def test_condonation_recommendation_saved(self):
		name = self._condonation()
		self.assertIn(name, [r["name"] for r in api.get_condonation_requests()])
		api.save_condonation_recommendation(name, "Recommended", "<b>Attended</b> the hospital")
		rec, remarks = frappe.db.get_value("Student Attendance Condonation", name, ["faculty_recommendation", "faculty_remarks"])
		self.assertEqual(rec, "Recommended")
		self.assertEqual(remarks, "Attended the hospital")
		with self.assertRaises(frappe.ValidationError):
			api.save_condonation_recommendation(name, "Maybe")
		frappe.set_user(OTHER)
		self.assertNotIn(name, [r["name"] for r in api.get_condonation_requests()])
		with self.assertRaises(frappe.PermissionError):
			api.save_condonation_recommendation(name, "Not Recommended")
