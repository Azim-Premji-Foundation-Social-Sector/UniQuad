# Copyright (c) 2026, TFSS and Contributors
# See license.txt

import unittest
from unittest.mock import patch

import frappe

from slcm.slcm.doctype.fee_receipt.fee_receipt import (
	get_fee_receipt_print_context,
	resolve_receipt_description,
)


class TestFeeReceiptPrintContext(unittest.TestCase):
	"""
	Integration tests for FeeReceipt.
	Use this class for testing interactions between multiple components.
	"""

	def test_particulars_prefers_fee_component_then_description_else_dash(self):
		demands = {
			"FD-1": frappe._dict(name="FD-1", fee_component="Tuition and Facilities Fee", description="AY 2026-27 Fee"),
		}
		receipt = frappe._dict(
			doctype="Fee Receipt",
			description="",
			demands_paid=[
				frappe._dict(fee_demand="FD-1", description="AY 2026-27 Fee", amount=1000),
				frappe._dict(fee_demand=None, description="Manual Charge", amount=250),
				frappe._dict(fee_demand=None, description="", amount=100),
			],
		)
		with patch("slcm.slcm.doctype.fee_receipt.fee_receipt._fetch_demands_meta", return_value=demands):
			ctx = get_fee_receipt_print_context(receipt)

		self.assertEqual(
			ctx["rows"],
			[
				{"particulars": "Tuition and Facilities Fee", "amount": 1000.0},
				{"particulars": "Manual Charge", "amount": 250.0},
				{"particulars": "-", "amount": 100.0},
			],
		)
		self.assertEqual(ctx["description"], "AY 2026-27 Fee")

	def test_fee_payment_uses_stored_receipt_description_and_falls_back(self):
		demands = {
			"FD-2": frappe._dict(name="FD-2", fee_component="Housing Fee", description="Hostel AY 2026-27"),
		}
		fp = frappe._dict(
			doctype="Fee Payment",
			payment_demands=[frappe._dict(fee_demand="FD-2", demand_description="Hostel AY 2026-27", amount_allocated=5000)],
		)
		fr = frappe._dict(doctype="Fee Receipt", description="Stored Hostel Description")

		with patch("slcm.slcm.doctype.fee_receipt.fee_receipt._fetch_demands_meta", return_value=demands):
			ctx = get_fee_receipt_print_context(fp, fr)
			self.assertEqual(ctx["rows"], [{"particulars": "Housing Fee", "amount": 5000.0}])
			self.assertEqual(ctx["description"], "Stored Hostel Description")

			ctx_no_stored = get_fee_receipt_print_context(fp, frappe._dict(doctype="Fee Receipt", description=""))
			self.assertEqual(ctx_no_stored["description"], "Hostel AY 2026-27")

	def test_resolve_receipt_description_deduplicates_in_order(self):
		demands = {
			"FD-1": frappe._dict(name="FD-1", description="Term 1 Fee"),
			"FD-2": frappe._dict(name="FD-2", description="Term 1 Fee"),
			"FD-3": frappe._dict(name="FD-3", description="Hostel Fee"),
		}
		self.assertEqual(
			resolve_receipt_description(["FD-1", "FD-2", "FD-3"], demands_meta=demands),
			"Term 1 Fee, Hostel Fee",
		)
