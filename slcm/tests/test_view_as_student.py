"""View as Student (slcm.student_portal.view_as).

- A desk user who may edit a Student Master sees the Student Portal on that student's data,
  without the Student Portal role and without signing in as the student.
- Nothing is sent to the student: no Notification Log, no email.
- Users who may not edit the Student Master are refused, and a stale view is ignored.
- Exit ends the view; a student's own portal is unchanged.

Run: bench --site <site> run-tests --module slcm.tests.test_view_as_student
"""

import unittest

import frappe
from frappe.tests import IntegrationTestCase

from slcm.api import portal_notifications, student_payment
from slcm.api import student_portal as legacy_portal
from slcm.student_portal import access, view_as
from slcm.student_portal.boot import build_boot, menu

STAFF = "zz-viewas-staff@example.com"
NO_PERM = "zz-viewas-noperm@example.com"
DESK_ROLE = "ZZ View As Desk"
STAFF_ROLE = "slcm_Registration User"  # write on Student Master, no Student Portal role


class TestViewAsStudent(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		# IntegrationTestCase rolls back once, after the class: the data is made once here
		super().setUpClass()
		row = frappe.db.sql(
			"""select sm.name, sm.user from `tabStudent Master` sm
			join `tabUser` u on u.name = sm.user where u.enabled = 1 limit 1""",
			as_dict=True,
		)
		if not row:
			raise unittest.SkipTest("Needs a Student Master linked to an enabled User")
		cls.student, cls.student_login = row[0].name, row[0].user
		if not frappe.db.exists("Role", DESK_ROLE):
			frappe.get_doc({"doctype": "Role", "role_name": DESK_ROLE, "desk_access": 1}).insert()
		cls._user(STAFF, STAFF_ROLE)
		cls._user(NO_PERM, DESK_ROLE)

	@staticmethod
	def _user(email, role):
		if frappe.db.exists("User", email):
			return
		user = frappe.get_doc({"doctype": "User", "email": email, "first_name": "View As", "send_welcome_email": 0})
		user.append("roles", {"role": role})
		user.insert(ignore_permissions=True)

	def setUp(self):
		frappe.cache.delete_keys(view_as.CACHE_PREFIX)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _as(self, user, sid):
		frappe.set_user(user)
		frappe.session.sid = sid
		frappe.local.flags.pop("slcm_view_as", None)

	def _new_request(self):
		frappe.local.flags.pop("slcm_view_as", None)

	def test_staff_sees_the_student_without_signing_in_as_them(self):
		self._as(STAFF, "sid-staff")
		before = self._sent_to_student()

		self.assertEqual(view_as.start(self.student), "/student-portal")
		self._new_request()

		self.assertEqual(frappe.session.user, STAFF)
		self.assertEqual(view_as.viewed_student(), self.student)
		self.assertEqual(access.get_student_name(), self.student)
		self.assertEqual(access.require_student(), self.student)  # no Student Portal role needed
		self.assertEqual(student_payment._require_student(), self.student)
		self.assertEqual(legacy_portal._get_student(), self.student)

		boot = build_boot()
		self.assertEqual(boot["view_as"]["student"], self.student)
		self.assertEqual(boot["student"]["name"], self.student)
		self.assertEqual(boot["user"]["email"], self.student_login)
		# Helpdesk stays in the menu as the student sees it, but no frame path (it would be the viewer's)
		self.assertEqual(boot["menu"]["support"], menu()["support"])
		self.assertEqual(boot["helpdesk_path"], "")

		self.assertEqual(self._sent_to_student(), before)

	def test_bell_shows_the_student_and_changes_nothing(self):
		self._as(STAFF, "sid-staff")
		view_as.start(self.student)
		self._new_request()

		self.assertEqual(portal_notifications._own_logs("student")["for_user"], self.student_login)
		self.assertEqual(portal_notifications.mark_all_read("student"), 0)
		self.assertFalse(portal_notifications.dismiss("student", "any"))

	def test_user_who_cannot_edit_the_student_is_refused(self):
		self._as(NO_PERM, "sid-noperm")
		self.assertRaises(frappe.PermissionError, view_as.start, self.student)

		# a view left in the cache (e.g. the role was removed since) is ignored
		frappe.cache.set_value(view_as.CACHE_PREFIX + "sid-noperm", self.student)
		self._new_request()
		self.assertIsNone(view_as.viewed_student())
		self.assertIsNone(access.get_student_name())

	def test_view_is_per_session(self):
		self._as(STAFF, "sid-staff")
		view_as.start(self.student)

		self._as(STAFF, "sid-other-browser")
		self.assertIsNone(view_as.viewed_student())

	def test_exit_ends_the_view(self):
		self._as(STAFF, "sid-staff")
		view_as.start(self.student)

		self.assertEqual(view_as.stop(), f"/app/student-master/{self.student}")
		self._new_request()
		self.assertIsNone(view_as.viewed_student())
		self.assertIsNone(access.get_student_name())

	def test_students_own_portal_is_unchanged(self):
		self._as(self.student_login, "sid-student")
		self.assertIsNone(view_as.viewed_student())
		self.assertEqual(access.get_student_name(), self.student)
		self.assertRaises(frappe.PermissionError, view_as.start, self.student)

	def _sent_to_student(self):
		return (
			frappe.db.count("Notification Log", {"for_user": self.student_login}),
			frappe.db.sql(
				"select count(*) from `tabEmail Queue Recipient` where recipient=%s", self.student_login
			)[0][0],
		)
