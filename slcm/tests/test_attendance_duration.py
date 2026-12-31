# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Class durations are decimal hours.

Run:  bench --site <site> run-tests --module slcm.tests.test_attendance_duration

Regressions:
  R1  Time Table duration is decimal hours (50 min = 0.83 h), not hours + minutes / 100 (0.50).
  R2  The patch fixes stored Time Table / Attendance Session durations and the Student
      Attendance hours copied from them, leaves hand-set and absent hours alone, and is safe
      to run twice.
"""

import frappe
from frappe.tests import IntegrationTestCase

from slcm.patches.v2_0 import attendance_decimal_duration_hours as patch
from slcm.slcm.doctype.time_table.time_table import duration_in_hours


class TestAttendanceDuration(IntegrationTestCase):
	# R1
	def test_duration_in_hours(self):
		self.assertEqual(duration_in_hours("09:00:00", "09:50:00"), 0.83)
		self.assertEqual(duration_in_hours("09:00:00", "09:55:00"), 0.92)
		self.assertEqual(duration_in_hours("10:00:00", "11:30:00"), 1.5)
		self.assertEqual(duration_in_hours("10:00:00", "12:00:00"), 2.0)
		self.assertEqual(duration_in_hours("12:00:00", "11:00:00"), 0)

	# R2
	def test_patch_fixes_stored_hours(self):
		student = frappe.get_all("Student Master", pluck="name", limit=1)
		if not student:
			self.skipTest("needs a Student Master record")
		student = student[0]

		frappe.get_doc({
			"doctype": "Time Table", "name": "DUR-TEST-TT", "from_time": "09:00:00", "to_time": "09:50:00",
			"duration_hours": 0.5, "schedule_date": "2031-02-03",
		}).db_insert()
		frappe.get_doc({
			"doctype": "Attendance Session", "name": "DUR-TEST-AS", "session_date": "2031-02-03",
			"session_type": "Lecture", "session_status": "Conducted",
			"session_start_time": "09:00:00", "session_end_time": "09:50:00", "duration_hours": 0.5,
		}).db_insert()
		rows = {"present": 0.5, "absent": 0, "manual": 0.25}
		for key, hours in rows.items():
			frappe.get_doc({
				"doctype": "Student Attendance", "name": f"DUR-TEST-SA-{key}", "student": student,
				"attendance_session": "DUR-TEST-AS", "attendance_date": "2031-02-03", "date": "2031-02-03",
				"status": "Absent" if key == "absent" else "Present", "source": "RFID",
				"session_type": "Lecture", "based_on": "Time Table", "hours_counted": hours,
			}).db_insert()

		for _ in range(2):  # idempotent
			patch.execute()
			self.assertEqual(frappe.db.get_value("Time Table", "DUR-TEST-TT", "duration_hours"), 0.83)
			self.assertEqual(frappe.db.get_value("Attendance Session", "DUR-TEST-AS", "duration_hours"), 0.83)
			self.assertEqual(frappe.db.get_value("Student Attendance", "DUR-TEST-SA-present", "hours_counted"), 0.83)
			self.assertEqual(frappe.db.get_value("Student Attendance", "DUR-TEST-SA-absent", "hours_counted"), 0)
			self.assertEqual(frappe.db.get_value("Student Attendance", "DUR-TEST-SA-manual", "hours_counted"), 0.25)
