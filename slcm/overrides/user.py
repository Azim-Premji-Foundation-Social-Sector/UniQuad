"""Mixins for core Frappe DocTypes (wired via extend_doctype_class in hooks.py)."""

import frappe
from frappe import _
from frappe.core.doctype.user.user import _update_password
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint

ALERT_SETTING = "send_password_change_alert"

# System Settings > Password tab; off by default, so admin-set passwords stay quiet
ALERT_FIELD = {
	"fieldname": ALERT_SETTING,
	"fieldtype": "Check",
	"label": "Send Security Alert Email on Password Change",
	"insert_after": "logout_on_password_reset",
	"default": "0",
	"description": 'Email users "Security Alert: Your password has been changed" whenever their '
	"password is changed. When unticked, only the password is updated.",
}


class UserSecurityAlertMixin:
	def set_new_password(self, new_password=None):
		"""Send Frappe's "Security Alert: Your password has been changed" email only when
		System Settings > Password > Send Security Alert Email on Password Change is ticked."""
		if security_alert_enabled():
			return super().set_new_password(new_password)

		if not new_password or self.flags.in_insert:
			return

		_update_password(user=self.name, pwd=new_password, logout_all_sessions=self.logout_all_sessions)
		if frappe.session.user != self.name:
			self._notify_changed_by_other()

	def _notify_changed_by_other(self):
		"""The in-app alert core sends alongside the email; it stays even without the email."""
		from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
		from frappe.utils import get_fullname

		enqueue_create_notification(
			[self.name],
			{
				"type": "Alert",
				"document_type": "User",
				"document_name": self.name,
				"from_user": frappe.session.user,
				"subject": _("Your password was changed by {0}").format(get_fullname(frappe.session.user)),
			},
		)


def security_alert_enabled() -> bool:
	# the field is added by after_migrate / after_install: a site that has not run them yet has no
	# field, and reading it would throw on every password change, so the alert counts as off
	if not frappe.get_meta("System Settings").has_field(ALERT_SETTING):
		return False
	return bool(cint(frappe.db.get_single_value("System Settings", ALERT_SETTING)))


def ensure_settings_field():
	"""after_migrate: add the System Settings check (kept out of the custom_field fixture,
	which a site without ERPNext skips as a whole)."""
	create_custom_fields({"System Settings": [ALERT_FIELD]}, ignore_validate=True, update=True)
