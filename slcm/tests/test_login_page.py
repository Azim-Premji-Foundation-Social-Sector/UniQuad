# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Sign-in rules of the unified /login page (slcm/utils/login_page.py, slcm/www/login.py).

Run:  bench --site <site> run-tests --module slcm.tests.test_login_page

Who an account is (staff / faculty / student / parent / nothing) is patched,
so no Faculty or Student Master records are needed and nothing is written.

Agreed rules (confirmed 2026-11-17):
  R1  Faculty/students may not use a password; on /login the page moves to the
      Faculty & Student tab. Staff who also hold such a record are exempt.
  R2  Signing in on a tab the account doesn't belong on (password or Google)
      is refused and the page moves to the account's own tab.
  R3  On /login, accounts with no staff/faculty/student/parent record are
      refused (applicants too).
  R4  Applicant login pages (NLSAT / PACE) keep password sign-in for
      applicants who have become students.
  R5  After signing in, users land on their own home; portal users only follow
      redirect-to inside their own portal.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import frappe

from slcm.utils import login_page as lp

NOBODY = {"staff": False, "faculty": False, "student": False, "parent": False}


def kinds(*names):
	return {**NOBODY, **{n: True for n in names}}


class FakeRequest:
	def __init__(self, referer=""):
		self.headers = {"Referer": referer} if referer else {}
		self.path = "/api/method/login"


class LoginRulesTestCase(unittest.TestCase):
	def setUp(self):
		self._saved = {
			"form_dict": frappe.local.form_dict,
			"response": getattr(frappe.local, "response", None),
			"request": getattr(frappe.local, "request", None),
		}
		frappe.local.form_dict = frappe._dict()
		frappe.local.response = frappe._dict()
		frappe.local.request = FakeRequest()
		patcher = patch.object(lp, "google_enabled", return_value=True)
		self.google_enabled = patcher.start()
		self.addCleanup(patcher.stop)
		pw_patcher = patch.object(lp, "password_login_enabled", return_value=False)
		self.password_login_enabled = pw_patcher.start()
		self.addCleanup(pw_patcher.stop)

	def tearDown(self):
		frappe.local.form_dict = self._saved["form_dict"]
		frappe.local.response = self._saved["response"]
		frappe.local.request = self._saved["request"]

	# helpers ---------------------------------------------------------------

	def password_sign_in(self, account, tab=None, referer=""):
		"""Run the on_login rule. Returns None (allowed) or (code, tab to show)."""
		frappe.local.form_dict = frappe._dict({lp.TAB_FIELD: tab} if tab else {})
		frappe.local.request = FakeRequest(referer)
		frappe.local.response = frappe._dict()
		with patch.object(lp, "get_account_kinds", return_value=account):
			try:
				lp.enforce_password_login_policy(SimpleNamespace(user="someone@example.com"))
			except lp.LoginNotAllowed:
				return frappe.local.response.get("login_code"), frappe.local.response.get("login_tab")
		return None


