"""Install / migrate steps for portal notifications. Idempotent: runs after every migrate."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from slcm.notifications.constants import CATEGORIES

NOTIFICATION_LOG_FIELDS = [
	{
		"fieldname": "slcm_section",
		"fieldtype": "Section Break",
		"label": "Portal",
		"insert_after": "email_header",
		"collapsible": 1,
	},
	{
		"fieldname": "slcm_portal",
		"fieldtype": "Select",
		"label": "Portal",
		"options": "\nParent\nFaculty\nStudent",
		"insert_after": "slcm_section",
		"read_only": 1,
		"in_standard_filter": 1,
	},
	{
		"fieldname": "slcm_priority",
		"fieldtype": "Select",
		"label": "Priority",
		"options": "\nNormal\nImportant\nUrgent",
		"insert_after": "slcm_portal",
		"read_only": 1,
	},
	{
		"fieldname": "slcm_column",
		"fieldtype": "Column Break",
		"insert_after": "slcm_priority",
	},
	{
		"fieldname": "slcm_push_message",
		"fieldtype": "Link",
		"label": "Portal Push Message",
		"options": "Portal Push Message",
		"insert_after": "slcm_column",
		"read_only": 1,
	},
	{
		"fieldname": "slcm_event_key",
		"fieldtype": "Data",
		"label": "Event Key",
		"insert_after": "slcm_push_message",
		"read_only": 1,
		"description": "One notification per person per event: a repeated event with the same key is skipped.",
	},
	{
		"fieldname": "slcm_dismissed",
		"fieldtype": "Check",
		"label": "Dismissed",
		"insert_after": "slcm_event_key",
		"read_only": 1,
	},
]


def after_migrate():
	try:
		ensure_schema()
		seed_categories()
		ensure_settings()
	except Exception:
		frappe.log_error(title="Portal notifications: setup failed")
		raise


def ensure_schema():
	create_custom_fields({"Notification Log": NOTIFICATION_LOG_FIELDS}, ignore_validate=True, update=True)
	frappe.db.updatedb("Notification Log")
	# The portal feed and unread count: WHERE for_user = ? AND slcm_portal = ? (AND read = 0)
	frappe.db.add_index("Notification Log", ["for_user", "slcm_portal", "`read`"], "slcm_portal_feed_index")
	# One notification per person per event, even when two workers race
	frappe.db.add_unique("Notification Log", ["for_user", "slcm_event_key"], "slcm_event_key_unique")


def seed_categories():
	"""Create missing categories and their Notification Types; keep the admin's switches on
	existing ones but refresh what the code defines (portals, icon, description)."""
	for name, portals, icon, priority, description in CATEGORIES:
		if not frappe.db.exists("Notification Type", name):
			frappe.get_doc({"doctype": "Notification Type", "type_name": name, "enabled": 1}).insert(
				ignore_permissions=True
			)
		values = {
			"icon": icon,
			"description": description,
			"for_parent": int("parent" in portals),
			"for_faculty": int("faculty" in portals),
			"for_student": int("student" in portals),
		}
		if frappe.db.exists("Portal Notification Category", name):
			frappe.db.set_value("Portal Notification Category", name, values, update_modified=False)
		else:
			doc = frappe.new_doc("Portal Notification Category")
			doc.update(
				{"category_name": name, "enabled": 1, "send_push": 1, "default_priority": priority, **values}
			)
			doc.insert(ignore_permissions=True)
	from slcm.notifications.service import clear_category_cache

	clear_category_cache()


def ensure_settings():
	"""Generate the VAPID key pair once, unless site config provides it."""
	from slcm.notifications.webpush import generate_vapid_keys

	if frappe.conf.get("slcm_vapid_public_key"):
		return
	settings = frappe.get_doc("Portal Notification Settings")
	if settings.vapid_public_key and settings.get_password("vapid_private_key", raise_exception=False):
		return
	public, private = generate_vapid_keys()
	settings.vapid_public_key = public
	settings.vapid_private_key = private
	settings.flags.ignore_permissions = True
	settings.save()
