# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class PortalPushDeliveryLog(Document):
	@staticmethod
	def clear_old_logs(days=30):
		from frappe.query_builder import Interval
		from frappe.query_builder.functions import Now

		table = frappe.qb.DocType("Portal Push Delivery Log")
		frappe.db.delete(table, filters=(table.creation < (Now() - Interval(days=days))))
