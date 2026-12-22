# Copyright (c) 2026, TFSS and contributors
"""The SLCM tile on the /desk apps screen shows only to users with a real SLCM role grant."""

import frappe
from frappe.tests import IntegrationTestCase

from slcm.permissions import has_slcm_app_permission

ROLE_OTHER = "_Test SLCM Tile Other App"
ROLE_SLCM = "_Test SLCM Tile Grant"
USER = "slcm-tile-test@example.com"


def _ensure_role(name):
	if not frappe.db.exists("Role", name):
		frappe.get_doc({"doctype": "Role", "role_name": name, "desk_access": 1}).insert(
			ignore_permissions=True
		)


class TestSlcmAppPermission(IntegrationTestCase):
	def setUp(self):
		_ensure_role(ROLE_OTHER)
		_ensure_role(ROLE_SLCM)
		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{"doctype": "User", "email": USER, "first_name": "Tile", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		user = frappe.get_doc("User", USER)
		user.user_type = "System User"
		user.set("roles", [{"role": ROLE_OTHER}])
		user.save(ignore_permissions=True)
		frappe.clear_cache(user=USER)

	def test_all_role_read_on_slcm_masters_does_not_show_tile(self):
		# Gender is an SLCM master that the automatic "All" role can read.
		self.assertEqual(frappe.db.get_value("DocType", "Gender", "module"), "SLCM")
		self.assertFalse(has_slcm_app_permission(USER))

	def test_role_with_read_on_slcm_doctype_shows_tile(self):
		frappe.get_doc(
			{"doctype": "Custom DocPerm", "parent": "Venue Type", "role": ROLE_SLCM, "read": 1}
		).insert(ignore_permissions=True)
		frappe.get_doc("User", USER).add_roles(ROLE_SLCM)
		frappe.clear_cache()
		self.assertTrue(has_slcm_app_permission(USER))

	def test_administrator_and_website_user(self):
		self.assertTrue(has_slcm_app_permission("Administrator"))
		frappe.db.set_value("User", USER, "user_type", "Website User")
		frappe.clear_cache(user=USER)
		self.assertFalse(has_slcm_app_permission(USER))
