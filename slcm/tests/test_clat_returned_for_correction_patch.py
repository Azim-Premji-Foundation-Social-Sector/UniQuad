# Copyright (c) 2026, TFSS and contributors
"""Patch clat_returned_for_correction must rename the deficiency mail template even when the
settings still carry requirement conditions that only the later patch renames (UAT migrate failure:
'Required When cannot be "Category SC/ST/OBC"')."""

import frappe
from frappe.tests import IntegrationTestCase

from slcm.patches.v2_0 import clat_returned_for_correction as patch

SETTINGS = "CLAT Admission Settings"


class TestClatReturnedForCorrectionPatch(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for name in (patch.OLD_TEMPLATE, patch.NEW_TEMPLATE):
			frappe.delete_doc_if_exists("Email Template", name, force=True)
		frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": patch.OLD_TEMPLATE,
				"subject": patch.OLD_SUBJECT,
				"use_html": 1,
				"response_html": f"<p>{patch.OLD_LINE}</p>",
			}
		).insert(ignore_permissions=True)
		frappe.db.set_single_value(SETTINGS, "tpl_deficiency", patch.OLD_TEMPLATE)

		settings = frappe.get_single(SETTINGS)
		if not settings.document_requirements:
			settings.append(
				"document_requirements",
				{"document_type": "Caste Certificate (SC / ST / OBC-NCL)", "applies_when": "Always"},
			)
			settings.flags.ignore_permissions = True
			settings.save()
		# a pre-2026-12-07 condition name, no longer a valid option (as on UAT before migrate)
		row = frappe.get_single(SETTINGS).document_requirements[0].name
		frappe.db.set_value("CLAT Document Requirement", row, "applies_when", "Category SC/ST/OBC")
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def test_renames_template_with_legacy_conditions_in_settings(self):
		patch.execute()

		self.assertFalse(frappe.db.exists("Email Template", patch.OLD_TEMPLATE))
		self.assertTrue(frappe.db.exists("Email Template", patch.NEW_TEMPLATE))
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "tpl_deficiency"), patch.NEW_TEMPLATE)
		tpl = frappe.db.get_value(
			"Email Template", patch.NEW_TEMPLATE, ["subject", "response_html"], as_dict=True
		)
		self.assertEqual(tpl.subject, patch.NEW_SUBJECT)
		self.assertIn(patch.NEW_LINE, tpl.response_html)

		patch.execute()  # safe to run again
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "tpl_deficiency"), patch.NEW_TEMPLATE)
