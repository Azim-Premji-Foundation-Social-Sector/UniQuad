# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT patches run in patches.txt order on a site that still holds pre-rename data."""

import importlib
import os

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.clat.defaults import apply_defaults
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	CANDIDATE,
	IGNORE_TEST_RECORD_DEPENDENCIES,  # read by the test runner
	make_candidate,
	make_round,
)

NEW = "Returned for Correction"
# the patches that touch "Deficient" data: the rename and the one that re-saves every unpaid candidate
CLAT_PATCHES = (
	"slcm.patches.v2_0.clat_class_xii_and_accommodation",
	"slcm.patches.v2_0.clat_returned_for_correction",
)


def _patches_in_file_order():
	path = os.path.join(frappe.get_app_path("slcm"), "patches.txt")
	with open(path) as f:
		lines = [line.strip() for line in f]
	return sorted(CLAT_PATCHES, key=lines.index)


class TestCLATDefaultTemplates(IntegrationTestCase):
	def test_subjects_fit_a_fresh_site(self):
		# Email Template.subject is a Data field (140 characters) until slcm's 500-length property
		# setter is applied to the table, which a fresh install does not do; a longer default
		# subject makes apply_defaults() fail there with "Data too long for column 'subject'"
		from slcm.admission.clat.defaults import TEMPLATES

		for name, subject, _body in TEMPLATES.values():
			self.assertLessEqual(len(subject), 140, name)


