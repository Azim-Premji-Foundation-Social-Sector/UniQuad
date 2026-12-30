# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Parent Portal API (slcm/api/parent_portal.py) and its data builders (slcm/parent_portal/).

Run:  bench --site <site> run-tests --module slcm.tests.test_parent_portal

Uses two existing Student Master records (skipped on a site without two students); the parent
user and the Parent Details row are created inside the test and rolled back.

Rules:
  P1  A parent sees only their own wards: another student's id falls back to their first ward.
  P2  An account that is no student's parent is refused (the boot says not_a_parent).
  P3  The Parent Portal role (Roles & Permissions > Portals) is required for the API too.
  P4  A section switched off in Menu Visibility refuses its API and is blank on the dashboard.
  P5  The attendance calendar accepts only a real "YYYY-MM".
  P6  Guests are sent to /parent; the app's manifest and worker stay public.
Regressions:
  R1  A failed Fees build is reported as an error, not as "no fee records".
  R2  A course left out of SGPA (consider_for_sgpa = 0) stays out.
  R3  A course with no attendance percentage is not counted as below the threshold.
  R4  Entry / exit shows every swipe (paged, optional date range); the dashboard the latest 5,
      and only for the parent's own ward.
  R5  The parent portal's theme (colours, font, layout) comes from Student Portal Settings.
  R6  A course's "attended of total" is hours of hours (total_class_hours), not hours of
      sessions (total_classes).
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from slcm.api import parent_portal as api
from slcm.parent_portal import fees
from slcm.parent_portal.common import attendance_stats
from slcm.parent_portal.results import consider_for_sgpa

PARENT = "pp-test-parent@example.com"


