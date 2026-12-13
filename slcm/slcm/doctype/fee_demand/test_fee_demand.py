# Copyright (c) 2026, TFSS and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.model.document import Document
from frappe.tests import IntegrationTestCase, UnitTestCase

# On IntegrationTestCase, the doctype test records and all
# link-field test record dependencies are recursively loaded
# Use these module variables to add/remove to/from that list
EXTRA_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]
IGNORE_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]



class IntegrationTestFeeDemand(IntegrationTestCase):
	"""
	Integration tests for FeeDemand.
	Use this class for testing interactions between multiple components.
	"""

	pass


class UnitTestFeeDemandLinkValidation(UnitTestCase):
	"""The get_invalid_links override must stay call-compatible with every Frappe version (no DB writes)."""

	def test_get_invalid_links_forwards_new_frappe_arguments(self):
		"""Newer Frappe calls get_invalid_links(prefetched=...) from _validate_links. The Fee Demand
		override must pass it through, or every Fee Demand insert (incl. Data Import) fails with a TypeError."""
		base = Document.get_invalid_links
		received = {}

		# stand-in for the newer Frappe base method, which takes a `prefetched` keyword
		def newer_base(self, is_submittable=False, prefetched=None):
			received["prefetched"] = prefetched
			return base(self, is_submittable=is_submittable)

		doc = frappe.new_doc("Fee Demand")
		with patch.object(Document, "get_invalid_links", newer_base):
			invalid_links, cancelled_links = doc.get_invalid_links(prefetched={"marker": 1})

		self.assertEqual(received["prefetched"], {"marker": 1})
		self.assertEqual((invalid_links, cancelled_links), ([], []))

	def test_get_invalid_links_keeps_old_call_styles(self):
		doc = frappe.new_doc("Fee Demand")
		self.assertEqual(doc.get_invalid_links(), ([], []))
		self.assertEqual(doc.get_invalid_links(True), ([], []))
		self.assertEqual(doc.get_invalid_links(is_submittable=True), ([], []))
