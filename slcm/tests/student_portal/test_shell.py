"""Student Portal app shell: access gate, boot data, menu switches, sign-in routing, page render.

bench --site <site> run-tests --module slcm.tests.student_portal.test_shell
"""

import frappe
from frappe.tests import IntegrationTestCase

from slcm.student_portal import access, boot

STUDENT_USER = "sp-shell-student@example.com"
OTHER_USER = "sp-shell-nobody@example.com"


def _user(email, roles):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "SP Shell", "user_type": "Website User", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	u = frappe.get_doc("User", email)
	u.set("roles", [])
	for r in roles:
		u.append("roles", {"role": r})
	u.save(ignore_permissions=True)
	return u


def _student(user):
	name = frappe.db.get_value("Student Master", {"user": user}, "name")
	if name:
		return name
	any_student = frappe.db.get_value("Student Master", {}, "name")
	# Borrow an existing record's mandatory values: copy it with this user. A fresh site (CI) has
	# none, so start from a bare record; the flags below skip the mandatory fields and links.
	if any_student:
		doc = frappe.copy_doc(frappe.get_doc("Student Master", any_student))
	else:
		doc = frappe.new_doc("Student Master")
	doc.user = user
	doc.email = user
	doc.official_email_id = None
	doc.registration_id = None
	doc.first_name = "SP Shell"
	doc.flags.ignore_mandatory = True
	doc.flags.ignore_validate = True
	doc.flags.ignore_links = True
	doc.insert(ignore_permissions=True)
	return doc.name


