import frappe
from frappe.tests import IntegrationTestCase

from slcm.campus_support.it_team_home import get_home


class TestITTeamHome(IntegrationTestCase):
	def test_admin_gets_counts(self):
		frappe.set_user("Administrator")
		h = get_home()
		self.assertEqual(h["tiles"]["students"], frappe.db.count("Student Master", {"student_status": "Active"}))
		self.assertIsInstance(h["attention"]["no_rfid"], int)
		self.assertIsNotNone(h["sync"])
		self.assertEqual(set(h["setup"]), {"ID Card Template", "RFID Device", "RFID Device Room Mapping", "Student RFID Card"})

	def test_user_without_access_sees_nothing(self):
		user = "it-home-noaccess@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "No Access", "send_welcome_email": 0}).insert(
				ignore_permissions=True  # test fixture: a user with no roles
			)
		frappe.set_user(user)
		try:
			h = get_home()
		finally:
			frappe.set_user("Administrator")
		self.assertIsNone(h["sync"])
		for group in ("tiles", "attention", "setup"):
			self.assertTrue(all(v is None for v in h[group].values()), group)
