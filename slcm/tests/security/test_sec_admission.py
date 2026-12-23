"""Security regression tests for Admission / PACE fixes (POST-only writes, permission checks,
guest endpoints, login 2FA, SQL parameters, file paths, template rendering)."""

import base64
import json
import os

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.page.admission_flow_dashboard import admission_flow_dashboard
from slcm.admission.report.application_trends import application_trends
from slcm.admission.report.campus_and_program_admissions_funnel import (
	campus_and_program_admissions_funnel,
)
from slcm.admission.report.distribution_by_campus import distribution_by_campus

SQLI = "x' OR '1'='1"
# A "%" used to be doubled by frappe.db.escape(percent=True) and then sent without parameters,
# so a filter value with a "%" never matched. Bound parameters match it literally.
PCT_CAMPUS = "SQLT 100% Campus"


class TestAdmissionSQLParams(IntegrationTestCase):
	"""Admission report/dashboard filters are bound as SQL parameters, not spliced into the query."""

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Applicant", {"name": ["like", "SQLT-APP-%"]})
		for i, campus in enumerate((PCT_CAMPUS, PCT_CAMPUS, "SQLT Other Campus")):
			doc = frappe.new_doc("Applicant")
			doc.name = f"SQLT-APP-{i}"
			doc.campus = campus
			doc.admission_cycle = "SQLT Cycle"
			doc.program = "SQLT Programme"
			doc.status = "Submitted"
			doc.docstatus = 0
			doc.db_insert()

	def tearDown(self):
		frappe.set_user("Administrator")

	@staticmethod
	def _funnel_submitted(filters):
		data = campus_and_program_admissions_funnel.execute(filters)[1]
		return next(r["count"] for r in data if r["stage"] == "Submitted")

	def test_funnel_binds_filter_values(self):
		self.assertEqual(self._funnel_submitted({"campus": PCT_CAMPUS}), 2)
		self.assertEqual(self._funnel_submitted({"campus": "SQLT Other Campus"}), 1)
		# a quote-breaking value neither errors nor widens the result
		self.assertEqual(self._funnel_submitted({"campus": SQLI}), 0)
		self.assertEqual(self._funnel_submitted({"admission_cycle": SQLI, "program": SQLI}), 0)

	def test_flow_dashboard_binds_filter_values(self):
		summary = admission_flow_dashboard.get_dashboard_data({"campus": PCT_CAMPUS})["summary"]
		self.assertEqual(summary["total"], 2)

		bad = admission_flow_dashboard.get_dashboard_data(
			json.dumps({"campus": SQLI, "program": SQLI, "date_range": [SQLI, SQLI]})
		)
		self.assertEqual(bad["summary"]["total"], 0)
		self.assertEqual(sum(r["count"] for r in bad["funnel"]), 0)
		self.assertEqual(bad["campus_dist"], [])
		self.assertEqual(bad["fee_payment_dist"], [])

	def test_distribution_by_campus_rejects_injection(self):
		rows = distribution_by_campus.execute({"admission_cycle": "SQLT Cycle"})[1]
		self.assertEqual({r["campus"]: r["count"] for r in rows}, {PCT_CAMPUS: 2, "SQLT Other Campus": 1})
		self.assertEqual(distribution_by_campus.execute({"admission_cycle": SQLI})[1], [])

	def test_application_trends_rejects_injection(self):
		ok = application_trends.execute({"admission_cycle": "SQLT Cycle", "group_by": "Day"})[1]
		self.assertEqual(sum(r["count"] for r in ok), 3)
		bad = application_trends.execute({"admission_cycle": SQLI, "campus": SQLI, "group_by": SQLI})[1]
		self.assertEqual(bad, [])


TRAVERSAL_URLS = (
	"/files/../../site_config.json",
	"/private/files/../../../x",
	"/private/files/../../site_config.json",
	"/files/../private/files/../../site_config.json",
)
# A harmless canary file in the site root stands in for site_config.json in tests that read files.
CANARY = "sec_safe_paths_canary.txt"
CANARY_URLS = (
	f"/files/../../{CANARY}",
	f"/private/files/../../{CANARY}",
	f"/files/../private/files/../../{CANARY}",
	"/private/files/../../../x",
)