class TestPasswordSignInOnLoginPage(LoginRulesTestCase):
	"""Password sign-ins sent from /login (the page sends its tab)."""

	# --- right tab: allowed ---------------------------------------------------

	def test_staff_on_staff_tab_allowed(self):
		self.assertIsNone(self.password_sign_in(kinds("staff"), lp.TAB_STAFF))

	def test_parent_on_parent_tab_allowed(self):
		self.assertIsNone(self.password_sign_in(kinds("parent"), lp.TAB_PARENT))

	def test_staff_who_is_also_parent_is_allowed_only_on_staff_tab(self):
		self.assertIsNone(self.password_sign_in(kinds("staff", "parent"), lp.TAB_STAFF))
		self.assertEqual(
			self.password_sign_in(kinds("staff", "parent"), lp.TAB_PARENT),
			("wrong_tab_staff", lp.TAB_STAFF),
		)

	def test_staff_who_is_also_faculty_is_allowed_only_on_staff_tab(self):
		self.assertIsNone(self.password_sign_in(kinds("staff", "faculty"), lp.TAB_STAFF))
		self.assertEqual(
			self.password_sign_in(kinds("staff", "faculty"), lp.TAB_FACULTY_STUDENT),
			("wrong_tab_staff", lp.TAB_STAFF),
		)

	def test_extra_roles_non_system_user_refused_on_both_tabs(self):
		extra = {**NOBODY, "extra_roles": True}
		self.assertEqual(
			self.password_sign_in(extra, lp.TAB_FACULTY_STUDENT),
			("extra_roles", lp.TAB_STAFF),
		)
		self.assertEqual(
			self.password_sign_in(extra, lp.TAB_STAFF),
			("extra_roles_on_staff", lp.TAB_STAFF),
		)

	def test_administrator_refused_on_faculty_student_tab(self):
		frappe.local.form_dict = frappe._dict({lp.TAB_FIELD: lp.TAB_FACULTY_STUDENT})
		frappe.local.response = frappe._dict()
		with self.assertRaises(lp.LoginNotAllowed):
			lp.enforce_password_login_policy(SimpleNamespace(user="Administrator"))
		self.assertEqual(
			(frappe.local.response.get("login_code"), frappe.local.response.get("login_tab")),
			("wrong_tab_staff", lp.TAB_STAFF),
		)

	# --- R1: faculty / students must use Google --------------------------------

	def test_student_on_staff_tab_moves_to_faculty_student(self):
		self.assertEqual(
			self.password_sign_in(kinds("student"), lp.TAB_STAFF), ("use_google", lp.TAB_FACULTY_STUDENT)
		)

	def test_faculty_on_staff_tab_moves_to_faculty_student(self):
		self.assertEqual(
			self.password_sign_in(kinds("faculty"), lp.TAB_STAFF), ("use_google", lp.TAB_FACULTY_STUDENT)
		)

	def test_student_on_parent_tab_moves_to_faculty_student(self):
		self.assertEqual(
			self.password_sign_in(kinds("student"), lp.TAB_PARENT), ("use_google", lp.TAB_FACULTY_STUDENT)
		)

	def test_student_who_is_also_parent_still_must_use_google(self):
		self.assertEqual(
			self.password_sign_in(kinds("student", "parent"), lp.TAB_PARENT),
			("use_google", lp.TAB_FACULTY_STUDENT),
		)

	def test_student_with_google_switched_off_is_told_sign_in_is_disabled(self):
		self.google_enabled.return_value = False
		self.assertEqual(
			self.password_sign_in(kinds("student"), lp.TAB_STAFF), ("student_disabled", lp.TAB_FACULTY_STUDENT)
		)

	# --- Faculty / Student password login enabled per portal settings ----------

	def test_student_password_login_when_enabled_allowed_on_faculty_student_tab(self):
		self.password_login_enabled.side_effect = lambda g: g == "student"
		self.assertIsNone(self.password_sign_in(kinds("student"), lp.TAB_FACULTY_STUDENT))

	def test_student_password_login_when_enabled_refused_on_wrong_tab(self):
		self.password_login_enabled.side_effect = lambda g: g == "student"
		self.assertEqual(
			self.password_sign_in(kinds("student"), lp.TAB_STAFF),
			("wrong_tab_faculty-student", lp.TAB_FACULTY_STUDENT),
		)

	def test_student_password_login_blocked_when_only_faculty_enabled(self):
		self.password_login_enabled.side_effect = lambda g: g == "faculty"
		self.assertEqual(
			self.password_sign_in(kinds("student"), lp.TAB_FACULTY_STUDENT),
			("student_use_google", lp.TAB_FACULTY_STUDENT),
		)
		self.assertIsNone(self.password_sign_in(kinds("faculty"), lp.TAB_FACULTY_STUDENT))

	def test_faculty_password_login_blocked_when_only_student_enabled(self):
		self.password_login_enabled.side_effect = lambda g: g == "student"
		self.assertEqual(
			self.password_sign_in(kinds("faculty"), lp.TAB_FACULTY_STUDENT),
			("faculty_use_google", lp.TAB_FACULTY_STUDENT),
		)

	def test_no_account_on_faculty_student_tab_refused(self):
		self.password_login_enabled.return_value = True
		self.assertEqual(
			self.password_sign_in(NOBODY, lp.TAB_FACULTY_STUDENT),
			("no_account", lp.TAB_FACULTY_STUDENT),
		)

	# --- R2: wrong tab ----------------------------------------------------------

	def test_parent_on_staff_tab_moves_to_parent(self):
		self.assertEqual(
			self.password_sign_in(kinds("parent"), lp.TAB_STAFF), ("wrong_tab_parent", lp.TAB_PARENT)
		)

	def test_staff_on_parent_tab_moves_to_staff(self):
		self.assertEqual(
			self.password_sign_in(kinds("staff"), lp.TAB_PARENT), ("wrong_tab_staff", lp.TAB_STAFF)
		)

	# --- R3: no account -----------------------------------------------------------

	def test_no_account_on_staff_tab_refused(self):
		self.assertEqual(self.password_sign_in(NOBODY, lp.TAB_STAFF), ("no_account", lp.TAB_STAFF))

	def test_no_account_on_parent_tab_refused(self):
		self.assertEqual(self.password_sign_in(NOBODY, lp.TAB_PARENT), ("no_account", lp.TAB_PARENT))

	def test_unknown_tab_value_is_treated_as_no_tab(self):
		# A made-up slcm_tab is ignored: only the Google-only rule applies.
		self.assertIsNone(self.password_sign_in(NOBODY, "admin"))
		self.assertEqual(self.password_sign_in(kinds("student"), "admin"), ("use_google", lp.TAB_FACULTY_STUDENT))

	def test_refusal_message_is_readable(self):
		frappe.local.form_dict = frappe._dict({lp.TAB_FIELD: lp.TAB_STAFF})
		with patch.object(lp, "get_account_kinds", return_value=kinds("parent")):
			with self.assertRaises(lp.LoginNotAllowed) as ctx:
				lp.enforce_password_login_policy(SimpleNamespace(user="p@example.com"))
		self.assertIn("parent account", str(ctx.exception))