class TestCLATPatchOrder(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		apply_defaults()
		# a fresh site (CI) has neither; the round links a Programme and defaults its gateway to Razorpay
		if not frappe.db.exists("Payment Gateway", "Razorpay"):
			frappe.get_doc({"doctype": "Payment Gateway", "gateway": "Razorpay"}).insert(
				ignore_permissions=True
			)
		if not frappe.db.get_value("Programme", {}, "name"):
			frappe.get_doc(
				{
					"doctype": "Programme",
					"program_code": "_TCLATP",
					"program_name": "_Test CLAT Programme",
					"level_of_study": "Undergraduate",
					"program_status": "Active",
				}
			).insert(ignore_permissions=True, ignore_mandatory=True)

	def setUp(self):
		frappe.set_user("Administrator")
		self.round = make_round(round_title=f"_Test CLAT {self._testMethodName}")

	def test_patches_upgrade_deficient_candidate(self):
		cand = make_candidate(self.round.name, admit="900000701")
		# data as an older release left it: the values the Select options no longer allow
		frappe.db.set_value(
			CANDIDATE,
			cand.name,
			{"status": "Documents Deficient", "document_verification_status": "Deficient"},
			update_modified=False,
		)
		frappe.db.set_value(
			"CLAT Candidate Document", {"parent": cand.name}, "verification_status", "Deficient"
		)

		# migrate runs the patches in patches.txt order; none of them may fail on this candidate
		for module in _patches_in_file_order():
			importlib.import_module(module).execute()

		row = frappe.db.get_value(
			CANDIDATE, cand.name, ["status", "document_verification_status"], as_dict=True
		)
		self.assertEqual(row.status, NEW)
		self.assertEqual(row.document_verification_status, NEW)
		self.assertFalse(
			frappe.db.exists(
				"CLAT Candidate Document", {"parent": cand.name, "verification_status": "Deficient"}
			)
		)

	def test_fee_structure_moves_from_round_to_settings(self):
		from slcm.patches.v2_0 import clat_fee_structure_to_settings as patch

		settings_dt = "CLAT Admission Settings"
		# the settings table this older patch fills is gone from the DocType: its rows are written raw
		frappe.db.delete("CLAT Round Fee", {"parenttype": settings_dt, "parentfield": "fee_structure_ug"})
		frappe.db.set_single_value(settings_dt, "payment_gateway", None)
		# a round's fee table as the older release stored it
		for i, (cat, total) in enumerate((("General", 900), ("SC/ST", 700)), start=1):
			frappe.get_doc(
				{
					"doctype": "CLAT Round Fee",
					"parenttype": "CLAT Admission Round",
					"parent": self.round.name,
					"parentfield": "fees",
					"idx": i,
					"fee_category": cat,
					"admission_fee": total,
					"total_fee": total,
					"net_payable": total - 100,
				}
			).db_insert()

		patch.execute()
		patch.execute()  # safe to run twice

		rows = frappe.get_all(
			"CLAT Round Fee",
			filters={"parenttype": settings_dt, "parentfield": "fee_structure_ug"},
			fields=["fee_category", "total_fee", "net_payable"],
			order_by="idx asc",
		)
		self.assertEqual(
			[(r.fee_category, r.total_fee, r.net_payable) for r in rows],
			[("General", 900, 800), ("SC/ST", 700, 600)],
		)
		self.assertTrue(frappe.db.get_single_value(settings_dt, "payment_gateway"))
		# a fee structure already in Settings is kept
		frappe.db.set_value(
			"CLAT Round Fee", {"parent": self.round.name, "fee_category": "General"}, "total_fee", 1
		)
		patch.execute()
		self.assertEqual(
			frappe.db.get_value(
				"CLAT Round Fee",
				{"parenttype": settings_dt, "parentfield": "fee_structure_ug", "fee_category": "General"},
				"total_fee",
			),
			900,
		)

	def test_gateway_defaults_when_round_never_had_the_column(self):
		# a fresh site creates CLAT Admission Round without the old payment_gateway column;
		# the patch must still leave Settings with a gateway (CI failed on PR #740 without this)
		from unittest.mock import patch as mock_patch

		from slcm.patches.v2_0 import clat_fee_structure_to_settings as patch

		settings_dt = "CLAT Admission Settings"
		frappe.db.set_single_value(settings_dt, "payment_gateway", None)
		real_has_column = frappe.db.has_column

		def has_column(doctype, column):
			if doctype == patch.ROUND and column == "payment_gateway":
				return False
			return real_has_column(doctype, column)

		with mock_patch.object(frappe.db, "has_column", side_effect=has_column):
			patch.execute()
		self.assertEqual(frappe.db.get_single_value(settings_dt, "payment_gateway"), "Razorpay")

	# ------------------------------------------------------------------ clat_programmes
	def _old_settings(self, values: dict):
		"""Per-programme values as CLAT Admission Settings stored them before CLAT Programme."""
		settings_dt = "CLAT Admission Settings"
		for field, value in values.items():
			frappe.db.sql("delete from `tabSingles` where doctype=%s and field=%s", (settings_dt, field))
			frappe.db.sql(
				"insert into `tabSingles` (doctype, field, value) values (%s, %s, %s)",
				(settings_dt, field, value),
			)
		for i, (cat, adm, cr) in enumerate((("General", 1000, 100), ("SC/ST", 800, 50)), start=1):
			frappe.get_doc(
				{
					"doctype": "CLAT Round Fee",
					"parenttype": settings_dt,
					"parent": settings_dt,
					"parentfield": "fee_structure_pg",
					"idx": i,
					"fee_category": cat,
					"admission_fee": adm,
					"counselling_registration_fee": cr,
				}
			).db_insert()
		frappe.get_doc(
			{
				"doctype": "CLAT Verifier",
				"parenttype": settings_dt,
				"parent": settings_dt,
				"parentfield": "verifiers_ug",
				"idx": 1,
				"user": "Administrator",
			}
		).db_insert()

	def _assert_old_settings_removed(self):
		settings_dt = "CLAT Admission Settings"
		self.assertFalse(
			frappe.db.sql(
				"select field from `tabSingles` where doctype=%s and field in ('tpl_fee_pg', 'fee_details_url_pg', 'financial_aid_form_url_pg', 'tpl_form_pg')",
				settings_dt,
			)
		)
		self.assertFalse(
			frappe.db.exists("CLAT Round Fee", {"parenttype": settings_dt, "parentfield": "fee_structure_pg"})
		)
		self.assertFalse(
			frappe.db.exists("CLAT Verifier", {"parenttype": settings_dt, "parentfield": "verifiers_ug"})
		)

	def test_programmes_patch_moves_settings_values_to_programmes(self):
		from slcm.patches.v2_0 import clat_programmes as patch

		pg = frappe.db.exists("CLAT Programme", "LLM") or frappe.db.get_value(
			"CLAT Programme", {"programme_level": "PG"}, "name", order_by="creation asc"
		)
		fee_tpl = frappe.db.get_value("Email Template", {"name": ["like", "CLAT - %"]}, "name")
		keep_tpl = frappe.db.get_value("Email Template", {"name": ["!=", fee_tpl]}, "name")
		frappe.db.delete("CLAT Round Fee", {"parenttype": "CLAT Programme", "parent": pg})
		frappe.db.set_value(
			"CLAT Programme",
			pg,
			{"tpl_fee": None, "tpl_form": keep_tpl, "fee_details_url": None, "financial_aid_form_url": None},
		)
		self._old_settings(
			{
				"tpl_fee_pg": fee_tpl,
				"tpl_form_pg": "an older choice",
				"fee_details_url_pg": "https://example.com/llm-fees",
				"financial_aid_form_url_pg": "https://example.com/llm-aid",
			}
		)
		# a round and candidate from before the programme link
		cand = make_candidate(self.round.name, admit="900000702")
		frappe.db.set_value("CLAT Admission Round", self.round.name, "clat_programme", None)
		frappe.db.set_value(CANDIDATE, cand.name, "clat_programme", None)

		patch.execute()
		patch.execute()  # safe to run twice

		doc = frappe.get_doc("CLAT Programme", pg)
		self.assertEqual(doc.tpl_fee, fee_tpl)
		self.assertEqual(doc.tpl_form, keep_tpl)  # a value already on the programme is kept
		self.assertEqual(doc.fee_details_url, "https://example.com/llm-fees")
		self.assertEqual(doc.financial_aid_form_url, "https://example.com/llm-aid")
		self.assertEqual(
			[(r.fee_category, r.total_fee, r.net_payable) for r in doc.fee_structure],
			[("General", 1000, 900), ("SC/ST", 800, 750)],
		)
		self._assert_old_settings_removed()
		ug = frappe.db.get_value("CLAT Admission Round", self.round.name, "clat_programme")
		self.assertEqual(frappe.db.get_value("CLAT Programme", ug, "programme_level"), "UG")
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "clat_programme"), ug)

	def test_programmes_patch_creates_a_missing_programme(self):
		from slcm.patches.v2_0 import clat_programmes as patch

		frappe.db.savepoint("clat_programmes_patch")
		try:
			# a site from before CLAT Programme: no PG programme yet, the LLM values in Settings
			for name in frappe.get_all("CLAT Programme", {"programme_level": "PG"}, pluck="name"):
				frappe.db.delete("CLAT Round Fee", {"parenttype": "CLAT Programme", "parent": name})
				frappe.db.delete("CLAT Programme", name)
			self._old_settings({"fee_details_url_pg": "https://example.com/llm-fees"})

			patch.execute()
			patch.execute()

			self.assertEqual(
				frappe.get_all("CLAT Programme", {"programme_level": "PG"}, pluck="name"), ["LLM"]
			)
			doc = frappe.get_doc("CLAT Programme", "LLM")
			self.assertEqual((doc.programme_name, doc.enabled), ("LL.M.", 1))
			self.assertEqual(doc.fee_details_url, "https://example.com/llm-fees")
			self.assertEqual(len(doc.fee_structure), 2)
			self._assert_old_settings_removed()
		finally:
			frappe.db.rollback(save_point="clat_programmes_patch")
			frappe.clear_cache(doctype="CLAT Programme")