class TestAdmissionSafePaths(IntegrationTestCase):
	"""File URLs from record fields must never resolve outside public/files or private/files."""

	def setUp(self):
		self.public_name = "sec_safe_paths_probe.png"
		self.public_path = frappe.get_site_path("public", "files", self.public_name)
		with open(self.public_path, "wb") as f:
			f.write(b"probe-bytes")
		self.canary_path = frappe.get_site_path(CANARY)
		with open(self.canary_path, "wb") as f:
			f.write(b"canary-outside-files")
		self.secret_b64 = base64.b64encode(b"canary-outside-files").decode()

	def tearDown(self):
		for path in (self.public_path, self.canary_path):
			if os.path.exists(path):
				os.remove(path)

	def test_site_file_path_rejects_traversal(self):
		from slcm.admission.utils.safe_paths import is_site_file_path, site_file_path

		for url in TRAVERSAL_URLS:
			self.assertIsNone(site_file_path(url), url)
		self.assertIsNone(site_file_path("/etc/passwd"))
		self.assertIsNone(site_file_path("http://example.com/files/x.png"))
		self.assertFalse(is_site_file_path(self.canary_path))
		self.assertFalse(
			is_site_file_path(frappe.get_site_path("public", "files", "..", "..", "site_config.json"))
		)

	def test_site_file_path_allows_real_files(self):
		from slcm.admission.utils.safe_paths import is_site_file_path, site_file_path

		path = site_file_path("/files/" + self.public_name)
		self.assertEqual(path, os.path.realpath(self.public_path))
		self.assertTrue(is_site_file_path(path))
		self.assertTrue(
			site_file_path("/private/files/some/nested.pdf").endswith("private/files/some/nested.pdf")
		)

	def test_get_file_b64_rejects_traversal(self):
		from slcm.admission.utils.jinja import get_file_b64

		for url in CANARY_URLS:
			self.assertNotEqual(get_file_b64(url), self.secret_b64, url)
			self.assertEqual(get_file_b64(url), "", url)
		self.assertEqual(
			get_file_b64("/files/" + self.public_name), base64.b64encode(b"probe-bytes").decode()
		)

	def test_photo_as_data_uri_rejects_traversal(self):
		from slcm.api.user import _photo_as_data_uri

		for url in CANARY_URLS:
			self.assertIsNone(_photo_as_data_uri(url), url)
		self.assertTrue(_photo_as_data_uri("/files/" + self.public_name).startswith("data:image/png;base64,"))

	def test_prepare_html_for_pdf_does_not_inline_outside_files(self):
		applicant = frappe.new_doc("Applicant")
		for url in CANARY_URLS:
			html = applicant.prepare_html_for_pdf(f'<p>x</p><img src="{url}"/>')
			self.assertNotIn(self.secret_b64, html, url)
			self.assertIn("R0lGODlhAQABAIAAAAAAAP", html, url)
		html = applicant.prepare_html_for_pdf(f'<img src="/files/{self.public_name}"/>')
		self.assertIn(base64.b64encode(b"probe-bytes").decode(), html)

	def test_offer_pdf_content_ignores_traversal_url(self):
		from slcm.admission.doctype.offer_letter.offer_letter import _get_offer_pdf_content

		offer = frappe._dict(name="SEC-PROBE", offer_letter_pdf=f"/files/../../{CANARY}")
		try:
			content = _get_offer_pdf_content(offer)
		except Exception:
			# The on-the-fly fallback needs a real Offer Letter; reaching it means the path was refused.
			content = None
		self.assertNotEqual(content, b"canary-outside-files")


class TestAdmissionTemplates(IntegrationTestCase):
	"""Placeholder filling used for user-written text shows Jinja as literal text."""

	def test_fill_placeholders_does_not_evaluate_jinja(self):
		from slcm.security.templating import fill_placeholders

		for payload in ("{{ frappe.db.sql('select 1') }}", "{% for x in range(3) %}x{% endfor %}"):
			out = fill_placeholders(payload, {"frappe": frappe})
			self.assertNotIn("((1,),)", out)
			self.assertNotIn("xxx", out)
		self.assertEqual(fill_placeholders("Hi {{ name }}", {"name": "<b>A</b>"}), "Hi &lt;b&gt;A&lt;/b&gt;")

	def test_applicant_values_are_context_not_template(self):
		"""Email Templates are admin-authored Jinja; applicant values passed as context stay literal."""
		payload = "{{ frappe.db.sql('select 1') }}{% for x in range(3) %}x{% endfor %}"
		out = frappe.render_template("Dear {{ candidate_name }}", {"candidate_name": payload})
		self.assertEqual(out, "Dear " + payload)


# ---------------------------------------------------------------------------
# Admission / PACE: POST-only writes, permission checks, guest endpoints, login 2FA
# ---------------------------------------------------------------------------

