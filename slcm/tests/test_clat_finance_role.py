# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT Finance: the role, its access, where it lands after sign-in and the way from the desk to the office.

bench --site slcm.local run-tests --module slcm.tests.test_clat_finance_role
"""

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.boot import get_module_sidebars
from frappe.tests import IntegrationTestCase

from slcm.admission.clat.desk_tile import SIDEBAR, TILE, add_office_entry, can_open_office
from slcm.admission.clat.permissions import CLAT_FINANCE_ROLE, VERIFIER_ROLE, is_verifier_scoped
from slcm.permissions import has_slcm_app_permission
from slcm.utils.login_page import staff_home
from slcm.www import clat_office

FINO = "slcm_FINO Officer"
CLAT_DOCTYPES = ("CLAT Admission Candidate", "CLAT Admission Round", "CLAT Offline Payment", "CLAT Programme")
CLAT_REPORTS = (
	"CLAT Fee Collection",
	"CLAT Fee Components",
	"CLAT Offline Payments",
	"CLAT Outstanding Fee",
	"CLAT Interview Schedule",
)


def make_user(email, roles):
	if frappe.db.exists("User", email):
		frappe.delete_doc("User", email, ignore_permissions=True, force=True)
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "Test",
			"send_welcome_email": 0,
			"user_type": "System User",
			"roles": [{"role": r} for r in roles],
		}
	)
	user.insert(ignore_permissions=True)
	return email


def perm_rows(doctype, role):
	keep = ("permlevel", "if_owner", "read", "write", "create", "delete", "submit", "cancel", "amend")
	keep += ("report", "export", "import", "print", "email", "share", "select")
	return sorted(
		tuple(int(p.get(k) or 0) for k in keep)
		for p in frappe.get_meta(doctype).permissions
		if p.role == role
	)


class TestCLATFinanceRole(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_role_ships_with_clat_office_home_page(self):
		role = frappe.get_doc("Role", CLAT_FINANCE_ROLE)
		self.assertEqual(role.home_page, "/clat-office")
		self.assertTrue(role.desk_access)
		self.assertFalse(role.disabled)

	def test_access_matches_slcm_fino_officer(self):
		"""CLAT Finance does the CLAT part of slcm_FINO Officer's job: the same DocPerms on the CLAT
		DocTypes and the same CLAT reports and dashboard, nothing more."""
		for doctype in CLAT_DOCTYPES:
			self.assertTrue(perm_rows(doctype, CLAT_FINANCE_ROLE), doctype)
			self.assertEqual(perm_rows(doctype, CLAT_FINANCE_ROLE), perm_rows(doctype, FINO), doctype)
		for report in CLAT_REPORTS:
			roles = {r.role for r in frappe.get_doc("Report", report).roles}
			self.assertIn(CLAT_FINANCE_ROLE, roles, report)
		page_roles = {r.role for r in frappe.get_doc("Page", "clat-admission-dashboard").roles}
		self.assertIn(CLAT_FINANCE_ROLE, page_roles)

	def test_real_user_access(self):
		user = make_user("clat-finance-test@example.com", [CLAT_FINANCE_ROLE])
		frappe.set_user(user)
		self.assertTrue(frappe.has_permission("CLAT Admission Candidate", "read"))
		self.assertTrue(frappe.has_permission("CLAT Offline Payment", "write"))
		self.assertFalse(frappe.has_permission("CLAT Admission Round", "write"))
		self.assertFalse(frappe.has_permission("CLAT Admission Candidate", "create"))
		self.assertFalse(frappe.has_permission("CLAT Admission Settings", "read"))
		frappe.set_user("Administrator")
		# an office role: holding CLAT Document Verifier as well does not narrow them to assigned candidates
		self.assertFalse(is_verifier_scoped(user))
		frappe.get_doc("User", user).add_roles(VERIFIER_ROLE)
		self.assertFalse(is_verifier_scoped(user))

	def test_landing_follows_role_home_page(self):
		only = make_user("clat-finance-only@example.com", [CLAT_FINANCE_ROLE])
		self.assertEqual(staff_home(only), "/clat-office")
		# with a CLAT role fixed in code it is still CLAT-only work
		both = make_user("clat-finance-verifier@example.com", [CLAT_FINANCE_ROLE, VERIFIER_ROLE])
		self.assertEqual(staff_home(both), "/clat-office")
		# with other desk work (all fees): the desk; the office opens from the CLAT Admission sidebar
		mixed = make_user("clat-finance-mixed@example.com", [CLAT_FINANCE_ROLE, FINO])
		self.assertEqual(staff_home(mixed), "/desk")
		self.assertEqual(staff_home(make_user("fino-only@example.com", [FINO])), "/desk")

	def test_landing_needs_the_role_home_page(self):
		"""Clearing CLAT Finance's Home Page sends its users to the desk: the rule reads the Role."""
		only = make_user("clat-finance-nohome@example.com", [CLAT_FINANCE_ROLE])
		home = frappe.db.get_value("Role", CLAT_FINANCE_ROLE, "home_page")
		self.addCleanup(frappe.db.set_value, "Role", CLAT_FINANCE_ROLE, "home_page", home)
		frappe.db.set_value("Role", CLAT_FINANCE_ROLE, "home_page", "")
		self.assertEqual(staff_home(only), "/desk")
		frappe.db.set_value("Role", CLAT_FINANCE_ROLE, "home_page", "clat-office/")
		self.assertEqual(staff_home(only), "/clat-office")


