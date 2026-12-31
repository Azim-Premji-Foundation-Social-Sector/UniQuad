"""Checks that keep `bench install-app slcm` working on a brand-new site.

Frappe saves every Single DocType with its defaults while installing (installer.init_singles).
A Link default must then already exist, or the whole install stops with "Could not find ...".
"""

import glob
import json
import os

import frappe
from frappe.tests import IntegrationTestCase

# Link targets whose default records exist on a fresh site: shipped by Frappe (Currency)
# or by slcm's own fixtures (Role, synced before the singles are saved).
SAFE_LINK_TARGETS = {"Currency", "Role"}


def _single_link_defaults():
	root = frappe.get_app_path("slcm")
	for path in glob.glob(os.path.join(root, "**", "doctype", "*", "*.json"), recursive=True):
		with open(path) as f:
			try:
				meta = json.load(f)
			except ValueError:
				continue
		if not isinstance(meta, dict) or meta.get("doctype") != "DocType" or not meta.get("issingle"):
			continue
		for df in meta.get("fields") or []:
			if df.get("fieldtype") == "Link" and df.get("default"):
				yield meta["name"], df["fieldname"], df.get("options"), df["default"]


class TestFreshInstall(IntegrationTestCase):
	def test_single_link_defaults_exist_on_a_fresh_site(self):
		bad = [
			f"{dt}.{field} -> {target} {default!r}"
			for dt, field, target, default in _single_link_defaults()
			if target not in SAFE_LINK_TARGETS
		]
		self.assertEqual(bad, [], "Single DocType Link defaults that break install-app on a new site")

	def test_fixture_workspaces_have_free_routes(self):
		# Migrate skips validate_route_conflict, install-app doesn't: a fixture workspace titled
		# like a DocType or Page (e.g. "Test" vs the "test" DocType) stops a new site's install
		from frappe.desk.utils import slug

		with open(frappe.get_app_path("slcm", "fixtures", "workspace.json")) as f:
			workspaces = json.load(f)
		taken = {slug(name) for dt in ("DocType", "Page") for name in frappe.get_all(dt, pluck="name")}
		clashes = [w["name"] for w in workspaces if slug(w.get("title") or w["name"]) in taken]
		self.assertEqual(clashes, [], "Fixture workspaces whose route is already taken")

	def test_notification_setup_runs_on_install(self):
		# Not only after migrate: a fresh site needs the Notification Log fields, categories and keys
		hooks = frappe.get_hooks("after_install", app_name="slcm")
		self.assertIn("slcm.notifications.setup.after_migrate", hooks)
