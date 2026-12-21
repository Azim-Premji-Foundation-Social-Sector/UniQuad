"""View as Parent (slcm.parent_portal.view_as).

- A desk user who may edit a Student Master sees the Parent Portal as one of its parents: all of
  that parent's wards, without the Parent Portal role and without signing in as the parent.
- Only an email on that student's Parent Details can be chosen; users who may not edit the
  Student Master are refused, and a stale view is ignored.
- The bell shows the parent's notifications without changing them; Exit ends the view.

Run: bench --site <site> run-tests --module slcm.tests.test_view_as_parent
"""

import unittest

import frappe
from frappe.tests import IntegrationTestCase

from slcm.api import portal_notifications
from slcm.api.parent_portal import build_boot
from slcm.api.student_payment import _require_parent_for_student
from slcm.parent_portal import view_as
from slcm.slcm.utils.parent_portal import get_parent_context, get_parent_wards

STAFF = "zz-viewas-pstaff@example.com"
NO_PERM = "zz-viewas-pnoperm@example.com"
DESK_ROLE = "ZZ View As Desk"
STAFF_ROLE = "slcm_Registration User"  # write on Student Master, no Parent Portal role


class TestViewAsParent(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		# IntegrationTestCase rolls back once, after the class: the data is made once here
		super().setUpClass()
		row = frappe.db.sql(
			"""select parent, email from `tabStudent Parent`
			where parenttype = 'Student Master' and ifnull(email, '') != '' limit 1""",
			as_dict=True,
		)
		if not row:
			raise unittest.SkipTest("Needs a Student Master with a parent email")
		cls.student, cls.email = row[0].parent, row[0].email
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
		frappe.local.flags.pop("slcm_view_as_parent", None)

	def _start(self):
		self._as(STAFF, "sid-pstaff")
		url = view_as.start(self.student, self.email)
		self._new_request()
		return url

	def test_lists_the_students_parents(self):
		self._as(STAFF, "sid-pstaff")
		emails = [p["email"] for p in view_as.get_parents(self.student)]
		self.assertIn(self.email, emails)

	def test_staff_sees_the_parents_portal(self):
		self.assertEqual(self._start(), f"/parent-portal?ward={self.student}")

		self.assertEqual(frappe.session.user, STAFF)
		self.assertEqual(view_as.viewed_parent(), self.email)

		ctx = frappe._dict()
		student = get_parent_context(ctx, self.student)
		self.assertEqual(student.name, self.student)
		self.assertFalse(ctx.is_preview)  # payments stay on: full access
		self.assertEqual({w.name for w in ctx.wards}, set(get_parent_wards(self.email)))
		self.assertEqual(_require_parent_for_student(self.student), self.student)

		boot = build_boot(self.student)
		self.assertEqual(boot["user"]["email"], self.email)
		self.assertEqual(boot["view_as"]["email"], self.email)
		self.assertEqual(boot["active_ward"], self.student)

	def test_bell_shows_the_parent_and_changes_nothing(self):
		self._start()
		self.assertEqual(portal_notifications._own_logs("parent")["for_user"], self.email)
		self.assertEqual(portal_notifications.mark_all_read("parent"), 0)
		self.assertFalse(portal_notifications.dismiss("parent", "any"))

	def test_only_this_students_parents_can_be_chosen(self):
		self._as(STAFF, "sid-pstaff")
		self.assertRaises(frappe.PermissionError, view_as.start, self.student, "someone-else@example.com")

	def test_user_who_cannot_edit_the_student_is_refused(self):
		self._as(NO_PERM, "sid-pnoperm")
		self.assertRaises(frappe.PermissionError, view_as.start, self.student, self.email)
		self.assertRaises(frappe.PermissionError, view_as.get_parents, self.student)

		frappe.cache.set_value(view_as.CACHE_PREFIX + "sid-pnoperm", {"student": self.student, "email": self.email})
		self._new_request()
		self.assertIsNone(view_as.viewed_parent())

	def test_exit_ends_the_view(self):
		self._start()
		self.assertEqual(view_as.stop(), f"/app/student-master/{self.student}")
		self._new_request()
		self.assertIsNone(view_as.viewed_parent())

	def test_view_is_per_session(self):
		self._start()
		self._as(STAFF, "sid-pother-browser")
		self.assertIsNone(view_as.viewed_parent())

	def test_parent_listed_twice_gets_the_student_once(self):
		# The same email as e.g. Father and Guardian on one Student Master
		row = frappe.new_doc("Student Parent", parent_doc=frappe.get_doc("Student Master", self.student), parentfield="parents")
		row.update({"email": self.email, "relation": "Guardian", "first_name": "Second Row", "idx": 99})
		row.db_insert()

		self._start()
		ctx = frappe._dict()
		get_parent_context(ctx, self.student)
		names = [w.name for w in ctx.wards]
		self.assertEqual(len(names), len(set(names)))
		self.assertIn(self.student, names)
