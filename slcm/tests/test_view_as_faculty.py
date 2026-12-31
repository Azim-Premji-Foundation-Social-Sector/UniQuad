"""View as Faculty (slcm.faculty_portal.view_as).

- A desk user who may edit a Faculty sees the Faculty Portal on that faculty member's data, with
  full access, without the Faculty Portal role and without signing in as them.
- Nothing is sent to the faculty member: no Notification Log, no email.
- Their password and portal preferences stay closed; push devices can't be added.
- Users who may not edit the Faculty are refused, and a stale view is ignored.
- Exit ends the view; a faculty member's own portal is unchanged.

Run: bench --site <site> run-tests --module slcm.tests.test_view_as_faculty
"""

import unittest

import frappe
from frappe.tests import IntegrationTestCase

from slcm.api import faculty_portal as faculty_api
from slcm.api import portal_notifications
from slcm.faculty_portal import view_as
from slcm.faculty_portal.access import require_faculty
from slcm.faculty_portal.boot import build_boot
from slcm.faculty_portal.venue import _mine
from slcm.faculty_portal.identity import get_faculty_name, is_admin_preview

STAFF = "zz-viewas-fac-staff@example.com"
NO_PERM = "zz-viewas-fac-noperm@example.com"
DESK_ROLE = "ZZ View As Desk"
STAFF_ROLE = "slcm_Registrar"  # write on Faculty, not an administrator


class TestViewAsFaculty(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		# IntegrationTestCase rolls back once, after the class: the data is made once here
		super().setUpClass()
		row = frappe.db.sql(
			"""select f.name, f.user_id from `tabFaculty` f
			join `tabUser` u on u.name = f.user_id where u.enabled = 1 limit 1""",
			as_dict=True,
		)
		if not row:
			raise unittest.SkipTest("Needs a Faculty linked to an enabled User")
		cls.faculty, cls.faculty_login = str(row[0].name), row[0].user_id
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
		self._new_request()

	def _new_request(self):
		frappe.local.flags.pop("slcm_view_as_faculty", None)

	def _view(self):
		self._as(STAFF, "sid-fac-staff")
		self.assertEqual(view_as.start(self.faculty), "/faculty-portal")
		self._new_request()

	def test_staff_sees_the_faculty_member_with_full_access(self):
		before = self._sent_to_faculty()
		self._view()

		self.assertEqual(frappe.session.user, STAFF)
		self.assertEqual(view_as.viewed_faculty(), self.faculty)
		self.assertEqual(get_faculty_name(), self.faculty)
		self.assertEqual(require_faculty(), self.faculty)  # no Faculty Portal role needed
		self.assertEqual(require_faculty(write=True), self.faculty)  # not a read-only preview
		self.assertFalse(is_admin_preview())

		boot = build_boot()
		self.assertEqual(str(boot["faculty"]["name"]), self.faculty)
		self.assertEqual(boot["view_as"]["faculty_id"], boot["faculty"]["faculty_id"])
		self.assertEqual(boot["user"]["email"], self.faculty_login)
		self.assertFalse(boot["is_preview"])
		self.assertFalse(boot["menu"]["support"])

		self.assertEqual(self._sent_to_faculty(), before)

	def test_password_and_preferences_are_closed(self):
		self._view()
		self.assertRaises(frappe.PermissionError, view_as.block_personal_settings)
		self.assertRaises(frappe.PermissionError, faculty_api.save_preferences, hide_today_schedule=1)

	def test_bookings_and_bell_are_the_faculty_members(self):
		self._view()
		self.assertEqual(_mine()["owner"], self.faculty_login)
		self.assertEqual(portal_notifications._own_logs("faculty")["for_user"], self.faculty_login)
		self.assertEqual(portal_notifications.mark_all_read("faculty"), 0)
		self.assertFalse(portal_notifications.dismiss("faculty", "any"))
		self.assertRaises(frappe.PermissionError, portal_notifications._require_member, "faculty")

	def test_user_who_cannot_edit_the_faculty_is_refused(self):
		self._as(NO_PERM, "sid-fac-noperm")
		self.assertRaises(frappe.PermissionError, view_as.start, self.faculty)

		# a view left in the cache (e.g. the role was removed since) is ignored
		frappe.cache.set_value(view_as.CACHE_PREFIX + "sid-fac-noperm", self.faculty)
		self._new_request()
		self.assertIsNone(view_as.viewed_faculty())
		self.assertIsNone(get_faculty_name())

	def test_view_is_per_session(self):
		self._view()
		self._as(STAFF, "sid-fac-other-browser")
		self.assertIsNone(view_as.viewed_faculty())

	def test_exit_ends_the_view(self):
		self._view()
		self.assertEqual(view_as.stop(), f"/app/faculty/{self.faculty}")
		self._new_request()
		self.assertIsNone(view_as.viewed_faculty())
		self.assertIsNone(get_faculty_name())

	def test_faculty_members_own_portal_is_unchanged(self):
		self._as(self.faculty_login, "sid-fac-own")
		self.assertIsNone(view_as.viewed_faculty())
		self.assertEqual(get_faculty_name(), self.faculty)
		self.assertRaises(frappe.PermissionError, view_as.start, self.faculty)

	def _sent_to_faculty(self):
		return (
			frappe.db.count("Notification Log", {"for_user": self.faculty_login}),
			frappe.db.sql(
				"select count(*) from `tabEmail Queue Recipient` where recipient=%s", self.faculty_login
			)[0][0],
		)
