# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class PortalNotificationSettings(Document):
	def validate(self):
		subject = (self.vapid_subject or "").strip()
		if subject and not subject.startswith(("mailto:", "https://")):
			frappe.throw(_("Contact for push services must start with mailto: or https://"))
		if self.max_push_per_user_per_hour is not None and self.max_push_per_user_per_hour < 1:
			self.max_push_per_user_per_hour = 30

	def on_update(self):
		frappe.clear_document_cache(self.doctype, self.name)


@frappe.whitelist(methods=["POST"])
def regenerate_vapid_keys() -> dict:
	"""New VAPID key pair. Every existing device subscription was made for the old public key
	and stops working, so they are marked Expired; people turn push on again on their devices."""
	# Hardcoded on purpose: replacing the keys cuts off push for every device (admin-only action).
	frappe.only_for("System Manager")
	from slcm.notifications.webpush import generate_vapid_keys

	if frappe.conf.get("slcm_vapid_public_key"):
		frappe.throw(_("The keys come from site config (slcm_vapid_*). Change them there."))
	public, private = generate_vapid_keys()
	settings = frappe.get_doc("Portal Notification Settings")
	settings.vapid_public_key = public
	settings.vapid_private_key = private
	settings.save()
	expired = frappe.db.count("Portal Push Subscription", {"status": "Active"})
	frappe.db.set_value("Portal Push Subscription", {"status": "Active"}, "status", "Expired")
	return {"expired": expired}
