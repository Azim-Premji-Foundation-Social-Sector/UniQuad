# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class CLATAdmissionSettings(Document):
	# fee structures, per-programme mails and links are on each CLAT Programme
	def validate(self):
		self._validate_gateway()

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
