# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Faculty Portal shell API (slcm/api/faculty_portal.py: boot, bell, announcements, courses, venue
booking, profile, password, preferences) and the access gate (slcm/faculty_portal/access.py).

Run:  bench --site <site> run-tests --module slcm.tests.test_faculty_portal

Uses an existing Faculty record and two Classes (skipped on a site without them); the test user,
its link to the Faculty record and every record created here are rolled back.

Rules:
  F1  Guests, users without the Faculty Portal role and users without a Faculty record are refused.
  F2  An administrator's preview is read-only: every write is refused.
  F3  Writes are POST only, reads GET only (no CSRF-free GET writes).
  F4  My Courses and class students cover only the faculty member's own classes.
  F5  Announcements follow targeting (all / department / specific faculty), expiry and priority order.
  F6  Venue bookings: own list only; only an own, pending booking can be cancelled.
  F7  Preferences: only fields the admin unlocked are saved; values are validated.
  F8  Guests are sent to /faculty; the app's manifest and worker stay public.
Regressions:
  R1  The bell shows Faculty Announcements (it read the admission "Portal Announcement").
  R2  The instant password-reset link endpoint is gone (account takeover from a signed-in browser).
  R3  The unused marks endpoints with weaker checks are gone.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from slcm.api import faculty_portal as api
from slcm.slcm.doctype.classes.class_faculty import class_faculty

USER = "fp-unit-faculty@example.com"


