# Copyright (c) 2026, TFSS and contributors
"""The CLAT Admission sidebar ships in the SLCM dock, and saved dock layers gain it."""

import frappe
from frappe.tests import IntegrationTestCase

from slcm.patches.v2_0 import add_clat_sidebar_to_saved_docks

SIDEBAR = "CLAT Admission"


class TestClatDock(IntegrationTestCase):
	def test_app_dock_lists_clat_after_admission(self):
		self.assertTrue(frappe.db.exists("Sidebar", SIDEBAR))
		self.assertEqual(frappe.db.get_value("Sidebar", SIDEBAR, "module"), "Admission")
		shipped = [row.link_to for row in frappe.get_doc("Dock", "slcm").items]
		self.assertEqual(shipped.index(SIDEBAR), shipped.index("Admission") + 1)

	def test_patch_adds_clat_to_a_saved_layer_once(self):
		layer = frappe.get_doc(
			{
				"doctype": "Dock",
				"app": "slcm",
				"standard": 0,
				"items": [
					{"link_type": "Sidebar", "link_to": name, "hidden": 1 if name == "Master" else 0}
					for name in ("Master", "Admission", "Attendance")
				],
			}
		).insert(ignore_permissions=True)

		add_clat_sidebar_to_saved_docks.execute()
		add_clat_sidebar_to_saved_docks.execute()

		rows = frappe.get_doc("Dock", layer.name).items
		self.assertEqual([r.link_to for r in rows], ["Master", "Admission", SIDEBAR, "Attendance"])
		# what the user arranged is kept: Master stays hidden
		self.assertEqual(rows[0].hidden, 1)
		self.assertEqual(rows[2].hidden, 0)