class TestPasswordSignInElsewhere(LoginRulesTestCase):
	"""Password sign-ins that don't come from /login (no tab sent)."""

	def test_applicant_login_page_lets_converted_student_in(self):
		for path in lp.ADMISSION_LOGIN_PATHS:
			with self.subTest(path=path):
				self.assertIsNone(
					self.password_sign_in(kinds("student"), referer=f"https://site.example{path}?redirect-to=/x")
				)

	def test_applicant_with_no_record_can_use_applicant_login(self):
		self.assertIsNone(self.password_sign_in(NOBODY, referer="https://site.example/nlsatadmissions/login"))

	def test_other_pages_still_enforce_google_only_for_students(self):
		self.assertEqual(
			self.password_sign_in(kinds("student"), referer="https://site.example/some-page"),
			("use_google", lp.TAB_FACULTY_STUDENT),
		)

	def test_admission_page_lookalike_path_is_not_exempt(self):
		self.assertEqual(
			self.password_sign_in(kinds("faculty"), referer="https://site.example/nlsatadmissions/login-help"),
			("use_google", lp.TAB_FACULTY_STUDENT),
		)

	def test_api_sign_in_without_tab_for_staff_and_parent_allowed(self):
		self.assertIsNone(self.password_sign_in(kinds("staff")))
		self.assertIsNone(self.password_sign_in(kinds("parent")))

	def test_administrator_and_google_requests_are_skipped(self):
		with patch.object(lp, "get_account_kinds", return_value=kinds("student")):
			lp.enforce_password_login_policy(SimpleNamespace(user="Administrator"))
			with patch.object(lp, "_is_google_request", return_value=True):
				lp.enforce_password_login_policy(SimpleNamespace(user="s@example.com"))