class TestParentPortal(IntegrationTestCase):
	def setUp(self):
		students = frappe.get_all("Student Master", pluck="name", limit=2, order_by="creation desc")
		if len(students) < 2:
			self.skipTest("needs two Student Master records")
		self.ward, self.other = students
		if not frappe.db.exists("User", PARENT):
			frappe.get_doc(
				{"doctype": "User", "email": PARENT, "first_name": "PP Test", "user_type": "Website User", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", PARENT).add_roles("slcm_parent")
		# The parent's row on the ward's Parent Details table
		frappe.get_doc(
			{
				"doctype": "Student Parent",
				"parent": self.ward,
				"parenttype": "Student Master",
				"parentfield": "parents",
				"email": PARENT,
				"first_name": "PP Test",
				"idx": 99,
			}
		).db_insert()
		frappe.set_user(PARENT)

	def tearDown(self):
		frappe.set_user("Administrator")

	# P1
	def test_only_own_wards(self):
		boot = api.get_boot(ward=self.other)
		self.assertFalse(boot["not_a_parent"])
		self.assertEqual(boot["active_ward"], self.ward)
		self.assertEqual([w["name"] for w in boot["wards"]], [self.ward])
		self.assertEqual(api.get_dashboard(ward=self.other)["ward"], self.ward)
		self.assertEqual(api.get_fees(ward=self.other)["ward"], self.ward)

	# P2
	def test_not_a_parent_is_refused(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Student Parent", {"email": PARENT})
		frappe.set_user(PARENT)
		self.assertTrue(api.get_boot()["not_a_parent"])
		with self.assertRaises(frappe.PermissionError):
			api.get_dashboard()

	# P3
	def test_portal_role_required(self):
		frappe.set_user("Administrator")
		frappe.get_doc("User", PARENT).remove_roles("slcm_parent")
		frappe.set_user(PARENT)
		with self.assertRaises(frappe.PermissionError):
			api.get_boot()
		with self.assertRaises(frappe.PermissionError):
			api.get_fees()

	# P4
	def test_switched_off_section(self):
		frappe.db.set_single_value("Parent Portal Settings", "show_menu_results", 0)
		with self.assertRaises(frappe.PermissionError):
			api.get_results()
		self.assertFalse(api.get_boot()["menu"]["results"])
		dash = api.get_dashboard()
		self.assertIsNone(dash["latest_result"])
		self.assertEqual(dash["latest_grades"], [])

	# P5
	def test_month_must_be_valid(self):
		self.assertRegex(api.get_attendance_month(month="2026-08")["month"], r"^2026-08$")
		for bad in ("2026-13", "abc", "1999-01", "2026-8-1"):
			with self.assertRaises(frappe.ValidationError, msg=bad):
				api.get_attendance_month(month=bad)

	# P6
	def test_guest_redirect_and_public_pwa_files(self):
		from slcm.utils.auth_routing import AuthRedirect, intercept_login

		frappe.set_user("Guest")
		for path in ("/parent-portal.webmanifest", "/parent-portal-sw.js"):
			frappe.utils.set_request(path=path)
			intercept_login()  # no redirect
		frappe.utils.set_request(path="/parent-portal/fees")
		with self.assertRaises(AuthRedirect) as caught:
			intercept_login()
		self.assertTrue(caught.exception.location.startswith("/parent?redirect-to="))

	# R1
	def test_failed_fees_build_is_an_error(self):
		with patch("slcm.parent_portal.fees._build_view_model", side_effect=RuntimeError("boom")):
			ctx = fees.get_context(frappe._dict(), self.ward)
			self.assertTrue(ctx.portal_error)
			self.assertTrue(ctx.has_any_fee_records)
			self.assertTrue(api.get_fees()["portal_error"])
			# The dashboard shows "Unable to load fee information" instead of "no fees"
			self.assertTrue(api.get_dashboard()["load_errors"].get("fees"))

	# R2
	def test_consider_for_sgpa(self):
		self.assertEqual(consider_for_sgpa(0), 0)
		self.assertEqual(consider_for_sgpa(1), 1)
		self.assertEqual(consider_for_sgpa(None), 1)

	# R3
	def test_attendance_without_percentage(self):
		rows = [
			frappe._dict(attendance_percentage=None, eligible_for_exam=0),
			frappe._dict(attendance_percentage=80, eligible_for_exam=1),
			frappe._dict(attendance_percentage=50, eligible_for_exam=0),
		]
		stats = attendance_stats(rows, 75)
		self.assertEqual(stats.avg, 65.0)
		self.assertEqual(stats.below, 1)
		self.assertEqual(stats.eligible, 1)
		self.assertEqual(stats.total, 3)

	# R4
	def test_swipes_show_full_history(self):
		frappe.set_user("Administrator")
		for i in range(14):
			frappe.get_doc(
				{
					"doctype": "Attendance Log",
					"name": f"PP-TEST-SWIPE-{i:02d}",
					"student": self.ward,
					"swipe_time": f"2031-01-{1 + i:02d} 09:{i:02d}:30",
					"terminal_alias": "Main Gate",
					"device_id": "DEV-1",
					"source": "RFID",
				}
			).db_insert()
		frappe.set_user(PARENT)

		dash = api.get_dashboard()
		self.assertEqual(len(dash["rfid_logs"]), 5)
		self.assertEqual(dash["rfid_logs"][0]["date"], "14 Jan 2031")

		# Another student's id falls back to the parent's own ward
		first = api.get_swipes(ward=self.other, page_length=5, from_date="2031-01-01", to_date="2031-01-31")
		self.assertEqual(first["ward"], self.ward)
		self.assertEqual(first["total"], 14)
		self.assertTrue(first["has_more"])
		self.assertEqual(len(first["items"]), 5)
		self.assertEqual(first["items"][0]["clock"], "09:13:30 AM")
		self.assertEqual(first["items"][0]["place"], "Main Gate")
		self.assertEqual(first["items"][0]["device"], "DEV-1")

		last = api.get_swipes(start=10, page_length=5, from_date="2031-01-01", to_date="2031-01-31")
		self.assertFalse(last["has_more"])
		self.assertEqual(len(last["items"]), 4)

		ranged = api.get_swipes(from_date="2031-01-03", to_date="2031-01-04")
		self.assertEqual([i["date"] for i in ranged["items"]], ["04 Jan 2031", "03 Jan 2031"])

		with self.assertRaises(frappe.ValidationError):
			api.get_swipes(from_date="2031-01-05", to_date="2031-01-01")

	# R5
	def test_theme_follows_student_portal(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Student Portal Settings", {
			"primary_color": "#123456", "nav_bg_color": "#0f172a", "nav_text_color": "#ffffff",
			"sidebar_position": "Right", "font_family": "Roboto",
		})
		frappe.db.set_single_value("Parent Portal Settings", {"primary_color": "#abcdef", "portal_title": "PP Test Title"})
		frappe.set_user(PARENT)
		theme = api.get_boot()["settings"]
		self.assertEqual(theme["primary_color"], "#123456")
		self.assertEqual(theme["nav_bg_color"], "#0f172a")
		self.assertEqual(theme["sidebar_position"], "Right")
		self.assertEqual(theme["font_family"], "Roboto")
		self.assertIn("Roboto", theme["font_family_css"])
		# Branding stays the parent portal's own
		self.assertEqual(theme["portal_title"], "PP Test Title")

	# R6
	def test_attended_of_total_is_hours(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Attendance Summary", {"student": self.ward})
		frappe.get_doc(
			{
				"doctype": "Attendance Summary",
				"name": "PP-TEST-ASU",
				"student": self.ward,
				"class_name": "PP-TEST-CLASS",
				"total_classes": 2,
				"total_class_hours": 1.67,
				"attended_classes": 0.83,
				"attendance_percentage": 49.7,
			}
		).db_insert()
		frappe.set_user(PARENT)
		course = api.get_attendance()["courses"][0]
		self.assertEqual(course["attended"], 0.83)
		self.assertEqual(course["total"], 1.67)
		self.assertEqual(course["sessions"], 2)