class TestCLATOfficeDeskEntry(IntegrationTestCase):
	"""The office opens from the CLAT Admission sidebar; the apps-screen tile is only for office
	users who cannot reach that sidebar."""

	def tearDown(self):
		frappe.set_user("Administrator")

	def boot_as(self, user, studio_apps=None):
		"""The real sidebars of `user`, then the boot hook (twice: it must not double anything)."""
		frappe.set_user(user)
		boot = frappe._dict(studio_apps=list(studio_apps or []), module_sidebars=get_module_sidebars())
		add_office_entry(boot)
		add_office_entry(boot)
		return boot

	def links(self, boot):
		items = (boot.module_sidebars.get(SIDEBAR) or {}).get("items", [])
		return [i for i in items if i.get("url") == "/clat-office"]

	def tiles(self, boot):
		return [a for a in boot.studio_apps if a.get("route") == TILE["route"]]

	def test_hook_is_registered(self):
		self.assertIn("slcm.admission.clat.desk_tile.add_office_entry", frappe.get_hooks("boot_session"))

	def test_slcm_users_get_the_sidebar_link_and_no_tile(self):
		user = make_user("clat-tile-mixed@example.com", [CLAT_FINANCE_ROLE, FINO])
		for who in (user, "Administrator"):
			boot = self.boot_as(who)
			self.assertEqual(len(self.links(boot)), 1, who)
			self.assertEqual(self.links(boot)[0]["label"], "Open CLAT Office")
			# the sidebar still opens on a desk page
			self.assertNotEqual(boot.module_sidebars[SIDEBAR]["items"][0].get("link_type"), "URL")
			self.assertEqual(self.tiles(boot), [], who)

	def test_no_link_or_tile_without_read_on_candidates(self):
		user = make_user("clat-tile-none@example.com", ["AAD Staff"])
		self.assertFalse(can_open_office(user))
		boot = self.boot_as(user)
		self.assertIn(SIDEBAR, boot.module_sidebars)  # sees the sidebar, not the office
		self.assertEqual(self.links(boot), [])
		self.assertEqual(self.tiles(boot), [])
		self.assertFalse(can_open_office("Guest"))

	def test_tile_kept_for_office_users_without_the_slcm_tile(self):
		user = make_user("clat-tile-manager@example.com", ["Admission Manager"])
		self.assertFalse(has_slcm_app_permission(user))
		other = {"name": "x", "app_title": "X", "route": "x", "favicon": None}
		boot = self.boot_as(user, [other])
		self.assertEqual([a["route"] for a in boot.studio_apps], ["x", "clat-office"])
		self.assertEqual(len(self.links(boot)), 1)

	def test_tile_kept_when_the_sidebar_is_not_visible(self):
		frappe.set_user(make_user("clat-tile-blocked@example.com", [CLAT_FINANCE_ROLE, FINO]))
		boot = frappe._dict(studio_apps=[], module_sidebars={})
		add_office_entry(boot)
		self.assertEqual(len(self.tiles(boot)), 1)


class TestCLATOfficeServedAtRoot(IntegrationTestCase):
	"""Frappe serves a role's Home Page at / (website path resolver), so CLAT Finance can reach the
	office page at /. It must leave for where sign-in would send them."""

	def tearDown(self):
		frappe.set_user("Administrator")

	def context_at(self, user, path):
		frappe.set_user(user)
		frappe.local.flags.redirect_location = None
		with patch.object(frappe, "request", SimpleNamespace(path=path, full_path=path)):
			return clat_office.get_context(frappe._dict())

	def test_root_redirects_to_where_sign_in_lands(self):
		only = make_user("clat-root-only@example.com", [CLAT_FINANCE_ROLE])
		with self.assertRaises(frappe.Redirect):
			self.context_at(only, "/")
		self.assertEqual(frappe.local.flags.redirect_location, "/clat-office")
		mixed = make_user("clat-root-mixed@example.com", [CLAT_FINANCE_ROLE, FINO])
		with self.assertRaises(frappe.Redirect):
			self.context_at(mixed, "/index")
		self.assertEqual(frappe.local.flags.redirect_location, "/desk")

	def test_office_routes_render(self):
		mixed = make_user("clat-root-office@example.com", [CLAT_FINANCE_ROLE, FINO])
		for path in ("/clat-office", "/clat-office/", "/clat-office/candidates"):
			with patch.object(clat_office, "get_entry_assets", return_value={}):
				context = self.context_at(mixed, path)
			self.assertTrue(context.allowed, path)
