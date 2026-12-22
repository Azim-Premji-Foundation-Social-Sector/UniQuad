# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT Finance: the role, its access, where it lands after sign-in and the CLAT Office desk tile.

bench --site slcm.local run-tests --module slcm.tests.test_clat_finance_role
"""

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.clat.desk_tile import TILE, add_desk_tile, can_open_office
from slcm.admission.clat.permissions import CLAT_FINANCE_ROLE, VERIFIER_ROLE, is_verifier_scoped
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
		# with other desk work (all fees): the desk, where the CLAT Office tile is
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


class TestCLATOfficeDeskTile(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def boot_as(self, user, studio_apps=None):
		frappe.set_user(user)
		boot = frappe._dict(studio_apps=list(studio_apps or []))
		add_desk_tile(boot)
		return [a for a in boot.studio_apps if a.get("route") == TILE["route"]]

	def test_tile_for_users_who_may_open_the_office(self):
		tiles = self.boot_as(make_user("clat-tile-mixed@example.com", [CLAT_FINANCE_ROLE, FINO]))
		self.assertEqual(len(tiles), 1)
		self.assertEqual(tiles[0]["app_title"], "CLAT Office")
		self.assertTrue(tiles[0]["favicon"].endswith("clat_office.svg"))

	def test_no_tile_without_read_on_candidates(self):
		user = make_user("clat-tile-none@example.com", ["Desk User"])
		self.assertFalse(can_open_office(user))
		self.assertEqual(self.boot_as(user), [])
		self.assertFalse(can_open_office("Guest"))

	def test_existing_studio_apps_kept_and_tile_not_doubled(self):
		user = make_user("clat-tile-dup@example.com", [CLAT_FINANCE_ROLE])
		other = {"name": "x", "app_title": "X", "route": "x", "favicon": None}
		frappe.set_user(user)
		boot = frappe._dict(studio_apps=[other])
		add_desk_tile(boot)
		add_desk_tile(boot)
		self.assertEqual([a["route"] for a in boot.studio_apps], ["x", "clat-office"])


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
