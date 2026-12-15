# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import base64
import os
import zipfile

import frappe
from frappe.tests import IntegrationTestCase

from slcm.slcm.profile_images import export, upload
from slcm.slcm.profile_images.images import ImageError, image_source
from slcm.slcm.profile_images.profiles import get_profile

# 1x1 PNG
PNG = base64.b64decode(
	"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
FACULTY_ID = "PIM-TEST-01"


class TestProfileImages(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.faculty = cls._make_faculty()

	def test_match_photos_by_faculty_id(self):
		rows = upload.match_photos("Faculty", [f"{FACULTY_ID.lower()}.jpg", "PIM-TEST-99.jpg"])
		self.assertEqual(rows[0]["status"], "replace")
		self.assertEqual(rows[0]["record"], self.faculty.name)
		self.assertEqual(rows[1]["status"], "not_found")

	def test_unknown_doctype_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			upload.match_photos("User", ["a.jpg"])

	def test_upload_sets_photo_and_reuses_identical_file(self):
		first = self._upload(PNG)
		second = self._upload(PNG)
		self.assertEqual(first, second)
		self.assertEqual(frappe.db.get_value("Faculty", self.faculty.name, "photo"), first)
		attached = {
			"attached_to_doctype": "Faculty",
			"attached_to_name": self.faculty.name,
			"attached_to_field": "photo",
		}
		self.assertEqual(frappe.db.count("File", attached), 1)

	def test_export_names_images_by_id(self):
		self._upload(PNG)
		events = []
		job = export.ProfileImageExport(get_profile("Faculty"), [self.faculty.name], "t1")
		job._publish = lambda stage, **data: events.append({"stage": stage, **data})
		job.run()
		done = events[-1]
		self.assertEqual((done["stage"], done["exported"], done["failed"]), ("done", 1, 0))
		path = frappe.get_site_path(done["file_url"].lstrip("/"))
		self.addCleanup(os.remove, path)
		with zipfile.ZipFile(path) as zf:
			self.assertIn(f"{job.title}/{FACULTY_ID}.png", zf.namelist())
			self.assertIn("Exported", zf.read(f"{job.title}/export-report.csv").decode())
		file = frappe.get_doc("File", done["file"])
		self.assertEqual((file.is_private, file.folder), (1, "Home/Faculty Profile Images"))
		self.assertTrue(file.content_hash)

	def test_links_to_private_networks_are_refused(self):
		for url in (
			"http://127.0.0.1/a.jpg",
			"http://169.254.169.254/latest",
			"/private/files/../../site_config.json",
		):
			with self.assertRaises(ImageError):
				image_source(url).read()

	@staticmethod
	def _make_faculty():
		photo = frappe.get_doc(
			{"doctype": "File", "file_name": "pim-seed.png", "content": PNG, "is_private": 1}
		).insert(ignore_permissions=True)
		return frappe.get_doc(
			{
				"doctype": "Faculty",
				"faculty_id": FACULTY_ID,
				"first_name": "Profile Image Test",
				"email": "pim-test@example.com",
				"status": "Active",
				"photo": photo.file_url,
			}
		).insert(ignore_permissions=True)

	def _upload(self, content):
		frappe.form_dict.update(doctype="Faculty", docname=self.faculty.name)
		frappe.local.uploaded_file, frappe.local.uploaded_filename = content, f"{FACULTY_ID}.png"
		return upload.upload_profile_image()["file_url"]