POST_ONLY_FUNCTIONS = (
	"slcm.admission.doctype.admission_cycle_program.admission_cycle_program.save_categories",
	"slcm.admission.doctype.applicant.applicant.get_bulk_applications_zip",
	"slcm.admission.doctype.applicant_fee_assignment.applicant_fee_assignment.create_invoice",
	"slcm.admission.doctype.applicant_payment_receipt.applicant_payment_receipt.get_bulk_receipts_zip",
	"slcm.admission.doctype.applicant_reminder_email_configuration.applicant_reminder_email_configuration.trigger_manual_reminders",
	"slcm.admission.doctype.eligibility_evaluation.eligibility_evaluation.update_applicant_status_from_evaluations",
	"slcm.admission.doctype.entrance_test_seat_allocation.entrance_test_seat_allocation.update_ranks_by_category",
	"slcm.admission.doctype.entrance_test_seat_allocation.entrance_test_seat_allocation.bulk_download_all_records",
	"slcm.admission.doctype.interview_seat_allocation.interview_seat_allocation.publish_seat_allocations",
	"slcm.admission.doctype.merit_list.merit_list.create_seat_allocation",
	"slcm.admission.doctype.offer_letter.offer_letter.get_bulk_offers_zip",
	"slcm.admission.doctype.refund_transaction.refund_transaction.bulk_download_receipts_by_filter",
	"slcm.admission.doctype.scholarship_application.scholarship_application.create_scholarship_application",
	"slcm.admission.doctype.seat_allocation.seat_allocation.allocate_seats",
	"slcm.admission.doctype.seat_allocation.seat_allocation.publish_allocation",
	"slcm.admission.doctype.seat_allocation.seat_allocation.unpublish_allocation",
	"slcm.admission.doctype.waitlist_rule.waitlist_promotion.run_manual_waitlist",
	"slcm.admission.page.admission_setup_wizard.admission_setup_wizard.activate_system",
	"slcm.admission.page.applicant_results.applicant_results.apply_for_scholarship",
	"slcm.admission.utils.entrance_test_marks_manager.import_entrance_test_marks_file",
	"slcm.admission.utils.portal.api_increment_view_count",
	"slcm.admission.utils.portal.api_mark_notification_read",
	"slcm.admission.utils.scholarship_fix.fix_scholarship_counts",
	"slcm.admission.utils.web.mark_notifications_read",
	"slcm.admission.web_form.applicant_form.applicant_form.save_applicant_draft",
	"slcm.admission_cancel_api.process_refund",
	"slcm.api.Entarnce_Test_API.entrance_test_result.upload_entrance_test_result",
	"slcm.api.Entarnce_Test_API.interview_test_result.upload_interview_result",
	"slcm.api.service.application_fee_service.desk_resync_application_fee_assignment",
	"slcm.api.service.offer_service.verify_offer_payment",
	"slcm.api.user.register_fle_user",
	"slcm.api.user.login_fle_user",
	"slcm.api.user.login_pace_user",
	"slcm.api.user.custom_update_password",
	"slcm.pace.api.submit_pace_enquiry",
	"slcm.pace.doctype.pace_applicant_fee_assignment.pace_applicant_fee_assignment.sync_razorpay_amount",
	"slcm.pace.doctype.pace_applicant_fee_assignment.pace_applicant_fee_assignment.bulk_sync_razorpay_amount",
	"slcm.pace.doctype.pace_application.pace_application.bulk_download_all_records",
	"slcm.pace.doctype.pace_receipt.pace_receipt.get_bulk_pace_receipts_zip",
	"slcm.pace.doctype.pace_reminder_email_configuration.pace_reminder_email_configuration.trigger_manual_reminders",
	"slcm.pace.web_form.pace_application_form.pace_application_form.save_pace_draft",
	"slcm.www.nlsat.eligibility.interview_management.save_attendance_confirmation",
)

# Controller methods called through run_doc_method (frm.call): module, class, method.
POST_ONLY_DOC_METHODS = (
	(
		"slcm.admission.doctype.eligibility_result_configuration.eligibility_result_configuration",
		"EligibilityResultConfiguration",
		"generate_result",
	),
	("slcm.admission.doctype.entrance_test_list.entrance_test_list", "EntranceTestList", "allocate_seats"),
	("slcm.admission.doctype.interview_list.interview_list", "InterviewList", "allocate_interview_slots"),
	("slcm.admission.doctype.merit_generation.merit_generation", "MeritGeneration", "trigger_generation"),
	("slcm.admission.doctype.seat_allocation.seat_allocation", "SeatAllocation", "allocate_seats"),
	("slcm.admission.doctype.seat_allocation.seat_allocation", "SeatAllocation", "publish_allocation"),
	("slcm.admission.doctype.seat_allocation.seat_allocation", "SeatAllocation", "unpublish_allocation"),
	(
		"slcm.admission.doctype.shortlisting_merit_list.shortlisting_merit_list",
		"ShortlistingMeritList",
		"execute_shortlisting_logic",
	),
)

