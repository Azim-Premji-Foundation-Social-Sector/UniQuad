# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class PortalPushSubscription(Document):
	"""A device that receives push for one portal. Created and removed by its owner through
	slcm.api.portal_notifications; admins can only disable (Revoked) or delete it."""

	pass
