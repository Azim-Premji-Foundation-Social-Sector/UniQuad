"""System Settings > Send Security Alert Email on Password Change.

Ticked: Frappe's "Security Alert: Your password has been changed" email goes out as before.
Unticked (the default): the password still changes, but no email is sent, whoever changes it.

Changing a password logs the user out, which commits, so the IntegrationTestCase rollback
cannot undo it: the test user, its queued emails and the setting are restored (and committed) here.

Run: bench --site <site> run-tests --module slcm.tests.test_password_change_alert
"""

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase
from frappe.utils.password import check_password

from slcm.overrides.user import ALERT_SETTING, security_alert_enabled

SUBJECT = "Security Alert: Your password has been changed."
EMAIL = "zz-pwd-alert@example.com"
NEW_PASSWORD = "New-pass-4821!"


def commit():
	frappe.db.commit()  # nosemgrep: frappe-manual-commit


class TestPasswordChangeAlert(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		if not frappe.db.exists("Email Account", {"default_outgoing": 1, "awaiting_password": 0}):
			self.skipTest("Frappe only sends the alert when a default outgoing Email Account exists")
		saved = frappe.db.get_single_value("System Settings", ALERT_SETTING)
		self.cleanup()
		self.addCleanup(self.cleanup)
		self.addCleanup(self.set_alert, saved)
		frappe.get_doc(
			{
				"doctype": "User",
				"email": EMAIL,
				"first_name": "Alert",
				"send_welcome_email": 0,
				"new_password": "Old-pass-4821!",
			}
		).insert(ignore_permissions=True)

	def test_no_email_when_unticked(self):
		self.set_alert(0)
		self.change_password()
		self.assertEqual(self.alerts(), 0)
		self.assertEqual(check_password(EMAIL, NEW_PASSWORD, delete_tracker_cache=False), EMAIL)

	def test_email_when_ticked(self):
		self.set_alert(1)
		self.change_password()
		self.assertEqual(self.alerts(), 1)
		self.assertEqual(check_password(EMAIL, NEW_PASSWORD, delete_tracker_cache=False), EMAIL)

	def test_own_change_follows_the_setting_too(self):
		self.set_alert(0)
		self.change_password(as_user=EMAIL)
		self.assertEqual(self.alerts(), 0)

	def test_new_user_never_gets_the_alert(self):
		# setUp created the user with a password; core never alerts on insert
		self.assertEqual(self.alerts(), 0)

	def set_alert(self, value):
		frappe.db.set_single_value("System Settings", ALERT_SETTING, value)
		commit()

	def change_password(self, as_user="Administrator"):
		frappe.set_user(as_user)
		try:
			user = frappe.get_doc("User", EMAIL)
			user.new_password = NEW_PASSWORD
			user.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")

	def alerts(self):
		return len(self.alert_queue())

	def alert_queue(self):
		mine = frappe.get_all("Email Queue Recipient", {"recipient": EMAIL}, pluck="parent")
		if not mine:
			return []
		return frappe.get_all(
			"Email Queue", {"name": ["in", mine], "message": ["like", f"%{SUBJECT}%"]}, pluck="name"
		)

	def cleanup(self):
		for name in self.alert_queue():
			frappe.delete_doc("Email Queue", name, force=True, ignore_permissions=True)
		frappe.delete_doc_if_exists("User", EMAIL, force=True)
		commit()


class TestAlertSettingMissing(UnitTestCase):
	def test_site_without_the_field_counts_the_alert_as_off(self):
		# a fresh install (CI) or a site not migrated since this update has no such field on System
		# Settings; reading it threw "Field ... does not exist" on every User password save
		meta = MagicMock()
		meta.has_field.return_value = False
		missing = frappe.ValidationError(f"Field {ALERT_SETTING} does not exist on System Settings")
		with (
			patch("slcm.overrides.user.frappe.get_meta", return_value=meta),
			patch("slcm.overrides.user.frappe.db.get_single_value", side_effect=missing),
		):
			self.assertFalse(security_alert_enabled())