RATE_LIMITED_GUEST_FUNCTIONS = (
	"slcm.admission.utils.portal.api_increment_view_count",
	"slcm.api.service.offer_service.verify_offer_payment",
	"slcm.api.user.register_fle_user",
	"slcm.api.user.reset_password_fle",
	"slcm.api.user.login_fle_user",
	"slcm.api.user.login_pace_user",
	"slcm.pace.api.submit_pace_enquiry",
)


def _unwrap(fn):
	"""The function body without frappe.whitelist's type-check and rate_limit wrappers."""
	import inspect

	return inspect.unwrap(fn)


def _is_rate_limited(fn):
	while fn is not None:
		code = getattr(fn, "__code__", None)
		if code and code.co_filename.endswith("rate_limiter.py"):
			return True
		fn = getattr(fn, "__wrapped__", None)
	return False


def _no_role_user():
	email = "sec-admission-norole@example.com"
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "SecNoRole", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	return email


class TestAdmissionPostOnly(IntegrationTestCase):
	"""Writes and bulk jobs must not run from a GET link (no CSRF token on GET)."""

	def test_functions_are_post_only(self):
		for path in POST_ONLY_FUNCTIONS:
			fn = frappe.get_attr(path)
			with self.subTest(path=path):
				self.assertIn(fn, frappe.whitelisted)
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	def test_doc_methods_are_post_only(self):
		import importlib

		for module, cls, method in POST_ONLY_DOC_METHODS:
			fn = getattr(getattr(importlib.import_module(module), cls), method)
			with self.subTest(method=f"{cls}.{method}"):
				self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	def test_guest_writes_are_rate_limited(self):
		for path in RATE_LIMITED_GUEST_FUNCTIONS:
			fn = frappe.get_attr(path)
			with self.subTest(path=path):
				self.assertTrue(_is_rate_limited(fn), f"{path} has no rate_limit")

	def test_dev_only_and_duplicate_modules_removed(self):
		import importlib

		for module in ("slcm.api.test_admission_emails", "slcm.api.service.get_offer_details_patch"):
			with self.subTest(module=module), self.assertRaises(ImportError):
				importlib.import_module(module)