class TestTabMatching(unittest.TestCase):
	"""check_tab: used for both password and Google sign-ins (R2, R3)."""

	CASES = [
		# account,                       tab used,                  expected
		(kinds("staff"), lp.TAB_STAFF, None),
		(kinds("staff"), lp.TAB_FACULTY_STUDENT, ("wrong_tab_staff", lp.TAB_STAFF)),
		(kinds("staff"), lp.TAB_PARENT, ("wrong_tab_staff", lp.TAB_STAFF)),
		(kinds("faculty"), lp.TAB_FACULTY_STUDENT, None),
		(kinds("faculty"), lp.TAB_STAFF, ("wrong_tab_faculty-student", lp.TAB_FACULTY_STUDENT)),
		(kinds("student"), lp.TAB_STAFF, ("wrong_tab_faculty-student", lp.TAB_FACULTY_STUDENT)),
		(kinds("student"), lp.TAB_PARENT, ("wrong_tab_faculty-student", lp.TAB_FACULTY_STUDENT)),
		(kinds("parent"), lp.TAB_PARENT, None),
		(kinds("parent"), lp.TAB_STAFF, ("wrong_tab_parent", lp.TAB_PARENT)),
		(kinds("parent"), lp.TAB_FACULTY_STUDENT, ("wrong_tab_parent", lp.TAB_PARENT)),
		(kinds("staff", "faculty"), lp.TAB_STAFF, None),
		(kinds("staff", "faculty"), lp.TAB_FACULTY_STUDENT, ("wrong_tab_staff", lp.TAB_STAFF)),
		(kinds("staff", "faculty"), lp.TAB_PARENT, ("wrong_tab_staff", lp.TAB_STAFF)),
		({**NOBODY, "extra_roles": True}, lp.TAB_FACULTY_STUDENT, ("extra_roles", lp.TAB_STAFF)),
		({**NOBODY, "extra_roles": True}, lp.TAB_STAFF, ("extra_roles_on_staff", lp.TAB_STAFF)),
		(kinds("faculty", "parent"), lp.TAB_PARENT, None),
		(NOBODY, lp.TAB_STAFF, ("no_account", lp.TAB_STAFF)),
		(NOBODY, lp.TAB_FACULTY_STUDENT, ("no_account", lp.TAB_FACULTY_STUDENT)),
	]

	def test_matrix(self):
		for account, tab, expected in self.CASES:
			with self.subTest(account=[k for k, v in account.items() if v], tab=tab):
				self.assertEqual(lp.check_tab(account, tab), expected)

	def test_every_code_has_its_own_message(self):
		default = lp.get_error_message("anything-else")
		for code in (
			"wrong_tab_staff",
			"wrong_tab_faculty-student",
			"wrong_tab_parent",
			"extra_roles",
			"extra_roles_on_staff",
			"no_account",
			"use_google",
			"faculty_use_google",
			"student_use_google",
			"faculty_use_password",
			"student_use_password",
			"faculty_disabled",
			"student_disabled",
			"parent_disabled",
		):
			with self.subTest(code=code):
				self.assertNotEqual(lp.get_error_message(code), default)


class TestGoogleSignInTab(unittest.TestCase):
	"""After Google, /login checks the tab once per new session (R2, R3)."""

	SID = "test-sid-login-page"

	def setUp(self):
		self._session = frappe.local.session
		frappe.local.session = frappe._dict({"sid": self.SID, "user": "g@example.com", "data": frappe._dict()})
		self.key = lp.GOOGLE_TAB_CHECK_KEY + self.SID

	def tearDown(self):
		frappe.cache.delete_value(self.key)
		frappe.local.session = self._session

	def check(self, account, tab):
		with patch.object(lp, "get_account_kinds", return_value=account):
			return lp.check_google_sign_in_tab("g@example.com", tab)

	def test_student_via_google_on_staff_tab_is_sent_to_faculty_student(self):
		frappe.cache.set_value(self.key, 1)
		self.assertEqual(self.check(kinds("student"), lp.TAB_STAFF), ("wrong_tab_faculty-student", lp.TAB_FACULTY_STUDENT))

	def test_faculty_via_google_on_right_tab_is_fine(self):
		frappe.cache.set_value(self.key, 1)
		self.assertIsNone(self.check(kinds("faculty"), lp.TAB_FACULTY_STUDENT))

	def test_staff_via_google_on_faculty_tab_is_sent_to_staff(self):
		frappe.cache.set_value(self.key, 1)
		self.assertEqual(self.check(kinds("staff"), lp.TAB_FACULTY_STUDENT), ("wrong_tab_staff", lp.TAB_STAFF))

	def test_staff_faculty_via_google_on_faculty_tab_is_sent_to_staff(self):
		frappe.cache.set_value(self.key, 1)
		self.assertEqual(
			self.check(kinds("staff", "faculty"), lp.TAB_FACULTY_STUDENT),
			("wrong_tab_staff", lp.TAB_STAFF),
		)

	def test_checked_only_once(self):
		frappe.cache.set_value(self.key, 1)
		self.assertIsNotNone(self.check(kinds("student"), lp.TAB_STAFF))
		self.assertIsNone(self.check(kinds("student"), lp.TAB_STAFF))

	def test_not_a_fresh_google_session_is_not_checked(self):
		# e.g. a signed-in student opening /login?tab=staff later: just sent home.
		self.assertIsNone(self.check(kinds("student"), lp.TAB_STAFF))