class TestFacultyPortal(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		rows = frappe.db.sql(
			"""SELECT cf.faculty, c.name FROM tabClasses c
			JOIN `tabClass Faculty` cf ON cf.parent = c.name AND cf.parenttype = 'Classes' AND cf.idx = 1
			ORDER BY c.name""",
			as_dict=True,
		)
		mine = [r for r in rows if r.faculty == rows[0].faculty] if rows else []
		other = [r for r in rows if rows and r.faculty != rows[0].faculty]
		if not mine or not other:
			self.skipTest("needs Classes of two different faculty members")
		self.faculty = str(mine[0].faculty)
		self.my_class = mine[0].name
		self.other_class = other[0].name
		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{"doctype": "User", "email": USER, "first_name": "FP Unit", "user_type": "Website User", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", USER).add_roles("slcm_Faculty")
		# Only this user is linked to the faculty record during the test
		frappe.db.sql("UPDATE tabFaculty SET user_id = NULL WHERE user_id = %s", USER)
		frappe.db.set_value("Faculty", self.faculty, "user_id", USER)
		frappe.set_user(USER)

	def tearDown(self):
		frappe.set_user("Administrator")

	# F1
	def test_access_gate(self):
		self.assertEqual(api.get_boot()["faculty"]["name"], frappe.db.get_value("Faculty", self.faculty, "name"))
		frappe.set_user("Administrator")
		frappe.get_doc("User", USER).remove_roles("slcm_Faculty")
		frappe.set_user(USER)
		for call in (api.get_boot, api.get_my_courses, api.get_faculty_notifications, api.get_announcements):
			with self.assertRaises(frappe.PermissionError, msg=call.__name__):
				call()
		frappe.set_user("Guest")
		with self.assertRaises(frappe.AuthenticationError):
			api.get_my_courses()

	def test_no_faculty_record(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Faculty", self.faculty, "user_id", None)
		frappe.set_user(USER)
		# The user's email may still match a Faculty email: only assert when nothing matches
		from slcm.faculty_portal.identity import get_faculty_name

		if get_faculty_name() is None:
			from slcm.faculty_portal.boot import build_boot

			with self.assertRaises(frappe.PermissionError):
				api.get_my_courses()
			self.assertTrue(build_boot()["not_a_faculty"])

	# F2
	def test_admin_preview_is_read_only(self):
		from slcm.faculty_portal.identity import is_admin_preview

		frappe.set_user("Administrator")
		self.assertTrue(is_admin_preview())
		api.get_my_courses()  # reads work
		with self.assertRaises(frappe.PermissionError):
			api.update_profile(phone="123")
		with self.assertRaises(frappe.PermissionError):
			api.save_preferences(font_size_pref="Large")
		with self.assertRaises(frappe.PermissionError):
			api.create_venue_booking("x", "Classroom", "x", "2099-01-01 10:00:00", "2099-01-01 11:00:00", 1)

	# F3
	def test_http_methods(self):
		methods = frappe.allowed_http_methods_for_whitelisted_func
		for fn in (api.create_venue_booking, api.cancel_my_venue_booking, api.update_profile, api.change_password, api.save_preferences):
			self.assertEqual(methods.get(fn), ["POST"], fn.__name__)
		for fn in (api.get_boot, api.get_faculty_notifications, api.get_announcements, api.get_my_courses,
				   api.get_class_students, api.get_my_venue_bookings, api.get_venue_types, api.get_profile):
			self.assertEqual(methods.get(fn), ["GET"], fn.__name__)

	# F4
	def test_own_classes_only(self):
		names = [c["name"] for c in api.get_my_courses()["classes"]]
		self.assertIn(self.my_class, names)
		self.assertNotIn(self.other_class, names)
		self.assertIsInstance(api.get_class_students(self.my_class), list)
		with self.assertRaises(frappe.PermissionError):
			api.get_class_students(self.other_class)

	# F5 + R1
	def test_announcement_targeting_and_bell(self):
		frappe.set_user("Administrator")
		dept = frappe.db.get_value("Faculty", self.faculty, "department")
		other_faculty = (class_faculty(self.other_class) or [None])[0]

		def make(title, priority="Normal", audience="All Faculty", expiry=None, **child):
			doc = frappe.get_doc({
				"doctype": "Faculty Announcement", "title": title, "priority": priority, "is_active": 1,
				"publish_date": add_days(nowdate(), -5), "expiry_date": expiry, "target_audience": audience,
				"announcement_type": "General", "content": "<p>Hello</p><script>alert(1)</script>", **child,
			}).insert(ignore_permissions=True)
			return doc.name

		make("FPT all normal")
		make("FPT all urgent", priority="Urgent")
		make("FPT all important", priority="Important")
		make("FPT expired", expiry=add_days(nowdate(), -1))
		make("FPT other faculty", audience="Specific Faculty", target_faculties=[{"faculty": other_faculty}])
		make("FPT me", audience="Specific Faculty", target_faculties=[{"faculty": self.faculty}])
		if dept:
			make("FPT my dept", audience="Specific Department(s)", target_departments=[{"department": dept}])

		frappe.set_user(USER)
		rows = [a for a in api.get_announcements()["announcements"] if a["title"].startswith("FPT")]
		titles = [a["title"] for a in rows]
		self.assertIn("FPT me", titles)
		self.assertNotIn("FPT other faculty", titles)
		self.assertNotIn("FPT expired", titles)
		if dept:
			self.assertIn("FPT my dept", titles)
		# Urgent, then Important, then Normal
		order = [titles.index(t) for t in ("FPT all urgent", "FPT all important", "FPT all normal")]
		self.assertEqual(order, sorted(order))
		self.assertNotIn("<script", rows[0]["content"])
		bell = [n["title"] for n in api.get_faculty_notifications()["notifications"] if n["type"] == "announcement"]
		self.assertIn("FPT all urgent", bell)

	# F6
	def test_venue_bookings_own_only(self):
		frappe.set_user("Administrator")
		venue = frappe.db.get_value("Venue Master", {"is_active": 1}, ["name", "venue_type"], as_dict=True)
		if not venue:
			self.skipTest("needs an active Venue Master")

		def booking(owner, status="Pending Allotment", day=30):
			doc = frappe.get_doc({
				"doctype": "Venue Booking", "event_name": f"FPT {owner}", "venue_type": venue.venue_type,
				"venue": venue.name, "start_datetime": f"{add_days(nowdate(), day)} 10:00:00",
				"end_datetime": f"{add_days(nowdate(), day)} 11:00:00", "expected_attendees": 1,
				"requester_type": "Faculty", "requester_name": "x",
			})
			doc.flags.ignore_validate = True
			doc.flags.ignore_links = True
			doc.db_insert()
			frappe.db.set_value("Venue Booking", doc.name, {"owner": owner, "status": status}, update_modified=False)
			return doc.name

		mine = booking(USER, day=40)
		allotted = booking(USER, status="Allotted", day=41)
		theirs = booking("someone-else@example.com", day=42)

		frappe.set_user(USER)
		listed = {b["name"] for b in api.get_my_venue_bookings()["bookings"]}
		self.assertIn(mine, listed)
		self.assertNotIn(theirs, listed)
		with self.assertRaises(frappe.PermissionError):
			api.cancel_my_venue_booking(theirs)
		with self.assertRaises(frappe.ValidationError):
			api.cancel_my_venue_booking(allotted)
		api.cancel_my_venue_booking(mine)
		self.assertEqual(frappe.db.get_value("Venue Booking", mine, "status"), "Cancelled")

	def test_create_booking_checks_venue_rules(self):
		"""Regression: venue type, capacity and allowed roles were only applied in the room picker."""
		frappe.set_user("Administrator")
		venue = frappe.db.get_value("Venue Master", {"is_active": 1}, ["name", "venue_type", "capacity"], as_dict=True)
		if not venue:
			self.skipTest("needs an active Venue Master")
		other_type = frappe.db.get_value("Venue Type", {"name": ["!=", venue.venue_type]}, "name") if frappe.db.exists("DocType", "Venue Type") else None
		start = f"{add_days(nowdate(), 50)} 10:00:00"
		end = f"{add_days(nowdate(), 50)} 11:00:00"
		frappe.set_user(USER)
		# Too many people for the room
		with self.assertRaises(frappe.ValidationError):
			api.create_venue_booking("FPT", venue.venue_type, venue.name, start, end, int(venue.capacity or 0) + 1)
		# Not a venue of the chosen type
		if other_type:
			with self.assertRaises(frappe.ValidationError):
				api.create_venue_booking("FPT", other_type, venue.name, start, end, 1)
		self.assertFalse(frappe.db.exists("Venue Booking", {"event_name": "FPT", "owner": USER}))

	# F7
	def test_preferences_gates_and_validation(self):
		boot = api.save_preferences(font_size_pref="Large", hide_today_schedule=1)
		self.assertEqual(boot["settings"]["font_size"], "Large")
		self.assertFalse(boot["settings"]["show_today_schedule"])
		with self.assertRaises(frappe.ValidationError):
			api.save_preferences(font_size_pref="Huge")
		with self.assertRaises(frappe.ValidationError):
			api.save_preferences(primary_color_override="red")
		frappe.db.set_single_value("Faculty Portal Settings", "allow_font_size_override", 0)
		api.save_preferences(font_size_pref="Small")
		self.assertNotEqual(frappe.db.get_value("Faculty Portal User Preferences", USER, "font_size_pref"), "Small")

	# F8
	def test_guest_redirect_and_public_pwa_files(self):
		from slcm.utils.auth_routing import AuthRedirect, intercept_login

		frappe.set_user("Guest")
		for path in ("/faculty-portal.webmanifest", "/faculty-portal-sw.js"):
			frappe.utils.set_request(path=path)
			intercept_login()  # no redirect
		frappe.utils.set_request(path="/faculty-portal/marks")
		with self.assertRaises(AuthRedirect) as caught:
			intercept_login()
		self.assertTrue(caught.exception.location.startswith("/faculty?redirect-to="))

	# R2 + R3
	def test_removed_endpoints(self):
		for name in ("get_reset_password_url", "save_student_marks", "get_student_marks_detail", "drilldown_venue_bookings"):
			self.assertFalse(hasattr(api, name), name)

	def test_profile_update_strips_html(self):
		# Regression: a Faculty with "Auto Create User" ticked (and a linked user) can save its profile
		frappe.db.set_value("Faculty", self.faculty, "auto_create_user", 1)
		api.update_profile(highlights="<b>Bold</b> <script>x</script>")
		self.assertNotIn("<", frappe.db.get_value("Faculty", self.faculty, "highlights") or "")
		with self.assertRaises(frappe.ValidationError):
			api.update_profile(experience_years="-1")
