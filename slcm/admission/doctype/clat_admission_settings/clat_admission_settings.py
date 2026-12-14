# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class CLATAdmissionSettings(Document):
	# fee structures, per-programme mails and links are on each CLAT Programme
	def validate(self):
		self._validate_gateway()
		self._validate_e_receipt_remarks()

	def _validate_e_receipt_remarks(self):
		"""Refuse a remarks template that can't be read, so a receipt never prints a broken one."""
		template = (self.e_receipt_remarks or "").strip()
		if not template:
			return
		from jinja2 import TemplateSyntaxError

		try:
			frappe.get_jenv().parse(template)
		except TemplateSyntaxError as e:
			frappe.throw(
				_("E-Receipt Remarks: the template has a mistake on line {0}: {1}").format(
					e.lineno, e.message
				)
			)

	def _validate_gateway(self):
		from slcm.slcm.fee.payment_gateway import EASEBUZZ, RAZORPAY, is_ready

		self.payment_gateway = self.payment_gateway or RAZORPAY
		# candidates get a Pay button for this gateway: refuse one that cannot take a payment yet
		if self.has_value_changed("payment_gateway") and not is_ready(self.payment_gateway):
			frappe.throw(
				_(
					"{0} is not set up for online payment yet: enable it and add its keys in {1} first."
				).format(
					self.payment_gateway,
					_("Easebuzz Settings") if self.payment_gateway == EASEBUZZ else _("Razorpay Settings"),
				)
			)