class TestEnforceGoogleLogin(unittest.TestCase):
	"""When Google SSO is disabled, message reflects whether password login is enabled."""

	def _run_google_check(self, *, faculty=None, student=None, google_on=False, password_on=False):
		from slcm.utils.auth_routing import AuthRedirect

		def fake_get_single(doctype, field):
			if field == "enable_google_login":
				return 1 if google_on else 0
			if field == "enable_password_login":
				return 1 if password_on else 0
			return ""

		with (
			patch.object(lp, "_is_google_request", return_value=True),
			patch.object(lp, "is_staff", return_value=False),
			patch.object(lp, "get_faculty_for", return_value=faculty),
			patch.object(lp, "get_student_for", return_value=student),
			patch.object(lp.frappe.db, "get_single_value", side_effect=fake_get_single),
			patch.object(lp.frappe, "get_system_settings", return_value=0),
			patch.object(lp.frappe.local, "login_manager", SimpleNamespace(logout=lambda: None), create=True),
			patch.object(lp.frappe, "set_user"),
			patch.object(lp.frappe.db, "commit"),
			patch.object(lp.frappe, "log_error"),
		):
			with self.assertRaises(AuthRedirect) as ctx:
				lp.enforce_google_login(SimpleNamespace(user="u@example.com"))
			return ctx.exception.location

	def test_faculty_google_off_password_on_prompts_password(self):
		loc = self._run_google_check(faculty="FAC-1", google_on=False, password_on=True)
		self.assertIn("error=faculty_use_password", loc)

	def test_faculty_both_off_says_disabled(self):
		loc = self._run_google_check(faculty="FAC-1", google_on=False, password_on=False)
		self.assertIn("error=faculty_disabled", loc)

	def test_student_google_off_password_on_prompts_password(self):
		loc = self._run_google_check(student="STU-1", google_on=False, password_on=True)
		self.assertIn("error=student_use_password", loc)

	def test_student_both_off_says_disabled(self):
		loc = self._run_google_check(student="STU-1", google_on=False, password_on=False)
		self.assertIn("error=student_disabled", loc)


