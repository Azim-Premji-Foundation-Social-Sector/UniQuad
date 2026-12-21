# Copyright (c) 2026, Nishanth and contributors
# For license information, please see license.txt

"""Sync Attendance from RFID on a Time Table entry.

Uses a real Class with at least four enrolled students (like the other RFID tests) and creates its own
reader, venue mapping, Time Table entry and punches. IntegrationTestCase rolls everything back.

    bench --site SITE run-tests --module slcm.slcm.tests.test_rfid_attendance_sync
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, get_datetime, today

from slcm.slcm.doctype.classes.class_time_table import _class_roster
from slcm.slcm.doctype.time_table.rfid_attendance_sync import (
	preview_rfid_attendance,
	sync_rfid_attendance,
)

DEVICE = "TEST-RFIDSYNC-1"
OTHER_DEVICE = "TEST-RFIDSYNC-2"
FROM, TO = "06:00:00", "06:50:00"
WINDOW = ("06:00:00", "06:10:00")


class TestRFIDAttendanceSync(IntegrationTestCase):
	def setUp(self):
		# IntegrationTestCase rolls back only after the whole class; isolate each test
		frappe.db.savepoint("rfid_sync_test")
		frappe.set_user("Administrator")
		self.class_name, self.roster = _class_with_students(4)
		if not self.class_name:
			self.skipTest("Needs a Class with at least four enrolled students")
		self.venue = frappe.db.get_value("Venue Master", {}, "name")
		if not self.venue:
			self.skipTest("Needs a Venue Master")
		self.date = add_days(today(), -3)
		self.tt = self.make_time_table()
		_make_device(DEVICE, self.venue, self.date)
		_make_device(OTHER_DEVICE, None, self.date)
		self.a, self.b, self.c, self.d = self.roster[:4]

		self.punch(self.a.student_id, None, "06:03:10")             # Emp Code = Registration ID
		self.punch("CARD-ONLY-B", self.b.student, "06:05:00")       # card already resolved to the student
		self.punch(self.c.student_id, None, "06:30:00")             # after the window: Absent
		self.punch(self.c.student_id, None, "06:04:00", OTHER_DEVICE)  # reader not at this venue: ignored
		self.punch("NOT-ON-ROSTER", None, "06:06:00")               # counted as another student's tap
		self.make_excused(self.d.student)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="rfid_sync_test")

	def test_preview_marks_tapped_students_present_and_writes_nothing(self):
		before = frappe.db.count("Student Attendance", {"class_schedule": self.tt.name})
		result = preview_rfid_attendance(self.tt.name, *WINDOW)
		rows = {r["student"]: r for r in result["rows"]}

		self.assertEqual(rows[self.a.student]["status"], "Present")
		self.assertEqual(rows[self.b.student]["status"], "Present")
		self.assertEqual(rows[self.c.student]["status"], "Absent")
		self.assertEqual(rows[self.d.student]["action"], "keep")
		self.assertEqual(result["other_taps"], 1)
		self.assertEqual(result["present"], 2)
		self.assertEqual(frappe.db.count("Student Attendance", {"class_schedule": self.tt.name}), before)

	def test_sync_writes_records_and_keeps_excused(self):
		result = sync_rfid_attendance(self.tt.name, *WINDOW)
		self.assertEqual(result["present"], 2)

		records = {r.student: r for r in frappe.get_all(
			"Student Attendance", filters={"attendance_session": result["session"]},
			fields=["student", "status", "source", "hours_counted", "in_time"])}
		self.assertEqual(len(records), len(self.roster))
		self.assertEqual(records[self.a.student].status, "Present")
		self.assertEqual(records[self.a.student].source, "RFID")
		self.assertEqual(get_datetime(records[self.a.student].in_time), get_datetime(f"{self.date} 06:03:10"))
		self.assertGreater(flt(records[self.a.student].hours_counted), 0)
		self.assertEqual(records[self.c.student].status, "Absent")
		self.assertEqual(flt(records[self.c.student].hours_counted), 0)
		self.assertEqual(records[self.d.student].status, "Excused")

	def test_ignores_a_session_left_from_before_a_reschedule(self):
		stale = frappe.copy_doc(frappe.get_doc("Attendance Session", {"class_schedule": self.tt.name}))
		stale.session_date = add_days(self.date, -8)  # the entry used to be on this day
		stale.flags.ignore_validate = True
		stale.db_insert()
		frappe.db.set_value("Attendance Session", stale.name, "creation", "2000-01-01 00:00:00")

		session = sync_rfid_attendance(self.tt.name, *WINDOW)["session"]
		self.assertNotEqual(session, stale.name)
		self.assertEqual(str(frappe.db.get_value("Attendance Session", session, "session_date")), str(self.date))

	def test_second_sync_has_nothing_to_change(self):
		sync_rfid_attendance(self.tt.name, *WINDOW)
		self.assertEqual(preview_rfid_attendance(self.tt.name, *WINDOW)["changes"], 0)

	def test_window_must_be_inside_the_session(self):
		with self.assertRaises(frappe.ValidationError):
			preview_rfid_attendance(self.tt.name, "05:50:00", "06:10:00")
		with self.assertRaises(frappe.ValidationError):
			preview_rfid_attendance(self.tt.name, "06:10:00", "06:05:00")

	def test_needs_an_attendance_role(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			preview_rfid_attendance(self.tt.name, *WINDOW)

	# ── fixtures ─────────────────────────────────────────────────────────────────────────────────

	def make_time_table(self):
		tt = frappe.get_doc({
			"doctype": "Time Table",
			"based_on": "Class",
			"class_name": self.class_name,
			"course": frappe.db.get_value("Classes", self.class_name, "course"),
			"schedule_date": self.date,
			"from_time": FROM,
			"to_time": TO,
			"venue": self.venue,
			"repeat_frequency": "Never",
		})
		tt.flags.ignore_validate = True  # skip venue / faculty clash checks against real timetable data
		tt.insert(ignore_permissions=True)
		return tt

	def make_excused(self, student):
		self.tt.create_attendance_session()
		session = frappe.db.get_value("Attendance Session", {"class_schedule": self.tt.name}, "name")
		doc = frappe.get_doc({
			"doctype": "Student Attendance", "student": student, "attendance_session": session,
			"class_schedule": self.tt.name, "class_name": self.class_name, "based_on": "Time Table",
			"attendance_date": self.date, "date": self.date, "status": "Excused", "source": "Manual",
		})
		doc.flags.ignore_attendance_lock = True
		doc.insert(ignore_permissions=True)

	def punch(self, emp_code, student, clock, device=DEVICE):
		frappe.get_doc({
			"doctype": "RFID SQL Punch Log",
			"source_log_id": 990000000 + frappe.db.count("RFID SQL Punch Log"),
			"emp_code": emp_code,
			"student": student,
			"punch_time": f"{self.date} {clock}",
			"terminal_id": device,
			"terminal_alias": device,
			"sync_status": "Matched" if student else "Unmatched",
		}).insert(ignore_permissions=True)


def _class_with_students(count):
	classes = frappe.get_all("Classes", fields=["name", "course"], order_by="creation desc", limit=50)
	for class_name in (c.name for c in classes if c.course and frappe.db.exists("Course", c.course)):
		roster = [s for s in _class_roster(class_name) if s.student_id]
		if len(roster) >= count:
			return class_name, roster
	return None, []


def _make_device(device, venue, on_date):
	frappe.get_doc({"doctype": "RFID Device", "device_id": device, "device_name": device,
	                "device_type": "Classroom", "is_active": 1}).insert(ignore_permissions=True)
	if venue:
		frappe.get_doc({"doctype": "RFID Device Room Mapping", "device": device, "room": venue,
		                "effective_from": add_days(on_date, -30), "is_active": 1}).insert(ignore_permissions=True)
