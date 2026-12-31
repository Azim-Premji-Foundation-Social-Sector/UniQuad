"""Fee certificates list only the fee components whose Demand Type (on the Fee Component) is
Academic; Non Academic charges are left out of the rows and every total.

Run: bench --site <site> run-tests --module slcm.tests.test_fee_certificate_heads
"""

import unittest

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from slcm.slcm.doctype.fee_certificate_request.fee_certificate_request import _component_totals

# (Fee Component, component_type, Demand Type, amount). The names show the Demand Type decides,
# not the name: a "Housing" charge tagged Non Academic is left out, an exam fee tagged Academic is kept.
COMPONENTS = [
	("ZZ Cert Tuition and Facilities Fee", "Tuition and Facilities Fee", "Academic", 296000),
	("ZZ Cert Mess Charges", "Mess Charges", "Academic", 1060),
	("ZZ Cert Examination Fee", "Examination Fee", "Academic", 2000),
	("ZZ Cert Housing Laundry", "Laundry Charges", "Non Academic", 300),
	("ZZ Cert Electric Appliance Usage Charges", "Electrical Appliance Charges", "Non Academic", 450),
	("ZZ Cert Provisional Transcript", "Issue of Certificates", "Non Academic", 100),
]
ACADEMIC = {name for name, _t, demand_type, _a in COMPONENTS if demand_type == "Academic"}


class TestFeeCertificateHeads(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		# IntegrationTestCase rolls back once, after the class: the demands are made once here
		super().setUpClass()
		student = frappe.get_all("Student Master", pluck="name", limit=1)
		year = frappe.get_all("Academic Year", pluck="name", limit=1)
		if not (student and year):
			raise unittest.SkipTest("Needs a Student Master and an Academic Year")
		cls.student = frappe.get_doc("Student Master", student[0])
		cls.year = year[0]
		for name, component_type, demand_type, amount in COMPONENTS:
			if not frappe.db.exists("Fee Component", name):
				frappe.get_doc(
					{
						"doctype": "Fee Component",
						"component_name": name,
						"component_type": component_type,
						"demand_type": demand_type,
					}
				).insert(ignore_permissions=True)
			frappe.get_doc(
				{
					"doctype": "Fee Demand",
					"student": cls.student.name,
					"fee_component": name,
					"academic_year": cls.year,
					"original_amount": amount,
					"demand_date": today(),
					"due_date": add_days(today(), 30),
					"description": name,
				}
			).insert(ignore_permissions=True)

	def ours(self):
		return {c: v for c, v in _component_totals(self.student, self.year).items() if c.startswith("ZZ Cert")}

	def test_only_academic_components_are_listed(self):
		self.assertEqual(set(self.ours()), ACADEMIC)

	def test_totals_count_only_listed_rows(self):
		total = sum(v["original"] for v in self.ours().values())
		self.assertEqual(total, sum(a for name, _t, _d, a in COMPONENTS if name in ACADEMIC))

	def test_moving_a_component_to_non_academic_hides_it(self):
		# Existing demands keep their copied Demand Type; the certificate follows the component
		component = "ZZ Cert Examination Fee"
		frappe.db.set_value("Fee Component", component, "demand_type", "Non Academic")
		try:
			self.assertNotIn(component, self.ours())
			self.assertEqual(
				frappe.db.get_value("Fee Demand", {"fee_component": component}, "demand_type"), "Academic"
			)
		finally:
			frappe.db.set_value("Fee Component", component, "demand_type", "Academic")
