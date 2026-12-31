# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Public documents of the CLAT portal (slcm.admission.clat.public_documents): the login page's
Documents & notices card and Helpdesk → Useful links."""

import base64
import json

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.clat import public_documents as pd
from slcm.admission.clat.defaults import apply_defaults
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	IGNORE_TEST_RECORD_DEPENDENCIES,  # read by the test runner
	PDF,
	cleanup_test_data,
	make_round,
)

SETTINGS = "CLAT Admission Settings"
PDF_BYTES = base64.b64decode(PDF.split(",", 1)[1])


def _pdf(tag: str) -> bytes:
	"""A valid PDF with distinct bytes (Frappe gives files with the same content the same URL)."""
	return PDF_BYTES + f"%{tag}\n".encode()


def _file(name: str, content: bytes, private: int = 0, **attached) -> str:
	return (
		frappe.get_doc(
			{"doctype": "File", "file_name": name, "content": content, "is_private": private, **attached}
		)
		.insert(ignore_permissions=True)
		.file_url
	)


def _download(doc_id: str) -> bytes:
	frappe.local.response = frappe._dict()
	pd.download_public_document(doc_id)
	return frappe.local.response.filecontent


class TestCLATPortalDocuments(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		apply_defaults()
		if not frappe.db.get_value("Programme", {}, "name"):
			raise cls.skipTest(cls, "needs at least one Programme")
		# the site's own rows, put back afterwards (the cleanup commits)
		cls.saved_rows = [
			{
				k: r.get(k)
				for k in ("title", "file", "programme_level", "show_on_portal", "sort_order", "description")
			}
			for r in frappe.get_doc(SETTINGS).get("portal_documents") or []
		]

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		s = frappe.get_doc(SETTINGS)
		s.set("portal_documents", [])
		for row in cls.saved_rows:
			s.append("portal_documents", row)
		s.save()
		cleanup_test_data()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		attach = {"attached_to_doctype": SETTINGS, "attached_to_name": SETTINGS}
		self.faq = _file("e2e_faq.pdf", _pdf("faq"), **attach)
		self.ug = _file("e2e_ug_brochure.pdf", _pdf("ug"), private=1, **attach)
		self.pg = _file("e2e_pg_fees.pdf", _pdf("pg"), **attach)
		self.hidden = _file("e2e_hidden.pdf", _pdf("hidden"), **attach)
		s = frappe.get_doc(SETTINGS)
		s.set("portal_documents", [])
		for title, url, level, show, order in (
			("PG fee structure", self.pg, "PG", 1, 3),
			("FAQs", self.faq, "All", 1, 1),
			("UG brochure", self.ug, "UG", 1, 2),
			("Draft notice", self.hidden, "All", 0, 0),
		):
			s.append(
				"portal_documents",
				{
					"title": title,
					"file": url,
					"programme_level": level,
					"show_on_portal": show,
					"sort_order": order,
				},
			)
		s.save()
		self.rows = {r.title: r.name for r in s.portal_documents}
		frappe.set_user("Guest")  # the login page is public

	def tearDown(self):
		frappe.set_user("Administrator")

	def _round(self, status: str, level: str = "UG"):
		frappe.set_user("Administrator")
		r = make_round(round_title=f"_Test CLAT {self._testMethodName} {status}")
		url = _file(
			f"e2e_notification_{status}.pdf",
			_pdf("notice"),
			attached_to_doctype="CLAT Admission Round",
			attached_to_name=r.name,
		)
		frappe.db.set_value(
			"CLAT Admission Round",
			r.name,
			{
				"status": status,
				"notification": url,
				"notification_date": "2026-12-01",
				"programme_level": level,
			},
		)
		frappe.set_user("Guest")
		return r.name

	def _ids(self, level=None):
		return [d["id"] for d in pd.list_public_documents(level) if d["id"].startswith("doc:")]

	def test_shown_rows_in_order_without_file_paths(self):
		docs = [d for d in pd.list_public_documents() if d["id"].startswith("doc:")]
		self.assertEqual([d["title"] for d in docs], ["FAQs", "UG brochure", "PG fee structure"])
		self.assertEqual(docs[0]["file_type"], "pdf")
		text = json.dumps(docs, default=str)
		for url in (self.faq, self.ug, self.pg, self.hidden):
			self.assertNotIn(url, text)
		self.assertNotIn("/files/", text)

	def test_level_filter(self):
		def titles(level):
			return [d["title"] for d in pd.list_public_documents(level) if d["id"].startswith("doc:")]

		self.assertEqual(titles("UG"), ["FAQs", "UG brochure"])
		self.assertEqual(titles("PG"), ["FAQs", "PG fee structure"])
		self.assertEqual(titles("All"), ["FAQs", "UG brochure", "PG fee structure"])
		with self.assertRaises(frappe.ValidationError):
			pd.list_public_documents("PhD")

	def test_hidden_row_is_not_listed_or_downloadable(self):
		hidden = f"doc:{self.rows['Draft notice']}"
		self.assertNotIn(hidden, self._ids())
		with self.assertRaises(frappe.DoesNotExistError):
			_download(hidden)

	def test_shown_files_download_public_and_private(self):
		self.assertEqual(_download(f"doc:{self.rows['FAQs']}"), _pdf("faq"))
		self.assertEqual(frappe.local.response.filename, "FAQs.pdf")
		self.assertEqual(_download(f"doc:{self.rows['UG brochure']}"), _pdf("ug"))  # a private file

	def test_active_round_notification_listed_and_downloadable(self):
		name = self._round("Active", "PG")
		notes = [d for d in pd.list_public_documents("PG") if d["id"] == f"round:{name}"]
		self.assertEqual(len(notes), 1)
		self.assertEqual(notes[0]["title"], f"Admission Notification \u2013 {name}")
		self.assertEqual(str(notes[0]["date"]), "2026-12-01")
		self.assertNotIn(f"round:{name}", [d["id"] for d in pd.list_public_documents("UG")])
		self.assertEqual(_download(f"round:{name}"), _pdf("notice"))

	def test_non_active_round_notification_refused(self):
		for status in ("Draft", "Closed"):
			name = self._round(status)
			self.assertNotIn(f"round:{name}", [d["id"] for d in pd.list_public_documents()])
			with self.assertRaises(frappe.DoesNotExistError):
				_download(f"round:{name}")

	def test_unknown_or_malformed_id_refused(self):
		for bad in ("", "doc:nope", "round:nope", "file:" + self.faq, self.faq, "x" * 500, "doc"):
			with self.assertRaises(frappe.DoesNotExistError, msg=bad):
				_download(bad)


class TestCLATCleanupKeepsSiteFiles(IntegrationTestCase):
	"""Regression: with no test candidates, cleanup_test_data filtered on attached_to_name in [""]
	and deleted every unattached File (and folder) of the site permanently."""

	def test_cleanup_without_test_candidates_keeps_unattached_files(self):
		frappe.set_user("Administrator")
		url = _file("e2e_unattached_keep.pdf", _pdf("keep"))
		name = frappe.db.get_value("File", {"file_url": url}, "name")
		frappe.db.commit()  # nosemgrep: frappe-manual-commit -- the cleanup commits too; the file must be real
		try:
			self.assertFalse(
				frappe.get_all("CLAT Admission Candidate", {"admission_round": ["like", "_Test CLAT%"]})
			)
			cleanup_test_data()
			self.assertTrue(frappe.db.exists("File", name))
		finally:
			frappe.delete_doc("File", name, force=1, ignore_permissions=True, delete_permanently=True)
			frappe.db.commit()  # nosemgrep: frappe-manual-commit -- remove the committed test file
