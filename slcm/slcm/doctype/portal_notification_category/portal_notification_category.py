# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class PortalNotificationCategory(Document):
	"""One kind of portal notification. Created from code (slcm.notifications.setup); admins only
	switch it on or off, turn its push off or hide its text on the lock screen."""

	def on_update(self):
		from slcm.notifications.service import clear_category_cache

		clear_category_cache()

	def on_trash(self):
		if not (frappe.flags.in_migrate or frappe.flags.in_patch):
			frappe.throw(_("Categories are fired by SLCM code and can't be deleted. Untick Enabled instead."))
