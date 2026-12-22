# Module / Role Profiles shipped by SLCM are synced from after_migrate, only when changed.
# Regression: as fixtures they were re-saved on every migrate; each save locks the profile until a
# worker runs "update all users", so a second migrate without a worker stopped with
# DocumentLockedError.
#   bench --site slcm.local run-tests --module slcm.setup.profiles.test_sync
import os
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import file_lock

from slcm.setup.profiles import sync

ROLE_PROFILE = "slcm_Student"
TESTED = (("Role Profile", ROLE_PROFILE), ("Module Profile", "PACE"))


class TestProfileSync(IntegrationTestCase):
	def setUp(self):
		self.locked = []
		# start from no lock on the profiles under test; a site without a worker may still hold one
		# from its last migrate: set it aside and put it back after the test
		self.held = [d for d in TESTED if file_lock.lock_exists(frappe.get_doc(*d).get_signature())]
		for d in self.held:
			frappe.get_doc(*d).unlock()
		sync.sync()  # one rollback per class: put back what an earlier test removed

	def tearDown(self):
		for doc in self.locked:
			doc.unlock()
		for d in self.held:
			frappe.get_doc(*d).lock()

	def _lock(self, doctype, name):
		doc = frappe.get_doc(doctype, name)
		doc.lock()
		self.locked.append(doc)
		return doc

	def _roles(self, name):
		return set(frappe.get_all("Has Role", {"parenttype": "Role Profile", "parent": name}, pluck="role"))

	def test_profiles_are_not_fixtures(self):
		fixtures = frappe.get_app_path("slcm", "fixtures")
		for f in ("module_profile.json", "role_profile.json"):
			self.assertFalse(os.path.exists(os.path.join(fixtures, f)), f)
		hooked = {
			(d if isinstance(d, str) else d.get("doctype"))
			for d in frappe.get_hooks("fixtures", app_name="slcm")
		}
		self.assertFalse(hooked & {"Module Profile", "Role Profile"})
		self.assertIn("slcm.setup.profiles.sync.sync", frappe.get_hooks("after_migrate", app_name="slcm"))

	def test_unchanged_profile_is_not_saved_even_when_locked(self):
		# the bug: a profile still locked from the last migrate stopped this one
		for doctype, name in TESTED:
			before = frappe.db.get_value(doctype, name, "modified")
			self._lock(doctype, name)
			sync.sync()  # no DocumentLockedError
			self.assertEqual(frappe.db.get_value(doctype, name, "modified"), before)

	def test_changed_profile_is_restored(self):
		shipped = self._roles(ROLE_PROFILE)
		self.assertTrue(shipped)
		frappe.db.delete("Has Role", {"parenttype": "Role Profile", "parent": ROLE_PROFILE})
		sync.sync()
		self.assertEqual(self._roles(ROLE_PROFILE), shipped)

	def test_changed_but_locked_profile_waits_for_the_next_migrate(self):
		frappe.db.delete("Has Role", {"parenttype": "Role Profile", "parent": ROLE_PROFILE})
		self._lock("Role Profile", ROLE_PROFILE)
		sync.sync()  # no DocumentLockedError; the other profiles still sync
		self.assertEqual(self._roles(ROLE_PROFILE), set())

	def test_missing_profile_is_created(self):
		name = "slcm_Test Shipped Profile"
		extra = {"doctype": "Role Profile", "name": name, "role_profile": name, "roles": [{"role": "Guest"}]}
		load = sync._load
		with patch.object(sync, "_load", lambda dt: load(dt) + ([extra] if dt == "Role Profile" else [])):
			sync.sync()
		self.assertEqual(self._roles(name), {"Guest"})