class TestLandingPage(unittest.TestCase):
	"""R5: where /login sends a signed-in user."""

	def land(self, account, tab, redirect_to=""):
		with patch.object(lp, "get_account_kinds", return_value=account):
			return lp.get_landing_page("u@example.com", tab, redirect_to)

	def test_homes(self):
		self.assertEqual(self.land(kinds("staff"), lp.TAB_STAFF), "/desk")
		self.assertEqual(self.land(kinds("faculty"), lp.TAB_FACULTY_STUDENT), "/faculty-portal")
		self.assertEqual(self.land(kinds("student"), lp.TAB_FACULTY_STUDENT), "/student-portal")
		self.assertEqual(self.land(kinds("parent"), lp.TAB_PARENT), "/parent-portal")
		self.assertIsNone(self.land(NOBODY, lp.TAB_STAFF))

	def test_staff_always_lands_on_desk(self):
		both = kinds("staff", "faculty")
		self.assertEqual(self.land(both, lp.TAB_STAFF), "/desk")
		self.assertEqual(self.land(both, lp.TAB_FACULTY_STUDENT), "/desk")
		self.assertEqual(self.land(kinds("staff", "parent"), lp.TAB_PARENT), "/desk")
		self.assertIsNone(self.land({**NOBODY, "extra_roles": True}, lp.TAB_FACULTY_STUDENT))

	def test_redirect_to_inside_own_portal_is_followed(self):
		self.assertEqual(
			self.land(kinds("student"), lp.TAB_FACULTY_STUDENT, "/student-portal/fees"), "/student-portal/fees"
		)

	def test_redirect_to_outside_own_portal_is_ignored(self):
		self.assertEqual(self.land(kinds("student"), lp.TAB_FACULTY_STUDENT, "/desk"), "/student-portal")
		self.assertEqual(self.land(kinds("student"), lp.TAB_FACULTY_STUDENT, "/faculty-portal"), "/student-portal")
		self.assertEqual(self.land(kinds("parent"), lp.TAB_PARENT, "/student-portal-evil"), "/parent-portal")

	def test_staff_follow_redirect_to(self):
		self.assertEqual(self.land(kinds("staff"), lp.TAB_STAFF, "/desk/student-master"), "/desk/student-master")

	def test_staff_portal_redirect_needs_portal_access(self):
		"""A staff account signing in from a portal link (the Parent sign-in's
		redirect-to=/parent-portal/) lands on the desk unless it may open that portal, instead of
		being sent to the portal guard's "does not have access" error."""
		staff = kinds("staff")
		with patch.object(lp, "has_portal_access", return_value=False) as access:
			self.assertEqual(self.land(staff, lp.TAB_STAFF, "/parent-portal/"), "/desk")
			access.assert_called_with("parent", "u@example.com")
			self.assertEqual(self.land(staff, lp.TAB_STAFF, "/student-portal/fees?x=1"), "/desk")
			self.assertEqual(self.land(staff, lp.TAB_PARENT, "/faculty-portal"), "/desk")
			# not portal pages: followed as before
			self.assertEqual(self.land(staff, lp.TAB_STAFF, "/clat-office"), "/clat-office")
			self.assertEqual(self.land(staff, lp.TAB_STAFF, "/parent-portal-sw.js"), "/parent-portal-sw.js")
		with patch.object(lp, "has_portal_access", return_value=True):
			# a staff account given the portal's role (Roles & Permissions > Portals) still gets there
			self.assertEqual(self.land(staff, lp.TAB_STAFF, "/parent-portal/"), "/parent-portal/")

	def land_staff(self, roles, redirect_to="", can_read_clat=True):
		with (
			patch.object(lp, "_explicit_roles", return_value=set(roles)),
			patch.object(lp.frappe, "has_permission", return_value=can_read_clat),
		):
			return self.land(kinds("staff"), lp.TAB_STAFF, redirect_to)

	def test_clat_only_staff_land_on_clat_office(self):
		"""A Document Verifier (or Correction Reviewer, CLAT Admin) signing in opens the CLAT office app,
		not the desk's app tiles; Desk User / Helpdesk roles added by themselves do not count."""
		self.assertEqual(self.land_staff({"CLAT Document Verifier", "Desk User"}), "/clat-office")
		self.assertEqual(self.land_staff({"CLAT Correction Reviewer", "Desk User"}), "/clat-office")
		self.assertEqual(self.land_staff({"CLAT Admin", "Desk User", "Agent"}), "/clat-office")
		self.assertEqual(
			self.land_staff({"CLAT Document Verifier", "CLAT Correction Reviewer", "Desk User", "HD Customer"}),
			"/clat-office",
		)
		# a link they followed to sign in still wins; a portal link they cannot open does not
		self.assertEqual(self.land_staff({"CLAT Document Verifier"}, "/desk/todo"), "/desk/todo")
		with patch.object(lp, "has_portal_access", return_value=False):
			self.assertEqual(self.land_staff({"CLAT Document Verifier"}, "/parent-portal/"), "/clat-office")

	def test_other_staff_keep_the_desk(self):
		self.assertEqual(self.land_staff({"CLAT Document Verifier", "AAD Staff", "Desk User"}), "/desk")
		self.assertEqual(self.land_staff({"Admission Admin", "CLAT Admin", "Desk User"}), "/desk")
		self.assertEqual(self.land_staff({"slcm_FINO Officer", "Desk User"}), "/desk")
		self.assertEqual(self.land_staff({"AAD", "Desk User"}), "/desk")
		self.assertEqual(self.land_staff({"Desk User"}), "/desk")
		# CLAT role but no read on the candidates (e.g. a permission taken away): the desk
		self.assertEqual(self.land_staff({"CLAT Document Verifier"}, can_read_clat=False), "/desk")
		self.assertEqual(lp.staff_home("Administrator"), "/desk")

	def land_with_role_homes(self, roles, homes, redirect_to=""):
		"""Like land_staff, with each Role's Home Page from `homes` (role -> Home Page)."""
		rows = [frappe._dict(name=r, home_page=h) for r, h in homes.items()]
		with patch.object(lp.frappe, "get_all", return_value=rows) as get_all:
			landing = self.land_staff(roles, redirect_to)
		return landing, get_all

	def test_role_home_page_adds_clat_office_roles(self):
		"""A role is a CLAT office role when it is one of the three fixed in code or its Role → Home Page
		is /clat-office (CLAT Finance, or any role added later), however the route is written."""
		for home in ("/clat-office", "clat-office", "/clat-office/", " /clat-office?x=1 "):
			landing, _ = self.land_with_role_homes({"CLAT Hostel Desk", "Desk User"}, {"CLAT Hostel Desk": home})
			self.assertEqual(landing, "/clat-office", home)
		landing, _ = self.land_with_role_homes(
			{"CLAT Finance", "CLAT Document Verifier", "Desk User"}, {"CLAT Finance": "/clat-office"}
		)
		self.assertEqual(landing, "/clat-office")
		# a link they followed to sign in still wins
		landing, _ = self.land_with_role_homes({"CLAT Finance"}, {"CLAT Finance": "/clat-office"}, "/desk/todo")
		self.assertEqual(landing, "/desk/todo")

	def test_role_home_page_elsewhere_keeps_the_desk(self):
		cases = [
			# other desk work beside it (all fees): the desk, which has the CLAT Office tile
			({"CLAT Finance", "slcm_FINO Officer"}, {"CLAT Finance": "/clat-office", "slcm_FINO Officer": None}),
			# no Home Page, or one that is not the CLAT office
			({"CLAT Finance"}, {"CLAT Finance": None}),
			({"CLAT Finance"}, {"CLAT Finance": ""}),
			({"HD Customer Manager"}, {"HD Customer Manager": "/helpdesk"}),
			({"Clat Office Fan"}, {"Clat Office Fan": "/clat-office-old"}),
		]
		for roles, homes in cases:
			landing, _ = self.land_with_role_homes(roles | {"Desk User"}, homes)
			self.assertEqual(landing, "/desk", roles)

	def test_fixed_clat_roles_need_no_role_lookup(self):
		_, get_all = self.land_with_role_homes({"CLAT Document Verifier", "CLAT Admin", "Desk User"}, {})
		get_all.assert_not_called()

	def test_redirect_to_login_or_offsite_is_ignored(self):
		self.assertEqual(self.land(kinds("staff"), lp.TAB_STAFF, "/login?tab=parent"), "/desk")
		self.assertEqual(self.land(kinds("staff"), lp.TAB_STAFF, "https://evil.example/x"), "/desk")


