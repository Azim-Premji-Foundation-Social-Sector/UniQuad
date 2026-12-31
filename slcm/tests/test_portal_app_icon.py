# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""App Icon of the installable portals, set from the desk (slcm/portal_pwa/icons.py).

Run:  bench --site <site> run-tests --module slcm.tests.test_portal_app_icon

Rules:
  I1  Saving an App Icon generates the six icon files at the right sizes: transparent "any"
      icons, maskable icons with the logo in the safe zone on a solid background, an opaque
      iPhone icon.
  I2  The manifest, the page <head> values and the service worker of that portal use them.
  I3  A new upload gets new URLs (cache busting) and the old set is removed.
  I4  Clearing the App Icon brings back the built-in icons and removes the generated files.
  I5  A file that isn't a usable image (not an image, too small) is refused on save.
  I6  Each portal has its own App Icon.
  I7  A site whose generated files are missing (e.g. restored without files) falls back to the
      built-in icons instead of broken links.
"""

import io
import os
import shutil

import frappe
from frappe.tests import IntegrationTestCase
from PIL import Image

from slcm.faculty_portal import pwa as faculty_pwa
from slcm.parent_portal import pwa as parent_pwa
from slcm.portal_pwa import icons
from slcm.portal_pwa import student as student_pwa

RED = (220, 20, 60, 255)


def _png(width, height, color=RED):
	buf = io.BytesIO()
	Image.new("RGBA", (width, height), color).save(buf, format="PNG")
	return buf.getvalue()


def _upload(content, name="app-icon.png"):
	return frappe.get_doc(
		{"doctype": "File", "file_name": name, "content": content, "is_private": 1}
	).insert(ignore_permissions=True).file_url


def _set_icon(portal, file_url):
	doc = frappe.get_single(icons.SETTINGS[portal])
	doc.pwa_icon = file_url
	doc.save(ignore_permissions=True)


def _disk(url):
	return frappe.get_site_path("public", url.lstrip("/"))


class TestPortalAppIcon(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.before = {p: frappe.db.get_single_value(dt, "pwa_icon") for p, dt in icons.SETTINGS.items()}

	def tearDown(self):
		# Changes roll back per class, files on disk never: put every portal back as it was
		for portal, value in self.before.items():
			frappe.db.set_single_value(icons.SETTINGS[portal], "pwa_icon", value)
			if value:
				icons.sync(portal, value)
			else:
				shutil.rmtree(icons._root(portal), ignore_errors=True)

	# I1
	def test_generates_every_size(self):
		_set_icon("parent", _upload(_png(800, 400)))  # not square on purpose
		folder = icons.icon_dir("parent")
		self.assertRegex(folder, r"^/files/pwa/parent/[0-9a-f]{12}$")
		for name, (size, _kind) in icons.FILES.items():
			with Image.open(_disk(f"{folder}/{name}")) as img:
				self.assertEqual(img.size, (size, size), name)

		with Image.open(_disk(f"{folder}/icon-512.png")) as img:
			self.assertEqual(img.mode, "RGBA")
			self.assertEqual(img.getpixel((256, 5))[3], 0, "transparent margin above a wide logo")
			self.assertEqual(img.getpixel((256, 256)), RED)
		with Image.open(_disk(f"{folder}/maskable-512.png")) as img:
			self.assertEqual(img.getpixel((10, 10)), (255, 255, 255), "solid background outside the safe zone")
			self.assertEqual(img.getpixel((256, 256)), RED[:3])
			self.assertEqual(img.getpixel((256, 150)), (255, 255, 255), "logo kept inside the safe zone")
		with Image.open(_disk(f"{folder}/apple-touch-icon.png")) as img:
			self.assertEqual(img.mode, "RGB", "iOS turns transparency black")

	# I2
	def test_manifest_head_and_worker_use_it(self):
		_set_icon("parent", _upload(_png(512, 512)))
		folder = icons.icon_dir("parent")
		manifest = parent_pwa.build_manifest()
		self.assertEqual({i["src"].rsplit("/", 1)[0] for i in manifest["icons"]}, {folder})
		self.assertEqual(parent_pwa.head_tags()["icon_dir"], folder)
		from slcm.portal_pwa import render_service_worker

		source = render_service_worker("parent", "/parent", "/parent-portal", parent_pwa.icon_dir(), "Parent Portal", "#920C24")
		self.assertIn(folder, source)

	# I3
	def test_new_upload_replaces_the_old_set(self):
		_set_icon("parent", _upload(_png(512, 512), "first.png"))
		first = icons.icon_dir("parent")
		_set_icon("parent", _upload(_png(600, 600, (0, 90, 200, 255)), "second.png"))
		second = icons.icon_dir("parent")
		self.assertNotEqual(first, second)
		self.assertFalse(os.path.exists(_disk(first)))
		with Image.open(_disk(f"{second}/icon-192.png")) as img:
			self.assertEqual(img.getpixel((96, 96)), (0, 90, 200, 255))

	# I4
	def test_clearing_restores_the_built_in_icons(self):
		_set_icon("parent", _upload(_png(512, 512)))
		self.assertTrue(icons.icon_dir("parent").startswith("/files/"))
		_set_icon("parent", None)
		self.assertEqual(icons.icon_dir("parent"), "/assets/slcm/pwa/parent")
		self.assertFalse(os.path.exists(icons._root("parent")))

	# I5
	def test_unusable_files_are_refused(self):
		not_image = _upload(b"just some text", "notes.png")
		with self.assertRaisesRegex(frappe.ValidationError, "PNG, JPG or WebP"):
			_set_icon("parent", not_image)
		with self.assertRaisesRegex(frappe.ValidationError, "at least 192"):
			_set_icon("parent", _upload(_png(100, 100), "tiny.png"))
		self.assertEqual(icons.icon_dir("parent"), "/assets/slcm/pwa/parent")

	# I6
	def test_each_portal_has_its_own_icon(self):
		_set_icon("student", _upload(_png(512, 512), "student.png"))
		self.assertTrue(student_pwa.build_manifest()["icons"][0]["src"].startswith("/files/pwa/student/"))
		self.assertTrue(faculty_pwa.build_manifest()["icons"][0]["src"].startswith(self._expected("faculty")))
		self.assertTrue(parent_pwa.build_manifest()["icons"][0]["src"].startswith(self._expected("parent")))
		_set_icon("faculty", _upload(_png(512, 512), "faculty.png"))
		self.assertTrue(faculty_pwa.head_tags()["icon_dir"].startswith("/files/pwa/faculty/"))

	# I7
	def test_missing_files_fall_back(self):
		_set_icon("parent", _upload(_png(512, 512)))
		shutil.rmtree(icons._root("parent"))
		self.assertEqual(icons.icon_dir("parent"), "/assets/slcm/pwa/parent")

	def _expected(self, portal):
		return "/files/" if self.before[portal] else "/assets/slcm/pwa/"
