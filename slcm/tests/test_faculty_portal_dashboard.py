# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Faculty Portal dashboard API (slcm/api/faculty_portal.py get_dashboard, drill-downs, calendar)
and the faculty Google Calendar sync methods.

Run:  bench --site <site> run-tests --module slcm.tests.test_faculty_portal_dashboard

Uses existing Classes records (skipped on a site with none); the faculty user, the Faculty link
and the sessions are created inside the test and rolled back.

Rules:
  D1  Guests and accounts without the Faculty Portal role are refused.
  D2  Only the faculty member's own classes are counted and listed.
  D3  "Attendance Tasks" is one number: dashboard tile = drill-down rows = navbar bell / pill.
  D4  The Students drill-down has one row per student, matching the Students figure.
  D5  Reads are GET only; the calendar sync (a write) is POST only and refused in an admin preview.
Regressions:
  R1  Today's session marked with everyone absent shows as marked (was: present count > 0).
  R2  A cancelled session is never an attendance task.
  R3  Institutional Calendar entries that ended before the range are not returned.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from slcm.api import faculty_portal as api
from slcm.slcm.doctype.time_table import google_calendar_sync as gcal
from slcm.tests.class_faculty_utils import clear_faculty_classes, set_class_faculty

USER = "fp-dash-test@example.com"
# Sessions made by a test, removed in tearDown (IntegrationTestCase rolls back per class only)
_MADE = []


def _session(class_name, date, marked=0, status="Scheduled", start="08:00:00", end="09:00:00", **extra):
	doc = frappe.get_doc(
		{
			"doctype": "Attendance Session",
			"class_name": class_name,
			"session_date": date,
			"session_type": "Lecture",
			"session_status": status,
			"session_start_time": start,
			"session_end_time": end,
			"attendance_marked": marked,
			**extra,
		}
	)
	doc.name = frappe.generate_hash(length=12)
	doc.db_insert()
	_MADE.append(doc.name)
	return doc.name


class TestFacultyPortalDashboard(IntegrationTestCase):
	def setUp(self):
		active = frappe.get_all("Academic Year", filters={"status": "Active"}, pluck="name")
		filters = {"academic_year": ["in", active]} if active else {}
		classes = frappe.get_all("Classes", filters=filters, pluck="name", limit=2)
		if not classes:
			self.skipTest("needs a Classes record in an active academic year")
		self.mine = classes[0]
		self.faculty = frappe.get_all("Faculty", pluck="name", limit=1)[0]
		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{"doctype": "User", "email": USER, "first_name": "FP Dash", "user_type": "Website User", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", USER).add_roles("slcm_Faculty")
		# Only this class is the test faculty member's
		frappe.db.set_value("Faculty", {"user_id": USER}, "user_id", None)
		frappe.db.set_value("Faculty", self.faculty, "user_id", USER)
		clear_faculty_classes(self.faculty)
		set_class_faculty(self.mine, self.faculty)
		self.other = classes[1] if len(classes) > 1 else None
		frappe.set_user(USER)

	def tearDown(self):
		frappe.set_user("Administrator")
		if _MADE:
			frappe.db.delete("Attendance Session", {"name": ["in", _MADE]})
			_MADE.clear()

	# D1
	def test_guest_and_role_refused(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.AuthenticationError):
			api.get_dashboard()
		frappe.set_user("Administrator")
		frappe.get_doc("User", USER).remove_roles("slcm_Faculty")
		frappe.set_user(USER)
		with self.assertRaises(frappe.PermissionError):
			api.get_dashboard()
		with self.assertRaises(frappe.PermissionError):
			api.drilldown_students()

	# D2
	def test_only_own_classes(self):
		mine = _session(self.mine, today())
		if self.other:
			_session(self.other, today())
		d = api.get_dashboard()
		self.assertEqual(d["kpis"]["courses"], 1)
		self.assertEqual([s["name"] for s in d["todays_sessions"]], [mine])
		self.assertEqual([r["class_name"] for r in api.drilldown_subjects()["rows"]], [self.mine])

	# D3 + R2
	def test_attendance_tasks_agree(self):
		yesterday = add_days(today(), -1)
		# The class may already have unmarked sessions on this site: compare against what was there.
		before = {r["session"] for r in api.drilldown_pending_attendance()["rows"]}
		pending = _session(self.mine, yesterday)
		marked = _session(self.mine, yesterday, marked=1)
		cancelled = _session(self.mine, yesterday, status="Cancelled")
		d = api.get_dashboard()
		drill = api.drilldown_pending_attendance()
		bell = api.get_faculty_notifications()
		rows = {r["session"] for r in drill["rows"]}
		self.assertEqual(rows - before, {pending})
		self.assertNotIn(marked, rows)
		self.assertNotIn(cancelled, rows)
		self.assertEqual(d["kpis"]["attendance_tasks"], len(rows))
		self.assertEqual(d["task_counts"]["course_att"], len(rows))
		self.assertEqual(bell["pending_sessions"], len(rows))

	# D4
	def test_students_drilldown_matches_figure(self):
		d = api.get_dashboard()
		drill = api.drilldown_students()
		self.assertEqual(drill["count"], d["kpis"]["students"])
		self.assertEqual(len({r["student_id"] for r in drill["rows"]}), drill["count"])

	# R1
	def test_marked_with_everyone_absent(self):
		name = _session(self.mine, today(), marked=1, present_count=0, absent_count=5, total_students=5)
		row = next(s for s in api.get_dashboard()["todays_sessions"] if s["name"] == name)
		self.assertTrue(row["attendance_marked"])

	# D5
	def test_http_methods(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for fn in (api.get_dashboard, api.drilldown_subjects, api.drilldown_students, api.drilldown_pending_attendance,
				   api.get_faculty_calendar, api.get_announcement_ticker, gcal.get_faculty_sync_classes):
			self.assertEqual(allowed[fn], ["GET"], fn.__name__)
		self.assertEqual(allowed[gcal.sync_faculty_calendar], ["POST"])

	def test_sync_refused_in_admin_preview(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Faculty", {"user_id": "Administrator"}, "user_id", None)
		with self.assertRaises(frappe.PermissionError):
			gcal.sync_faculty_calendar("someone@example.com")

	# R3
	def test_institutional_calendar_lower_bound(self):
		ay = frappe.get_all("Academic Year", pluck="name", limit=1)
		if not ay:
			self.skipTest("needs an Academic Year")
		start = add_days(today(), -400)
		for name1, s, e in (("FP old entry", start, add_days(start, 1)), ("FP current entry", today(), today())):
			frappe.get_doc(
				{"doctype": "Institutional Calendar", "name1": name1, "academic_year": ay[0], "entry_type": "Holiday",
				 "start_date": s, "end_date": e, "status": "Active"}
			).db_insert()
		titles = {i["title"] for i in api._cal_institutional(frappe.utils.getdate(today()), frappe.utils.getdate(add_days(today(), 7)))}
		self.assertIn("FP current entry", titles)
		self.assertNotIn("FP old entry", titles)
