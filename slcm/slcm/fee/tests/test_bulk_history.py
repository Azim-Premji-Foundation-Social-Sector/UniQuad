"""Bulk Upload History: downloading the rows a fee bulk upload could not import."""

import json

import frappe
from frappe.core.doctype.data_import.importer import create_import_log
from frappe.tests import IntegrationTestCase
from frappe.utils.csvutils import read_csv_content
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


class TestBulkHistoryFailedRows(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.local.response = frappe._dict()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_failed_rows_csv_has_only_failed_rows_and_readable_error(self):
		di = _make_import()
		_log(di, 2, 1)
		_log(di, 3, 0, messages=[{"message": "<b>Academic Year</b> is required", "indicator": "red"}])
		di.db_set("status", "Partial Success")

		row = next(h for h in get_history() if h.name == di.name)
		self.assertEqual(row.failed, 1)

		download_failed_rows(di.name)
		self.assertEqual(frappe.response["type"], "csv")
		rows = read_csv_content(frappe.response["result"])
		self.assertEqual(rows[0][-1], "Import Error")
		self.assertEqual(
			rows[0][:-1],
			["Student", "Fee Component", "Original Amount", "Demand Date", "Due Date", "Description"],
		)
		self.assertEqual(len(rows), 2, "only the failed row is exported")
		self.assertEqual(rows[1][0], "STUD-X-2")
		self.assertEqual(rows[1][-1], "Academic Year is required")

	def test_error_falls_back_to_traceback_last_line(self):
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
		rows = read_csv_content(frappe.response["result"])
		self.assertEqual(len(rows), 3)
		self.assertEqual(rows[1][-1], "frappe.exceptions.LinkValidationError: Bad link")
		self.assertEqual(rows[2][-1], "Unknown error")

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
