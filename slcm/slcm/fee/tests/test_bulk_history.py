"""Bulk Upload History: downloading the rows a fee bulk upload could not import."""

import json

import frappe
from frappe.core.doctype.data_import.importer import create_import_log
from frappe.tests import IntegrationTestCase
from frappe.utils.file_manager import save_file

from slcm.slcm.fee.bulk_history import download_failed_rows, get_history

CSV = (
	"Student,Fee Component,Original Amount,Demand Date,Due Date,Description\n"
	"STUD-X-1,COMP-X,100,2026-12-01,2026-12-31,good row\n"
	"STUD-X-2,COMP-X,200,2026-12-01,2026-12-31,bad row\n"
)


def _make_import(reference_doctype="Fee Demand", csv=CSV):
	di = frappe.get_doc(
		{
			"doctype": "Data Import",
			"reference_doctype": reference_doctype,
			"import_type": "Insert New Records",
		}
	).insert()
	f = save_file(
		"test_bulk_history.csv", csv.encode(), "Data Import", di.name, is_private=1, df="import_file"
	)
	di.db_set("import_file", f.file_url)
	return di


def _log(di, row, success, messages=None, exception=None):
	create_import_log(
		di.name,
		row,
		{
			"success": success,
			"row_indexes": [row],
			"docname": "FD-X" if success else None,
			"messages": messages or [],
			"exception": exception,
		},
	)


def _sheets():
	"""(Failed Rows values, Summary values, active sheet title) of the downloaded workbook."""
	from io import BytesIO

	from openpyxl import load_workbook

	assert frappe.response["type"] == "binary"
	assert frappe.response["filename"].endswith(".xlsx")
	wb = load_workbook(BytesIO(frappe.response["filecontent"]))
	rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
	summary = [list(r) for r in wb.worksheets[1].iter_rows(values_only=True)]
	return rows, summary, wb.active.title


class TestBulkHistoryFailedRows(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.local.response = frappe._dict()

	def tearDown(self):
		frappe.set_user("Administrator")

	@classmethod
	def tearDownClass(cls):
		# The database rolls back, the files saved on disk stay: remove this test's sample files no File points to.
		import glob
		import os

		super().tearDownClass()
		for path in glob.glob(frappe.get_site_path("private", "files", "test_bulk_history*.csv")):
			if not frappe.db.exists("File", {"file_url": "/private/files/" + os.path.basename(path)}):
				os.remove(path)

	def test_failed_rows_workbook_has_only_failed_rows_and_readable_error(self):
		di = _make_import()
		_log(di, 2, 1)
		_log(di, 3, 0, messages=[{"message": "<b>Academic Year</b> is required", "indicator": "red"}])
		di.db_set("status", "Partial Success")

		row = next(h for h in get_history() if h.name == di.name)
		self.assertEqual(row.failed, 1)

		download_failed_rows(di.name)
		rows, summary, active = _sheets()
		self.assertEqual(active, "Failed Rows", "Data Import reads the active sheet")
		self.assertEqual(
			rows[0],
			[
				"Row No.",
				"Import Error",
				"Student",
				"Fee Component",
				"Original Amount",
				"Demand Date",
				"Due Date",
				"Description",
			],
		)
		self.assertEqual(len(rows), 2, "only the failed row is exported")
		self.assertEqual(rows[1][:3], [3, "Academic Year is required", "STUD-X-2"])

		facts = {r[0]: r[1] for r in summary if r[0]}
		self.assertEqual((facts["Imported"], facts["Failed"], facts["Rows in file"]), (1, 1, 2))
		self.assertIn(["Academic Year is required", 1, "3"], summary)

	def test_error_text_without_messages(self):
		di = _make_import()
		_log(
			di,
			2,
			0,
			exception="Traceback (most recent call last):\n  ...\nfrappe.exceptions.LinkValidationError: Bad link",
		)
		_log(di, 3, 0, messages=json.dumps([]))
		di.db_set("status", "Error")

		download_failed_rows(di.name)
		rows, _summary, _active = _sheets()
		self.assertEqual(len(rows), 3)
		self.assertEqual(rows[1][1], "Bad link", "a Frappe exception keeps just its message")
		self.assertEqual(rows[2][1], "Unknown error")

	def test_code_error_is_flagged_as_system_error(self):
		di = _make_import()
		_log(
			di,
			2,
			0,
			exception="Traceback ...\nTypeError: FeeDemand.get_invalid_links() got an unexpected keyword argument 'prefetched'",
		)
		download_failed_rows(di.name)
		rows, _summary, _active = _sheets()
		self.assertTrue(rows[1][1].startswith("System error, not a problem in this row"))
		self.assertIn("TypeError", rows[1][1])

	def test_formula_like_values_stay_text(self):
		di = _make_import(csv='Student,Description\nSTUD-X-1,=HYPERLINK("http://x")\n')
		_log(di, 2, 0, messages=[{"message": "=1+1"}])
		download_failed_rows(di.name)
		from io import BytesIO

		from openpyxl import load_workbook

		ws = load_workbook(BytesIO(frappe.response["filecontent"])).worksheets[0]
		self.assertEqual(ws["B2"].data_type, "s")
		self.assertEqual(ws["D2"].data_type, "s")

	def test_rejects_imports_without_failures_or_outside_fees(self):
		di = _make_import()
		_log(di, 2, 1)
		with self.assertRaises(frappe.ValidationError):
			download_failed_rows(di.name)

		other = _make_import(reference_doctype="Fee Component", csv="Component Name\nx\n")
		_log(other, 2, 0, messages=[{"message": "nope"}])
		with self.assertRaises(frappe.ValidationError):
			download_failed_rows(other.name)

	def test_needs_read_access_on_the_data_import(self):
		di = _make_import()
		_log(di, 3, 0, messages=[{"message": "bad"}])
		email = "bulk.history.acct@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{"doctype": "User", "email": email, "first_name": "Bulk", "send_welcome_email": 0}
			).insert().add_roles("Accounts User")
		frappe.set_user(email)
		self.assertFalse(frappe.has_permission("Data Import", "read"))
		with self.assertRaises(frappe.PermissionError):
			download_failed_rows(di.name)
