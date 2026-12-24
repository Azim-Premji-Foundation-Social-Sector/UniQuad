# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""The two NLSAT portals side by side: Indian Nationals (/nlsatadmissions) and
International (/nlsat-international). Every case runs for both portals, so the
International portal is held to the same rules as the Domestic one.

Run:  bench --site <site> run-tests --module slcm.tests.test_nlsat_portals

Covers:
  * Login & register: portal of a path, login on the own / other portal, first
    login saves the portal, desk users, sign-up portal, each domain keeps to its
    own portal (Site Domain Settings).
  * Programme pages: the home page lists only the portal's programmes, the
    programme detail page, "Applied" state per portal, a candidate opening the
    other portal's pages is sent to their own.
  * Application form: draft saved on the own portal, other type refused,
    programme scope, nationality, another candidate's application, locked
    after submission.
  * Dashboard & My Applications: only the candidate's own applications, another
    candidate's application, an application moved to another candidate.

Pages are rendered in this process (frappe.website.serve.get_response), so they
see the test data. Save Draft and some pages commit, so frappe.db.commit is a
no-op for the whole class; each test is rolled back to a savepoint, and the
class fixtures are rolled back at the end.
"""

import importlib.util
import json
import os
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from urllib.parse import parse_qsl

import frappe
from frappe.auth import CookieManager
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, set_request, today
from frappe.website.serve import get_response

from slcm.admission.utils import nlsat_portal as portal
from slcm.admission.utils.nlsat_portal import DOMESTIC, INTERNATIONAL, PORTAL_BASES
from slcm.admission.web_form.applicant_form.applicant_form import save_applicant_draft
from slcm.security.access import owns_applicant
from slcm.utils import domain_routing

PASSWORD = "Zz@portal-test-2026!"
SAVEPOINT = "zz_nlsat_portal_test"
OTHER = {DOMESTIC: INTERNATIONAL, INTERNATIONAL: DOMESTIC}
FOREIGN = {DOMESTIC: "No", INTERNATIONAL: "Yes"}
NATIONALITY = {DOMESTIC: "India", INTERNATIONAL: "Australia"}
WWW = os.path.join(os.path.dirname(os.path.dirname(__file__)), "www")

# Programmes made for the tests: open to one portal, or to both
PROGRAMMES = {
	DOMESTIC: ("ZZ Portal Test Domestic", "zz-portal-test-domestic", "Domestic"),
	INTERNATIONAL: ("ZZ Portal Test International", "zz-portal-test-international", "International"),
	"Both": ("ZZ Portal Test Both", "zz-portal-test-both", "Domestic & International"),
}
DOMAINS = {DOMESTIC: "nlsatadmissions.example.com", INTERNATIONAL: "internationaladmissions.example.com"}


class TestNlsatPortals(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Save Draft and some pages (view_application → application fee details)
		# commit; nothing made here may reach the database, so commit is a no-op
		# until the class is rolled back.
		patch.object(frappe.db, "commit").start()
		cls.addClassCleanup(patch.stopall)
		cls.cycle = _active_cycle()
		for title, slug, open_for in PROGRAMMES.values():
			_programme(title, slug)
			_cycle_programme(cls.cycle, title, open_for)
		cls.users = {
			DOMESTIC: _candidate("zz.portal.dom@example.com", DOMESTIC),
			INTERNATIONAL: _candidate("zz.portal.intl@example.com", INTERNATIONAL),
		}
		cls.second = {
			DOMESTIC: _candidate("zz.portal.dom2@example.com", DOMESTIC),
			INTERNATIONAL: _candidate("zz.portal.intl2@example.com", INTERNATIONAL),
		}
		cls.no_portal = _candidate("zz.portal.none@example.com", None)

	def setUp(self):
		frappe.set_user("Administrator")
		# Each test starts from the class fixtures: what a test saves is undone after it
		frappe.db.savepoint(SAVEPOINT)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point=SAVEPOINT)
		frappe.local.flags.redirect_location = None

	# ── helpers ──────────────────────────────────────────────────────────

	def apply(self, user, portal_type, programme=None, **extra):
		"""The portal's Save Draft, as the candidate. Returns its result."""
		title = PROGRAMMES[programme or portal_type][0]
		data = {
			"candidate_name": "ZZ " + user.split("@")[0],
			"admission_cycle": self.cycle,
			"program": title,
			"foriegn_national": FOREIGN[portal_type],
			"nationality": NATIONALITY[portal_type],
			**extra,
		}
		with as_user(user):
			return save_applicant_draft(json.dumps(data))

	def applied(self, user, portal_type, programme=None, **extra):
		result = self.apply(user, portal_type, programme, **extra)
		self.assertEqual(result.get("status"), "success", result.get("message"))
		return result["name"]

	def visible(self, user):
		"""Applications the dashboard / My Applications find for the user (owner or email)."""
		names = set(frappe.get_all("Applicant", {"owner": user}, pluck="name"))
		return names | set(frappe.get_all("Applicant", {"email": user}, pluck="name"))

	# ── Login & register ─────────────────────────────────────────────────

	def test_portal_from_path(self):
		for portal_type, base in PORTAL_BASES.items():
			with self.subTest(portal_type):
				self.assertEqual(portal.get_portal_type_from_path(base), portal_type)
				self.assertEqual(portal.get_portal_type_from_path(base + "/login"), portal_type)
				self.assertEqual(portal.get_portal_type_from_path(base + "/some-programme?x=1"), portal_type)
		# The application form is shared by both portals
		self.assertIsNone(portal.get_portal_type_from_path("/nlsatadmissions/application-form"))
		self.assertIsNone(portal.get_portal_type_from_path("/nlsat/dashboard"))

	def test_login_only_on_own_portal(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				self.assertIsNone(login(user, portal_type))
				error = login(user, OTHER[portal_type])
				self.assertIsInstance(error, portal.WrongPortalLogin)
				self.assertEqual(str(error), portal.WRONG_PORTAL_MESSAGES[portal_type])

	def test_first_login_saves_portal(self):
		for portal_type in (DOMESTIC, INTERNATIONAL):
			with self.subTest(portal_type):
				frappe.db.set_value("User", self.no_portal, "nlsat_portal", None)
				self.assertIsNone(login(self.no_portal, portal_type))
				self.assertEqual(portal.get_user_signup_portal(self.no_portal), portal_type)
				# …and from then on only that portal
				self.assertIsInstance(login(self.no_portal, OTHER[portal_type]), portal.WrongPortalLogin)

	def test_desk_user_refused_on_portal_login(self):
		user = _desk_user("zz.portal.staff@example.com")
		for portal_type in (DOMESTIC, INTERNATIONAL):
			with self.subTest(portal_type):
				self.assertIsInstance(login(user, portal_type), portal.WrongPortalLogin)

	def test_signup_portal_from_request(self):
		for portal_type, base in PORTAL_BASES.items():
			with self.subTest(portal_type):
				set_request(method="POST", path="/api/method/slcm.api.user.custom_sign_up")
				self.assertEqual(portal.get_request_portal_type(portal_type), portal_type)
				self.assertEqual(portal.get_request_portal_type(None, base + "/login"), portal_type)
				set_request(
					method="POST",
					path="/api/method/slcm.api.user.custom_sign_up",
					headers={"Referer": f"https://example.com{base}/login"},
				)
				self.assertEqual(portal.get_request_portal_type(None, None), portal_type)

	def test_login_pages_open_for_guests(self):
		for portal_type, base in PORTAL_BASES.items():
			with self.subTest(portal_type):
				status, _location, body = render(base + "/login")
				self.assertEqual(status, 200)
				self.assertIn("slcm_portal", body)

	def test_each_domain_keeps_to_its_portal(self):
		config = {
			"enabled": 1,
			"ready": 1,
			"known": list(DOMAINS.values()),
			"active": list(DOMAINS.values()),
			"redirects": {DOMAINS[p]: PORTAL_BASES[p] for p in DOMAINS},
		}
		for portal_type, domain in DOMAINS.items():
			own, other = PORTAL_BASES[portal_type], PORTAL_BASES[OTHER[portal_type]]
			cases = {
				"/": own,
				other: own,
				other + "/login": own + "/login",
				other + "/zz-portal-test-both": own + "/zz-portal-test-both",
				own: None,
				own + "/login": None,
				"/nlsatadmissions/application-form/new": None,  # shared by both portals
				"/nlsat/dashboard": None,
			}
			for path, expected in cases.items():
				with self.subTest(portal_type, path=path):
					self.assertEqual(domain_redirect(domain, path, config), expected)
		# Another domain (the desk) is left alone
		self.assertIsNone(domain_redirect("app.example.com", "/nlsat-international", config))

	# ── Programme pages ──────────────────────────────────────────────────

	def test_home_lists_only_the_portals_programmes(self):
		for portal_type in (DOMESTIC, INTERNATIONAL):
			with self.subTest(portal_type):
				listed = {p.get("program") for p in page_context(portal_type, "index").programs}
				self.assertIn(PROGRAMMES[portal_type][0], listed)
				self.assertIn(PROGRAMMES["Both"][0], listed)
				self.assertNotIn(PROGRAMMES[OTHER[portal_type]][0], listed)

	def test_home_and_programme_pages_render(self):
		for portal_type, base in PORTAL_BASES.items():
			with self.subTest(portal_type):
				status, _location, body = render(base)
				self.assertEqual(status, 200)
				self.assertIn(PROGRAMMES[portal_type][0], body)
				status, _location, body = render(f"{base}/{PROGRAMMES[portal_type][1]}")
				self.assertEqual(status, 200)
				self.assertIn(PROGRAMMES[portal_type][0], body)

	def test_candidate_is_kept_on_own_portal_pages(self):
		for portal_type, user in self.users.items():
			own, other = PORTAL_BASES[portal_type], PORTAL_BASES[OTHER[portal_type]]
			for path, expected in {
				other: own,
				other + "/login": own + "/login",
				f"{other}/{PROGRAMMES['Both'][1]}": f"{own}/{PROGRAMMES['Both'][1]}",
			}.items():
				with self.subTest(portal_type, path=path):
					status, location, _body = render(path, user)
					self.assertIn(status, (301, 302))
					self.assertEqual(location, expected)
			with self.subTest(portal_type, path=own):
				self.assertEqual(render(own, user)[0], 200)

	def test_applied_programme_shown_on_its_portal_only(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				name = self.applied(user, portal_type, "Both")
				by_type = page_context(portal_type, "index", user).user_app_map_by_type
				self.assertEqual(by_type[portal_type][PROGRAMMES["Both"][0]]["app_name"], name)
				self.assertNotIn(PROGRAMMES["Both"][0], by_type[OTHER[portal_type]])

	# ── Application form ─────────────────────────────────────────────────

	def test_draft_saved_on_own_portal(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				name = self.applied(user, portal_type)
				row = frappe.db.get_value(
					"Applicant",
					name,
					["email", "owner", "status", "foriegn_national", "nationality", "program"],
					as_dict=True,
				)
				self.assertEqual((row.email, row.owner, row.status), (user, user, "Draft"))
				self.assertEqual(row.foriegn_national, FOREIGN[portal_type])
				self.assertEqual(row.nationality, NATIONALITY[portal_type])
				self.assertEqual(row.program, PROGRAMMES[portal_type][0])
				self.assertTrue(owns_applicant(name, user))

	def test_other_applicant_type_refused(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				result = self.apply(user, OTHER[portal_type], "Both")
				self.assertEqual(result.get("status"), "error")
				self.assertEqual(result.get("reason"), "portal")
				# and the same rule when the Applicant is saved any other way
				self.assertIn(
					"registered on the",
					portal.get_portal_applicant_type_error(FOREIGN[OTHER[portal_type]], user),
				)
				self.assertIsNone(portal.get_portal_applicant_type_error(FOREIGN[portal_type], user))

	def test_programme_scope(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				self.applied(user, portal_type, portal_type)
				self.applied(user, portal_type, "Both")
				result = self.apply(user, portal_type, OTHER[portal_type])
				self.assertEqual(result.get("status"), "error")
				self.assertIn("exclusively open", result.get("message"))

	def test_nationality_rules(self):
		# A draft may hold International + India; saving the Applicant refuses it
		# (and the portal's final submission step does the same)
		name = self.applied(self.users[INTERNATIONAL], INTERNATIONAL, nationality="India")
		doc = frappe.get_doc("Applicant", name)
		doc.nationality = "India"
		with self.assertRaisesRegex(frappe.ValidationError, "Nationality cannot be India"):
			doc._validate_nationality_matches_foreign_national()
		# An Indian National may leave Nationality blank: India is filled in
		name = self.applied(self.users[DOMESTIC], DOMESTIC, nationality="")
		doc = frappe.get_doc("Applicant", name)
		doc.nationality = ""
		doc._validate_nationality_matches_foreign_national()
		self.assertEqual(doc.nationality, "India")

	def test_cannot_edit_another_candidates_application(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				name = self.applied(user, portal_type)
				result = self.apply(self.second[portal_type], portal_type, name=name)
				self.assertEqual(result.get("status"), "error")
				self.assertFalse(owns_applicant(name, self.second[portal_type]))

	def test_submitted_application_locked(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				name = self.applied(user, portal_type)
				frappe.db.set_value("Applicant", name, "status", "Submitted")
				result = self.apply(user, portal_type, name=name, candidate_name="ZZ Changed")
				self.assertEqual(result.get("status"), "error")
				self.assertNotEqual(frappe.db.get_value("Applicant", name, "candidate_name"), "ZZ Changed")

	# ── Dashboard & My Applications ──────────────────────────────────────

	def test_dashboard_and_my_applications_show_own_only(self):
		names = {p: self.applied(u, p) for p, u in self.users.items()}
		for portal_type, user in self.users.items():
			for path in ("/nlsat/dashboard", "/nlsat/my-applications"):
				with self.subTest(portal_type, path=path):
					status, _location, body = render(path, user)
					self.assertEqual(status, 200)
					self.assertIn(names[portal_type], body)
					self.assertNotIn(names[OTHER[portal_type]], body)

	def test_view_application(self):
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				name = self.applied(user, portal_type)
				status, _location, body = render(f"/nlsat/view_application?name={name}", user)
				self.assertEqual(status, 200)
				self.assertIn(name, body)
				# Another candidate is sent back to their own list
				status, location, _body = render(
					f"/nlsat/view_application?name={name}", self.second[portal_type]
				)
				self.assertIn(status, (301, 302))
				self.assertEqual(location, "/nlsat/my-applications")

	def test_application_moved_to_another_candidate(self):
		"""Staff change the Portal on the User and the Email on the Applicant: the
		application goes to the other candidate, who alone sees it; the first
		candidate can apply on their new portal."""
		for portal_type, user in self.users.items():
			with self.subTest(portal_type):
				receiver = self.second[portal_type]
				name = self.applied(user, portal_type, "Both")
				frappe.db.set_value("User", user, "nlsat_portal", OTHER[portal_type])
				doc = frappe.get_doc("Applicant", name)
				doc.email = receiver
				doc.flags.ignore_mandatory = True
				doc.save()

				row = frappe.db.get_value("Applicant", name, ["email", "owner", "user_id"], as_dict=True)
				self.assertEqual((row.email, row.owner, row.user_id), (receiver, receiver, receiver))
				self.assertNotIn(name, self.visible(user))
				self.assertIn(name, self.visible(receiver))
				self.assertFalse(owns_applicant(name, user))
				self.assertNotIn(name, render("/nlsat/my-applications", user)[2])

				new_name = self.applied(user, OTHER[portal_type], "Both")
				self.assertEqual(self.visible(user), {new_name})
				frappe.db.set_value("User", user, "nlsat_portal", portal_type)

	def test_staff_owner_kept_when_application_moved(self):
		name = self.applied(self.users[DOMESTIC], DOMESTIC)
		frappe.db.set_value("Applicant", name, "owner", "Administrator")
		doc = frappe.get_doc("Applicant", name)
		doc.email = self.second[DOMESTIC]
		doc.flags.ignore_mandatory = True
		doc.save()
		self.assertEqual(frappe.db.get_value("Applicant", name, "owner"), "Administrator")
		self.assertEqual(frappe.db.get_value("Applicant", name, "user_id"), self.second[DOMESTIC])


# ── fixtures ─────────────────────────────────────────────────────────────


def _active_cycle():
	"""The active Admission Cycle, its application window opened for the tests
	(in the test transaction only: it is rolled back with the rest)."""
	name = frappe.db.get_value("Admission Cycle", {"status": "Active"}, "name")
	if not name:
		raise unittest.SkipTest("No active Admission Cycle on this site.")
	frappe.db.set_value(
		"Admission Cycle",
		name,
		{"application_start_date": add_days(today(), -1), "application_end_date": add_days(today(), 30)},
	)
	return name


def _programme(title, slug):
	if frappe.db.exists("Programme", title):
		frappe.db.set_value("Programme", title, "program_slug", slug)
		return
	frappe.get_doc(
		{
			"doctype": "Programme",
			"program_name": title,
			"program_code": slug.upper()[:20],
			"program_slug": slug,
			"level_of_study": "Undergraduate",
			"program_status": "Active",
		}
	).insert(ignore_permissions=True, ignore_mandatory=True, ignore_links=True)


def _cycle_programme(cycle, title, open_for):
	idx = (frappe.db.count("Admission Cycle Program", {"parent": cycle}) or 0) + 1
	row = frappe.get_doc(
		{
			"doctype": "Admission Cycle Program",
			"parent": cycle,
			"parenttype": "Admission Cycle",
			"parentfield": "programs",
			"idx": idx,
			"program": title,
			"program_name": title,
			"admission_open_for": open_for,
			"is_active": 1,
			"seats": 100,
			"max_applications": 0,
		}
	)
	row.db_insert()


def _candidate(email, portal_type):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "ZZ " + email.split("@")[0],
				"user_type": "Website User",
				"send_welcome_email": 0,
				"new_password": PASSWORD,
				"roles": [{"role": "Applicant"}],
			}
		).insert(ignore_permissions=True)
	frappe.db.set_value("User", email, "nlsat_portal", portal_type)
	return email


def _desk_user(email):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "ZZ Staff",
				"user_type": "System User",
				"send_welcome_email": 0,
				"roles": [{"role": "Admission Admin"}],
			}
		).insert(ignore_permissions=True)
	return email


# ── request helpers ──────────────────────────────────────────────────────


@contextmanager
def as_user(user):
	previous = frappe.session.user
	frappe.set_user(user)
	try:
		yield
	finally:
		frappe.set_user(previous)


def login(user, portal_type):
	"""Run the NLSAT login-page rule for a sign-in on the portal's login page.
	Returns None (allowed) or the exception raised."""
	set_request(method="POST", path="/api/method/login")
	frappe.local.form_dict = frappe._dict({portal.LOGIN_PORTAL_FIELD: portal_type})
	try:
		portal.enforce_login_portal(frappe._dict(user=user))
	except frappe.AuthenticationError as e:
		return e
	finally:
		frappe.local.form_dict = frappe._dict()
	return None


def render(path, user="Guest"):
	"""(status, redirect location, body) of a website page, as the user."""
	route, _, query = path.partition("?")
	with as_user(user):
		set_request(method="GET", path=route, query_string=query)
		frappe.local.form_dict = frappe._dict(parse_qsl(query))
		frappe.local.cookie_manager = CookieManager()
		frappe.local.flags.redirect_location = None
		response = get_response(route)
		location = response.headers.get("Location")
		frappe.local.form_dict = frappe._dict()
		return response.status_code, location, response.get_data(as_text=True)


def page_context(portal_type, page, user="Guest"):
	"""get_context() of a portal's www page (www/nlsatadmissions or www/nlsat-international)."""
	folder = PORTAL_BASES[portal_type].strip("/")
	spec = importlib.util.spec_from_file_location(
		f"zz_portal_{folder.replace('-', '_')}_{page}", os.path.join(WWW, folder, page + ".py")
	)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	with as_user(user):
		set_request(method="GET", path=PORTAL_BASES[portal_type])
		frappe.local.cookie_manager = CookieManager()
		context = frappe._dict()
		module.get_context(context)
	return context


def domain_redirect(host, path, config):
	"""Where the domain rule sends a page visit on `host`, else None."""
	set_request(method="GET", path=path, headers={"Host": host})
	frappe.local.request.host = host
	frappe.local.form_dict = frappe._dict()
	with (
		patch.object(domain_routing, "get_domain_config", return_value=config),
		patch.object(domain_routing, "target_page_ok", return_value=True),
		patch.object(domain_routing, "_note_new_domain"),
	):
		try:
			domain_routing.redirect_domain_home()
		except domain_routing.AuthRedirect as redirect:
			return redirect.location
	return None
