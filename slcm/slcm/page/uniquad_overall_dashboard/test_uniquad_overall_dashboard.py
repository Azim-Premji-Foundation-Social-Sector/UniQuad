# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase

from slcm.slcm.page.uniquad_overall_dashboard import uniquad_overall_dashboard as uod


class TestUniquadOverallDashboard(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.local.uod_scope = {}

	def _class_with_faculty(self):
		rows = frappe.db.sql(
			"""select c.programme, p.entrance_test, cf.faculty
			from `tabClasses` c
			join `tabClass Faculty` cf on cf.parent = c.name and cf.parenttype = 'Classes'
			join `tabProgramme` p on p.name = c.programme
			where ifnull(cf.faculty, '') != '' limit 1""",
			as_dict=True,
		)
		if not rows:
			self.skipTest("No Classes with Class Faculty rows on this site")
		return rows[0]

	def test_scope_linked_faculty_reads_child_table(self):
		# Regression: Classes.faculty is a Table MultiSelect; querying it as a column raised
		# OperationalError 1054 "Unknown column 'faculty'".
		row = self._class_with_faculty()
		scope = "nlsat" if row.entrance_test else "regular"
		ctx = uod._ctx({"programmes": [row.programme]})
		self.assertIn(row.faculty, uod._scope_linked(ctx, scope, "faculty"))

	def test_dashboard_data_loads(self):
		self._class_with_faculty()
		data = uod.get_dashboard_data(
			filters=frappe.as_json({"from_date": "2026-01-01", "to_date": "2026-12-21"}), refresh=1
		)
		self.assertTrue(data)
