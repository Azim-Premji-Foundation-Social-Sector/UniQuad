# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""API guard: website users keep the CLAT portal's Guest methods; staff-only admission methods stay closed."""

from types import SimpleNamespace

import frappe
from frappe.tests import IntegrationTestCase

from slcm.security.api_guard import guard

WEBSITE_USER = "_test_api_guard_website@example.com"


class TestAPIGuard(IntegrationTestCase):
	def setUp(self):
		if not frappe.db.exists("User", WEBSITE_USER):
			frappe.get_doc(
				{"doctype": "User", "email": WEBSITE_USER, "first_name": "Guard", "user_type": "Website User"}
			).insert(ignore_permissions=True)  # test fixture
		frappe.db.set_value("User", WEBSITE_USER, "user_type", "Website User")
		frappe.clear_cache(user=WEBSITE_USER)
		self._request = getattr(frappe.local, "request", None)
		self._cmd = frappe.form_dict.get("cmd")

	def tearDown(self):
		frappe.local.request = self._request
		frappe.form_dict.cmd = self._cmd
		frappe.set_user("Administrator")

	def _call(self, method, user=WEBSITE_USER):
		frappe.set_user(user)
		frappe.local.request = SimpleNamespace(path=f"/api/method/{method}", method="GET")
		frappe.form_dict.cmd = method
		guard()

	def test_website_user_keeps_clat_portal_guest_methods(self):
		# regression: a browser logged in as an applicant got "Not permitted" on the CLAT login page
		for method in (
			"slcm.admission.clat.portal.list_public_documents",
			"slcm.admission.clat.portal.check_admit_card",
			"slcm.admission.clat.portal.request_first_login_link",
		):
			self._call(method)  # no PermissionError

	def test_staff_only_admission_methods_stay_closed(self):
		with self.assertRaises(frappe.PermissionError):
			self._call("slcm.admission.clat.office.bulk_update")
		# a name under the portal prefix that is not a Guest method is still blocked
		with self.assertRaises(frappe.PermissionError):
			self._call("slcm.admission.clat.portal.frappe")
		with self.assertRaises(frappe.PermissionError):
			self._call("slcm.admission.clat.portal.no_such_method")