class TestAdmissionWritePermissions(IntegrationTestCase):
	"""Bulk / privileged endpoints check the caller's DocType rights, not just "logged in"."""

	def setUp(self):
		self.user = _no_role_user()

	def tearDown(self):
		frappe.set_user("Administrator")

	def _assert_denied(self, fn, *args, **kwargs):
		frappe.set_user(self.user)
		try:
			with self.assertRaises(frappe.PermissionError):
				fn(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def test_restricted_user_denied(self):
		from slcm.admission.doctype.applicant_payment_receipt.applicant_payment_receipt import (
			get_bulk_receipts_zip,
		)
		from slcm.admission.doctype.applicant_reminder_email_configuration import (
			applicant_reminder_email_configuration as arec,
		)
		from slcm.admission.doctype.eligibility_evaluation.eligibility_evaluation import (
			update_applicant_status_from_evaluations,
		)
		from slcm.admission.doctype.offer_letter.offer_letter import get_bulk_offers_zip
		from slcm.admission.doctype.refund_transaction.refund_transaction import (
			bulk_download_receipts_by_filter,
		)
		from slcm.admission.utils.scholarship_fix import fix_scholarship_counts
		from slcm.pace.doctype.pace_applicant_fee_assignment.pace_applicant_fee_assignment import (
			bulk_sync_razorpay_amount,
		)
		from slcm.pace.doctype.pace_reminder_email_configuration import (
			pace_reminder_email_configuration as prec,
		)

		cases = (
			(get_bulk_receipts_zip, ({"program": "x"},)),
			(arec.trigger_manual_reminders, (["x"],)),
			(update_applicant_status_from_evaluations, ("c", "y", "cy", "pl")),
			(get_bulk_offers_zip, ({},)),
			(bulk_download_receipts_by_filter, ("x",)),
			(fix_scholarship_counts, ()),
			(bulk_sync_razorpay_amount, ()),
			(prec.trigger_manual_reminders, (["x"],)),
		)
		for fn, args in cases:
			with self.subTest(fn=fn.__qualname__):
				self._assert_denied(fn, *args)

	def test_permitted_user_passes_the_check(self):
		from slcm.admission.doctype.applicant_payment_receipt.applicant_payment_receipt import (
			get_bulk_receipts_zip,
		)

		# Administrator gets past the permission check to the "nothing found" message.
		with self.assertRaises(frappe.ValidationError) as ctx:
			get_bulk_receipts_zip({"program": "SEC-NO-SUCH-PROGRAM"})
		self.assertNotIsInstance(ctx.exception, frappe.PermissionError)


class TestAdmissionGuestEndpoints(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_register_fle_user_rejects_bad_email(self):
		from slcm.api.user import register_fle_user

		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):
			_unwrap(register_fle_user)("not-an-email")

	def test_pace_enquiry_rejects_bad_email(self):
		from slcm.pace.api import submit_pace_enquiry

		frappe.set_user("Guest")
		before = frappe.db.count("PACE Enquiry")
		res = _unwrap(submit_pace_enquiry)("Name", "bad", "123", "x")
		self.assertFalse(res["success"])
		self.assertEqual(frappe.db.count("PACE Enquiry"), before)

	def test_pace_reminder_email_log_not_readable_by_all(self):
		import json

		path = frappe.get_app_path(
			"slcm", "pace", "doctype", "pace_reminder_email_log", "pace_reminder_email_log.json"
		)
		with open(path) as f:
			roles = {p["role"] for p in json.load(f)["permissions"]}
		self.assertNotIn("All", roles)


class TestPortalPasswordLogin2FA(IntegrationTestCase):
	"""The FLE / PACE login endpoints must not start a session when 2FA applies."""

	USER = "sec-admission-2fa@example.com"
	PWD = "Sec-Adm-2fa-Pass#91"

	def setUp(self):
		from frappe.auth import CookieManager
		from werkzeug.test import EnvironBuilder
		from werkzeug.wrappers import Request

		if not frappe.db.exists("User", self.USER):
			frappe.get_doc(
				{"doctype": "User", "email": self.USER, "first_name": "Sec2FA", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		from frappe.utils.password import update_password

		update_password(self.USER, self.PWD)
		self._old_request = getattr(frappe.local, "request", None)
		frappe.local.request = Request(
			EnvironBuilder(path="/api/method/slcm.api.user.login_fle_user", method="POST").get_environ()
		)
		frappe.local.cookie_manager = CookieManager()
		self._old_ip = getattr(frappe.local, "request_ip", None)
		frappe.local.request_ip = "127.0.0.1"
		frappe.local.response = frappe._dict()
		frappe.db.set_single_value("System Settings", "enable_two_factor_auth", 1)
		frappe.db.set_value("Role", "All", "two_factor_auth", 1)
		frappe.clear_cache()

	def tearDown(self):
		frappe.local.request = self._old_request
		frappe.local.request_ip = self._old_ip
		frappe.db.set_single_value("System Settings", "enable_two_factor_auth", 0)
		frappe.db.set_value("Role", "All", "two_factor_auth", 0)
		frappe.clear_cache()
		frappe.set_user("Administrator")

	def test_login_refused_when_2fa_required(self):
		from slcm.api.user import login_fle_user, login_pace_user

		for fn in (login_fle_user, login_pace_user):
			with self.subTest(fn=fn.__name__):
				frappe.set_user("Guest")
				frappe.local.response = frappe._dict()
				_unwrap(fn)(self.USER, self.PWD)
				self.assertNotEqual(frappe.local.response.get("message"), "Logged In")
				self.assertIn("Two-factor", frappe.local.response.get("message") or "")
				self.assertEqual(frappe.session.user, "Guest")

	def test_unknown_user_and_wrong_password_look_the_same(self):
		from slcm.api.user import login_fle_user

		frappe.db.set_single_value("System Settings", "enable_two_factor_auth", 0)
		frappe.clear_cache()
		messages = []
		for usr, pwd in ((self.USER, "wrong-password-x"), ("sec-nobody@example.com", "whatever-x")):
			frappe.set_user("Guest")
			frappe.local.response = frappe._dict()
			_unwrap(login_fle_user)(usr, pwd)
			messages.append(frappe.local.response.get("message"))
		self.assertEqual(messages[0], messages[1])