class TestCLATLoginWithoutDobPatch(IntegrationTestCase):
	"""clat_login_without_dob rewords only the exact old first-time login text, and is safe to rerun."""

	def test_rewords_old_text_keeps_office_wording(self):
		from slcm.admission.clat.defaults import LOGIN_TEXT_UPGRADES, TEMPLATES
		from slcm.patches.v2_0 import clat_login_without_dob

		apply_defaults()
		names = [name for name, _subject, _body in TEMPLATES.values()]
		(box_old, box_new), (hint_old, hint_new) = LOGIN_TEXT_UPGRADES
		old_tpl, reworded_tpl = names[0], names[1]
		frappe.db.set_value(
			"Email Template", old_tpl, "response_html", f"<p>Hi</p>{box_old}<p>{hint_old}</p>"
		)
		office_text = "<p>Our own wording: confirm your date of birth when you log in.</p>"
		frappe.db.set_value("Email Template", reworded_tpl, "response_html", office_text)

		clat_login_without_dob.execute()
		clat_login_without_dob.execute()  # second run changes nothing

		html = frappe.db.get_value("Email Template", old_tpl, "response_html")
		self.assertEqual(html, f"<p>Hi</p>{box_new}<p>{hint_new}</p>")
		self.assertEqual(frappe.db.get_value("Email Template", reworded_tpl, "response_html"), office_text)