class TestStudentPortalShell(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		_user(OTHER_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		if not self.student:
			self.skipTest("needs at least one Student Master to copy")
		self._saved_menu = frappe.db.get_single_value("Student Portal Settings", "menu_fees")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Student Portal Settings", "menu_fees", self._saved_menu if self._saved_menu is not None else 1)

	# ── access gate ────────────────────────────────────────────────────────
	def test_guest_refused(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.AuthenticationError):
			access.require_student()

	def test_user_without_student_record_refused(self):
		frappe.set_user(OTHER_USER)
		with self.assertRaises(frappe.PermissionError):
			access.require_student()

	def test_user_without_portal_role_refused(self):
		_user(STUDENT_USER, [])
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			access.require_student()

	def test_student_resolved(self):
		frappe.set_user(STUDENT_USER)
		self.assertEqual(access.require_student(), self.student)

	def test_switched_off_page_refused(self):
		frappe.db.set_single_value("Student Portal Settings", "menu_fees", 0)
		frappe.set_user(STUDENT_USER)
		self.assertFalse(boot.menu()["fees"])
		self.assertFalse(boot.menu()["fee_certificate"])
		with self.assertRaises(frappe.PermissionError):
			access.require_student(section="fees")
		# Other pages stay on
		self.assertEqual(access.require_student(section="courses"), self.student)

	# ── boot ───────────────────────────────────────────────────────────────
	def test_boot_for_student(self):
		frappe.set_user(STUDENT_USER)
		b = boot.build_boot()
		self.assertFalse(b["not_a_student"])
		self.assertEqual(b["student"]["name"], self.student)
		self.assertTrue(b["student"]["student_id"])
		for key in ("dashboard", "fees", "results", "hostel", "notifications"):
			self.assertIn(key, b["menu"])
		# Server-only settings never reach the page
		for secret in ("enable_google_login", "enable_password_login", "google_login_allowed_domain", "reminder_from_email", "re_exam_receipt_print_format"):
			self.assertNotIn(secret, b["settings"])
		self.assertTrue(b["settings"]["font_family_css"])

	def test_boot_for_non_student(self):
		frappe.set_user(OTHER_USER)
		b = boot.build_boot()
		self.assertTrue(b["not_a_student"])
		self.assertIsNone(b["student"])

	def test_unsafe_link_settings_dropped(self):
		out = boot.theme({"academic_calendar": "javascript:alert(1)", "student_handbook": "/files/h.pdf", "examination_guidelines": "https://x.example/g"})
		self.assertEqual(out["academic_calendar"], "")
		self.assertEqual(out["student_handbook"], "/files/h.pdf")
		self.assertEqual(out["examination_guidelines"], "https://x.example/g")

	def test_attention_shape(self):
		from slcm.api.student_portal_app import get_attention

		frappe.set_user(STUDENT_USER)
		d = get_attention()
		self.assertEqual(set(d), {"items", "count", "urgent_count"})
		for item in d["items"]:
			self.assertTrue(item["link"].startswith("/student-portal"))
			self.assertNotEqual(item["type"], "announcement")

	# ── page shell ─────────────────────────────────────────────────────────
	def test_shell_context(self):
		"""The page controller (every /student-portal/* URL, served on the running site; the
		browser tests open real URLs) puts the boot data, assets and PWA tags in the page."""
		from slcm.www import student_portal as page

		frappe.set_user(STUDENT_USER)
		ctx = frappe._dict()
		page.get_context(ctx)
		self.assertEqual(ctx.boot["student"]["name"], self.student)
		self.assertTrue(ctx.csrf_token)
		self.assertEqual(ctx.pwa["manifest"], "/student-portal.webmanifest")
		self.assertEqual(ctx.pwa["scope"], "/student")

	def test_route_rule_sends_every_page_to_the_app(self):
		rules = frappe.get_hooks("website_route_rules")
		self.assertIn({"from_route": "/student-portal/<path:app_path>", "to_route": "student-portal"}, rules)
		self.assertFalse([r for r in rules if r.get("to_route", "").startswith("student-portal/")])


class TestStudentSignInRouting(IntegrationTestCase):
	def test_guest_portal_redirect_keeps_query(self):
		import urllib.parse

		from werkzeug.test import EnvironBuilder
		from werkzeug.wrappers import Request

		from slcm.utils import auth_routing

		frappe.set_user("Guest")
		env = EnvironBuilder(path="/student-portal/fees", query_string="payment_ref=TX1").get_environ()
		frappe.local.request = Request(env)
		try:
			with self.assertRaises(auth_routing.AuthRedirect) as cm:
				auth_routing.intercept_login()
			location = cm.exception.location
			self.assertIn("/student/login?redirect-to=", location)
			self.assertIn(urllib.parse.quote("/student-portal/fees?payment_ref=TX1", safe=""), location)
		finally:
			frappe.local.request = None
			frappe.set_user("Administrator")


class TestQueriesUseRealFields(IntegrationTestCase):
	"""Every field the portal's builders and APIs read must exist in the DocType's meta.

	Sites created long ago still carry columns of fields that were removed from a DocType (Student
	Master middle_name / last_name / department), so a query naming them works there and fails on a
	fresh site with "Unknown column" (CI, a new production site). This reads the literal field and
	filter names of every frappe.db.get_value / get_all / get_list call and checks them."""

	FILES = ("student_portal/*.py", "api/student_portal_*.py", "www/student_portal.py")
	CALLS = ("get_value", "get_values", "get_cached_value", "get_all", "get_list")

	@staticmethod
	def _names(value):
		import re

		if isinstance(value, str):
			value = [value]
		if isinstance(value, dict):
			value = list(value)
		out = []
		for item in value if isinstance(value, list | tuple) else []:
			if isinstance(item, str):
				name = re.split(r"\s+as\s+|\s", item.strip(), flags=re.I)[0]
			elif isinstance(item, list | tuple) and len(item) >= 3 and isinstance(item[0], str):
				name = str(item[1] if len(item) == 4 else item[0])
			else:
				continue
			if re.fullmatch(r"[a-z_][a-z0-9_]*", name):
				out.append(name)
		return out

	def test_fields_exist(self):
		import ast
		import glob
		import os

		from frappe.model import child_table_fields, default_fields

		std = set(default_fields) | set(child_table_fields)
		base = frappe.get_app_path("slcm")
		files = sorted(f for pattern in self.FILES for f in glob.glob(os.path.join(base, pattern)))
		self.assertTrue(files)

		def lit(node):
			try:
				return ast.literal_eval(node)
			except Exception:
				return None

		bad = []
		for path in files:
			with open(path, encoding="utf-8") as fh:
				tree = ast.parse(fh.read())
			for node in ast.walk(tree):
				if not (isinstance(node, ast.Call) and node.args):
					continue
				func = ast.unparse(node.func)
				if not func.endswith(self.CALLS):
					continue
				doctype = lit(node.args[0])
				if not isinstance(doctype, str) or not frappe.db.exists("DocType", doctype):
					continue
				kw = {k.arg: k.value for k in node.keywords}
				if func.endswith(("get_value", "get_values", "get_cached_value")):
					parts = list(node.args[1:3]) + [kw[k] for k in ("filters", "fieldname") if k in kw]
				else:
					parts = list(node.args[1:2]) + [kw[k] for k in ("fields", "filters", "or_filters", "pluck") if k in kw]
				valid = {df.fieldname for df in frappe.get_meta(doctype).fields} | std
				for part in parts:
					for name in self._names(lit(part)):
						if name not in valid:
							bad.append(f"{os.path.relpath(path, base)}:{node.lineno} {doctype}.{name}")
		self.assertEqual(bad, [], "fields that don't exist on a fresh site")