class TestAccountKindsClassification(unittest.TestCase):
	"""Strict role + user_type rules in get_account_kinds."""

	def _classify(self, *, user_type="Website User", roles=(), faculty=None, student=None, wards=()):
		with (
			patch.object(lp.frappe.db, "get_value", return_value=user_type),
			patch.object(lp.frappe, "get_roles", return_value=["All", "Guest", *roles]),
			patch.object(lp, "get_faculty_for", return_value=faculty),
			patch.object(lp, "get_student_for", return_value=student),
			patch("slcm.slcm.utils.parent_portal.get_parent_wards", return_value=list(wards)),
		):
			return lp.get_account_kinds("u@example.com")

	def test_system_user_even_with_faculty_role_is_strictly_staff(self):
		out = self._classify(user_type="System User", roles=("slcm_Faculty",), faculty="FAC-1")
		self.assertEqual(out, {"staff": True, "faculty": False, "student": False, "parent": False, "extra_roles": False})

	def test_website_user_with_only_slcm_faculty_role_is_faculty(self):
		out = self._classify(user_type="Website User", roles=("slcm_Faculty",))
		self.assertEqual(out, {"staff": False, "faculty": True, "student": False, "parent": False, "extra_roles": False})

	def test_website_user_with_only_slcm_student_role_is_student(self):
		out = self._classify(user_type="Website User", roles=("slcm_Student",))
		self.assertEqual(out, {"staff": False, "faculty": False, "student": True, "parent": False, "extra_roles": False})

	def test_website_user_with_extra_or_mixed_roles_is_extra_roles(self):
		mixed = self._classify(user_type="Website User", roles=("slcm_Faculty", "slcm_Student"))
		self.assertTrue(mixed["extra_roles"])
		self.assertFalse(mixed["faculty"] or mixed["student"] or mixed["staff"])

		extra = self._classify(user_type="Website User", roles=("slcm_Faculty", "Instructor"))
		self.assertTrue(extra["extra_roles"])
		self.assertFalse(extra["faculty"])

	def test_website_user_with_only_applicant_role_is_nobody(self):
		out = self._classify(user_type="Website User", roles=("Applicant",))
		self.assertEqual(out, {"staff": False, "faculty": False, "student": False, "parent": False, "extra_roles": False})
