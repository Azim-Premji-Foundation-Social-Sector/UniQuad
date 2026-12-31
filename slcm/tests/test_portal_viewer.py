"""The Portal viewer (spec/GLOSSARY.md): one answer to "which student / ward is this request for".

- student_portal.access is the only Student Master lookup for a login; every student API uses it,
  so all of them refuse an account without the Student Portal role (audit S1). Before, the
  transcript-request and fee-certificate APIs ran their own lookup and skipped the role check.
- parent_portal.access.require_parent_of is the one "is the caller a parent of this student" check.

Run: bench --site <site> run-tests --module slcm.tests.test_portal_viewer
"""

import unittest

import frappe
from frappe.tests import IntegrationTestCase

from slcm.api import fee_certificate, student_payment, transcript_request
from slcm.api import student_portal as student_portal_api
from slcm.parent_portal.access import get_parent_wards, require_parent_of
from slcm.student_portal.access import current_student, require_student, student_for_user

WITH_ROLE = "zz-viewer-student@example.com"
NO_ROLE = "zz-viewer-norole@example.com"
PARENT = "zz-viewer-parent@example.com"
STUDENT_ROLE = "slcm_Student"


class TestPortalViewer(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		# IntegrationTestCase rolls back once, after the class: the data is made once here
		super().setUpClass()
		students = frappe.get_all("Student Master", pluck="name", limit=2, order_by="creation desc")
		if len(students) < 2:
			raise unittest.SkipTest("Needs two Student Master records")
		cls.student, cls.other = students
		cls._user(WITH_ROLE, STUDENT_ROLE)
		cls._user(NO_ROLE, None)
		cls._user(PARENT, None)
		# Link the test logins by official email, the field students sign in with
		frappe.db.set_value("Student Master", cls.student, "official_email_id", WITH_ROLE, update_modified=False)
		frappe.db.set_value("Student Master", cls.other, "official_email_id", NO_ROLE, update_modified=False)
		frappe.get_doc(
			{
				"doctype": "Student Parent",
				"parenttype": "Student Master",
				"parentfield": "parents",
				"parent": cls.student,
				"first_name": "Viewer Parent",
				"email": PARENT,
			}
		).db_insert()

	@staticmethod
	def _user(email, role):
		if frappe.db.exists("User", email):
			return
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "Viewer", "user_type": "Website User", "send_welcome_email": 0}
		)
		if role:
			user.append("roles", {"role": role})
		user.insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")

	# Student side

	def test_lookup_is_plain(self):
		"""student_for_user finds the record whatever the roles; Guest and blanks find nothing."""
		self.assertEqual(student_for_user(WITH_ROLE), self.student)
		self.assertEqual(student_for_user(NO_ROLE), self.other)
		self.assertIsNone(student_for_user("Guest"))
		self.assertIsNone(student_for_user(None))

	def test_student_with_role_is_resolved_everywhere(self):
		frappe.set_user(WITH_ROLE)
		self.assertEqual(current_student(), self.student)
		self.assertEqual(require_student(), self.student)
		self.assertEqual(student_payment._require_student(), self.student)
		self.assertEqual(student_portal_api._get_student(), self.student)
		self.assertEqual(transcript_request._require_student(), self.student)
		self.assertEqual(fee_certificate.get_student_name(), self.student)

	def test_no_portal_role_is_refused_everywhere(self):
		"""Regression (audit S1): transcript and fee-certificate APIs skipped the role check."""
		frappe.set_user(NO_ROLE)
		self.assertIsNone(current_student())
		self.assertIsNone(student_portal_api._get_student())
		self.assertIsNone(fee_certificate.get_student_name())
		for check in (require_student, student_payment._require_student, transcript_request._require_student):
			with self.subTest(check=check.__module__):
				self.assertRaises(frappe.PermissionError, check)

	def test_guest_is_refused(self):
		frappe.set_user("Guest")
		self.assertIsNone(current_student())
		self.assertRaises(frappe.AuthenticationError, transcript_request._require_student)

	# Parent side

	def test_parent_of_own_ward(self):
		self.assertIn(self.student, get_parent_wards(PARENT))
		frappe.set_user(PARENT)
		self.assertEqual(require_parent_of(self.student), self.student)
		self.assertEqual(student_payment._require_parent_for_student(self.student), self.student)

	def test_parent_of_another_student_is_refused(self):
		frappe.set_user(PARENT)
		self.assertRaises(frappe.PermissionError, require_parent_of, self.other)
		self.assertRaises(frappe.PermissionError, require_parent_of, "")

	def test_guest_parent_is_refused(self):
		frappe.set_user("Guest")
		self.assertRaises(frappe.AuthenticationError, require_parent_of, self.student)
