# Copyright (c) 2026, Azim Premji Foundation and contributors
# For license information, please see license.txt

from datetime import datetime, timezone
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from slcm.slcm.report.fee_payment_zoho_journal_upload.fee_payment_zoho_journal_upload import (
	download_zoho_upload_file,
	execute,
)
from slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source import _fetch_live_razorpay_settlements


class TestFeePaymentZohoJournalUpload(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		self.date_str = "2024-02-15"
		self.filters = {"from_date": "2024-02-01", "to_date": "2024-02-28"}
		self.academic_year = frappe.db.get_value("Academic Year", {"status": "Active"}, "name") or "AY 2026-2027"
		if not frappe.db.exists("Academic Year", self.academic_year):
			frappe.get_doc({
				"doctype": "Academic Year",
				"academic_year_name": self.academic_year,
				"status": "Active",
			}).insert(ignore_permissions=True, ignore_mandatory=True)

		self.reg_prog = self._ensure_programme("_Test Zoho Reg Programme", "REGZ", "REG-Z")
		self._ensure_fee_component("Zoho Tuition Component", "Tuition and Facilities Fee Receivable")
		self._ensure_fee_component("Zoho Hostel Component", "Hostel Residential and Mess Charges Receivable")
		self._ensure_pace_component_list("Zoho Tuition Component")
		self._ensure_pace_component_list("Zoho Hostel Component")

	def test_pace_application_and_course_fee_journals(self):
		self.pace_prog = self._ensure_pace_programme("_Test Zoho PACE Programme", "PACE-Z")
		self._ensure_pace_admission(self.pace_prog)
		self.pace_app = self._make_pace_application(self.pace_prog)
		app_afa = self._make_pace_assignment(self.pace_app, self.pace_prog, "Application Fee", amount=1500)
		self._make_settled_pr("PACE Applicant Fee Assignment", app_afa.name, 1500, "pay_zoho_pace_app_1", "utr_pace_01")

		course_afa = self._make_pace_assignment(
			self.pace_app,
			self.pace_prog,
			"Course Fee",
			components=[
				("Zoho Tuition Component", 10000),
				("Zoho Hostel Component", 5000),
			],
		)
		self._make_settled_pr("PACE Applicant Fee Assignment", course_afa.name, 15000, "pay_zoho_pace_crs_1", "utr_pace_01")

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
			_cols, rows, _msg = execute({**self.filters, "fee_source": "PACE Course Fee"})
			self.assertEqual(len(rows), 3)
			credits = {r["account"]: r["credit"] for r in rows if r.get("credit")}
			debits = [r for r in rows if r.get("debit")]
			self.assertEqual(credits, {
				"Tuition and Facilities Fee Receivable": 10000.0,
				"Hostel Residential and Mess Charges Receivable": 5000.0,
			})
			self.assertEqual(len(debits), 1)
			self.assertEqual(debits[0]["debit"], 15000.0)
			self.assertEqual(debits[0]["account"], "UBI Bank PACE 520101045120011")
			self.assertEqual(debits[0]["department"], "PACE")
			self.assertEqual(debits[0]["course"], "PACE-Z")

			_cols, grouped, _msg = execute({**self.filters, "export_mode": "Grouped"})
			self._assert_balanced(grouped)
			pace_debits = [r for r in grouped if r.get("debit") and r["account"] == "UBI Bank PACE 520101045120011"]
			self.assertEqual(len(pace_debits), 1)
			self.assertEqual(pace_debits[0]["debit"], 16500.0)

	def test_offer_letter_fee_component_breakdown_and_scaling(self):
		applicant = self._make_applicant(self.reg_prog)
		offer = self._make_offer_letter(applicant, self.reg_prog)
		afa = frappe.get_doc({
			"doctype": "Applicant Fee Assignment",
			"applicant": applicant.name,
			"offer_letter": offer.name,
			"fee_type": "Admission Fee",
			"program": self.reg_prog.name,
			"status": "Assigned",
			"scholarship_amount": 3000,
			"total_amount": 15000,
			"final_payable_amount": 12000,
			"fee_components": [
				{"fee_component": "Zoho Tuition Component", "amount": 10000, "total_amount": 10000},
				{"fee_component": "Zoho Hostel Component", "amount": 5000, "total_amount": 5000},
			],
		}).insert(ignore_permissions=True, ignore_mandatory=True)
		frappe.db.set_value("Applicant Fee Assignment", afa.name, "status", "Paid", update_modified=False)
		self._make_settled_pr("Offer Letter", offer.name, 12000, "pay_zoho_offer_1", "utr_offer_01")
		self.assertTrue(afa.name)

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
			_cols, rows, _msg = execute({**self.filters, "fee_source": "Admission Fee"})

		self._assert_balanced(rows)
		credits = {r["account"]: r["credit"] for r in rows if r.get("credit")}
		self.assertEqual(credits, {
			"Tuition and Facilities Fee Receivable": 8000.0,
			"Hostel Residential and Mess Charges Receivable": 4000.0,
		})
		debit_row = next(r for r in rows if r.get("debit"))
		self.assertEqual(debit_row["debit"], 12000.0)
		self.assertEqual(debit_row["course"], "REG-Z")

	def test_student_fee_payment_online_bank_fallback_and_csv(self):
		student = self._make_student(self.reg_prog)
		d1 = self._make_fee_demand(student.name, "Zoho Tuition Component", 7000)
		d2 = self._make_fee_demand(student.name, "Zoho Hostel Component", 3000)

		fp = frappe.get_doc({
			"doctype": "Fee Payment",
			"student": student.name,
			"program": self.reg_prog.name,
			"payment_date": self.date_str,
			"settlement_date": self.date_str,
			"payment_mode": "Online Payment",
			"payment_gateway": "Razorpay",
			"reference_number": "pay_zoho_stu_1",
			"amount": 10000,
			"payment_demands": [
				{"fee_demand": d1.name, "amount_allocated": 7000},
				{"fee_demand": d2.name, "amount_allocated": 3000},
			],
		})
		fp.flags.ignore_mandatory = True
		fp.insert(ignore_permissions=True)
		fp.submit()

		self._make_settled_pr("Fee Payment", fp.name, 10000, "pay_zoho_stu_1", "utr_stu_01")

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
			result = download_zoho_upload_file(json.dumps({**self.filters, "fee_source": "Student Fee", "export_mode": "Grouped"}), "csv")
			_cols, rows, _msg = execute({**self.filters, "fee_source": "Student Fee"})

		self.assertTrue(result["balanced"])
		self.assertEqual(result["row_count"], 3)
		debit_row = next(r for r in rows if r.get("debit"))
		self.assertEqual(debit_row["account"], "UBI Bank General 520101045114133")
		self.assertEqual(debit_row["course"], "REG-Z")

	def test_live_razorpay_uses_get_recon_endpoint(self):
		ts = int(datetime(2024, 2, 15, 10, 0, tzinfo=timezone.utc).timestamp())
		mock_settlements = MagicMock(status_code=200)
		mock_settlements.json.return_value = {
			"items": [{"id": "setl_live_1", "utr": "utr_live_1", "created_at": ts, "status": "processed"}]
		}
		mock_recon = MagicMock(status_code=200)
		mock_recon.json.return_value = {
			"items": [{"entity_id": "pay_live_1", "settlement_id": "setl_live_1", "type": "payment", "amount": 250000}]
		}

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._get_razorpay_auth", return_value=("k", "s")), \
			patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source.requests.get", side_effect=[mock_settlements, mock_recon]) as mock_get:
			settlements, recon = _fetch_live_razorpay_settlements(self.filters)

		self.assertEqual(len(settlements), 1)
		self.assertEqual(len(recon), 1)
		self.assertEqual(mock_get.call_count, 2)
		self.assertIn("/v1/settlements/recon/combined", mock_get.call_args_list[1].args[0])
		self.assertEqual(mock_get.call_args_list[1].kwargs["params"], {"year": 2024, "month": 2, "count": 1000, "skip": 0})

	def test_report_runs_as_standard_script_report(self):
		report_json = Path(__file__).with_name("fee_payment_zoho_journal_upload.json")
		meta = json.loads(report_json.read_text(encoding="utf-8"))
		self.assertEqual(meta.get("is_standard"), "Yes")
		self.assertEqual(meta.get("report_type"), "Script Report")
		self.assertEqual(meta.get("prepared_report"), 0)
		self.assertEqual(meta.get("disable_prepared_report_automation"), 1)

		from slcm.patches.v2_0.disable_zoho_journal_prepared_report import execute as run_patch

		frappe.db.set_value(
			"Report",
			"Fee Payment Zoho Journal Upload",
			{"prepared_report": 1, "disable_prepared_report_automation": 0},
			update_modified=False,
		)
		run_patch()
		row = frappe.db.get_value(
			"Report",
			"Fee Payment Zoho Journal Upload",
			["prepared_report", "disable_prepared_report_automation"],
			as_dict=True,
		)
		self.assertEqual(row.prepared_report, 0)
		self.assertEqual(row.disable_prepared_report_automation, 1)

		from frappe.desk.query_report import run as run_query_report

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
			result = run_query_report(
				"Fee Payment Zoho Journal Upload",
				filters={"from_date": self.date_str, "to_date": self.date_str, "export_mode": "Student Level"},
				ignore_prepared_report=True,
			)
		self.assertIn("columns", result)
		self.assertIn("result", result)

	def test_excludes_gateway_tax_paid_by_candidate(self):
		applicant = self._make_applicant(self.reg_prog)
		app_pr = self._make_settled_pr("Applicant", applicant.name, 3500, "pay_zoho_gw_app_1", "utr_gw_01")
		frappe.db.set_value("SLCM Payment Request", app_pr.name, "settlement_amount", 3588.79, update_modified=False)

		applicant2 = self._make_applicant(self.reg_prog)
		app_pr2 = self._make_settled_pr("Applicant", applicant2.name, 3000, "pay_zoho_db_app_2", "utr_gw_02")
		frappe.db.set_value("SLCM Payment Request", app_pr2.name, "settlement_amount", 3014.16, update_modified=False)

		student = self._make_student(self.reg_prog)
		d1 = self._make_fee_demand(student.name, "Zoho Tuition Component", 7000)
		d2 = self._make_fee_demand(student.name, "Zoho Hostel Component", 3000)
		fp = frappe.get_doc({
			"doctype": "Fee Payment",
			"student": student.name,
			"program": self.reg_prog.name,
			"payment_date": self.date_str,
			"settlement_date": self.date_str,
			"payment_mode": "Online Payment",
			"payment_gateway": "Razorpay",
			"reference_number": "pay_zoho_gw_stu_1",
			"amount": 10000,
			"payment_demands": [
				{"fee_demand": d1.name, "amount_allocated": 7000},
				{"fee_demand": d2.name, "amount_allocated": 3000},
			],
		})
		fp.flags.ignore_mandatory = True
		fp.insert(ignore_permissions=True)
		fp.submit()

		ts = int(datetime(2024, 2, 15, 10, 0, tzinfo=timezone.utc).timestamp())
		live_settlements = [{"id": "setl_gw_01", "utr": "utr_gw_01", "created_at": ts, "status": "processed"}]
		live_recon = [
			{"entity_id": "pay_zoho_gw_app_1", "settlement_id": "setl_gw_01", "type": "payment", "amount": 358879, "fee": 8879, "credit": 350000},
			{"entity_id": "pay_zoho_gw_stu_1", "settlement_id": "setl_gw_01", "type": "payment", "amount": 1014160, "fee": 14160, "credit": 1000000},
		]

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=(live_settlements, live_recon)):
			_cols, app_rows, _msg = execute({**self.filters, "fee_source": "Regular Application Fee"})
			_cols, stu_rows, _msg = execute({**self.filters, "fee_source": "Student Fee", "student": student.name})

		app1_rows = [r for r in app_rows if r.get("student_id") == applicant.name]
		self._assert_balanced(app1_rows)
		self.assertEqual([flt(r.get("credit")) for r in app1_rows if r.get("credit")], [3500.0])
		self.assertEqual([flt(r.get("debit")) for r in app1_rows if r.get("debit")], [3500.0])

		app2_rows = [r for r in app_rows if r.get("student_id") == applicant2.name]
		self._assert_balanced(app2_rows)
		self.assertEqual([flt(r.get("credit")) for r in app2_rows if r.get("credit")], [3000.0])
		self.assertEqual([flt(r.get("debit")) for r in app2_rows if r.get("debit")], [3000.0])

		self._assert_balanced(stu_rows)
		stu_credits = {r["account"]: flt(r["credit"]) for r in stu_rows if r.get("credit")}
		self.assertEqual(stu_credits, {
			"Tuition and Facilities Fee Receivable": 7000.0,
			"Hostel Residential and Mess Charges Receivable": 3000.0,
		})
		self.assertEqual([flt(r.get("debit")) for r in stu_rows if r.get("debit")], [10000.0])

	def _use_month(self, month):
		# Payment hooks commit, so records outlive the test: give each new test its own month
		# so it can't change the row counts the February tests expect.
		self.date_str = f"2024-{month:02d}-15"
		self.filters = {"from_date": f"2024-{month:02d}-01", "to_date": f"2024-{month:02d}-28"}

	def test_amount_is_gateway_amount_less_gateway_fee(self):
		"""Payer pays 3514.16 with a 14.16 gateway fee (GST included): journal shows 3500.00.
		If the fee was not added on top (amount 3500, fee 82.60), the fee paid is still 3500."""
		self._use_month(3)
		on_top = self._make_applicant(self.reg_prog)
		self._make_settled_pr("Applicant", on_top.name, 3500, "pay_zoho_net_app_1", "utr_net_01")
		absorbed = self._make_applicant(self.reg_prog)
		self._make_settled_pr("Applicant", absorbed.name, 3500, "pay_zoho_net_app_2", "utr_net_01")

		student = self._make_student(self.reg_prog)
		d1 = self._make_fee_demand(student.name, "Zoho Tuition Component", 7000)
		d2 = self._make_fee_demand(student.name, "Zoho Hostel Component", 3000)
		self._make_online_fee_payment(student, "pay_zoho_net_stu_1", [(d1, 7000), (d2, 3000)])

		ts = int(datetime(2024, 3, 15, 10, 0, tzinfo=timezone.utc).timestamp())
		live_settlements = [{"id": "setl_net_01", "utr": "utr_net_01", "created_at": ts, "status": "processed"}]
		live_recon = [
			{"entity_id": "pay_zoho_net_app_1", "settlement_id": "setl_net_01", "type": "payment", "amount": 351416, "fee": 1416, "tax": 216, "credit": 350000},
			{"entity_id": "pay_zoho_net_app_2", "settlement_id": "setl_net_01", "type": "payment", "amount": 350000, "fee": 8260, "tax": 1260, "credit": 341740},
			{"entity_id": "pay_zoho_net_stu_1", "settlement_id": "setl_net_01", "type": "payment", "amount": 1014160, "fee": 14160, "tax": 2160, "credit": 1000000},
		]
		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=(live_settlements, live_recon)):
			_cols, app_rows, _msg = execute({**self.filters, "fee_source": "Regular Application Fee"})
			_cols, stu_rows, _msg = execute({**self.filters, "fee_source": "Student Fee", "student": student.name})

		for applicant in (on_top, absorbed):
			rows = [r for r in app_rows if r.get("student_id") == applicant.name]
			self.assertEqual([flt(r["credit"]) for r in rows if r.get("credit")], [3500.0])
			self.assertEqual([flt(r["debit"]) for r in rows if r.get("debit")], [3500.0])

		self._assert_balanced(stu_rows)
		self.assertEqual([flt(r["debit"]) for r in stu_rows if r.get("debit")], [10000.0])
		stu_credits = {r["account"]: flt(r["credit"]) for r in stu_rows if r.get("credit")}
		self.assertEqual(stu_credits, {
			"Tuition and Facilities Fee Receivable": 7000.0,
			"Hostel Residential and Mess Charges Receivable": 3000.0,
		})

	def test_db_settled_request_uses_settled_amount_less_gateway_fees(self):
		self._use_month(4)
		applicant = self._make_applicant(self.reg_prog)
		pr = self._make_settled_pr("Applicant", applicant.name, 3500, "pay_zoho_db_net_1", "utr_db_net_01")
		frappe.db.set_value(
			"SLCM Payment Request", pr.name,
			{"settlement_amount": 3514.16, "gateway_fees": 14.16, "net_settled": 3497.84},
			update_modified=False,
		)

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
			_cols, rows, _msg = execute({**self.filters, "fee_source": "Regular Application Fee"})

		rows = [r for r in rows if r.get("student_id") == applicant.name]
		self.assertEqual([flt(r["debit"]) for r in rows if r.get("debit")], [3500.0])
		self.assertEqual([flt(r["credit"]) for r in rows if r.get("credit")], [3500.0])

	def test_csv_contact_name_number_format_and_contact_columns(self):
		self._use_month(5)
		student = self._make_student(self.reg_prog)
		frappe.db.set_value("Student Master", student.name, "phone", "9876543210", update_modified=False)
		d1 = self._make_fee_demand(student.name, "Zoho Tuition Component", 7000)
		# Unique ids: payment hooks commit, so a rerun would otherwise match the last run's records.
		run_id = frappe.generate_hash(length=6)
		stu_pay_id, app_pay_id, app_utr = f"pay_csv_stu_{run_id}", f"pay_csv_app_{run_id}", f"utr_csv_{run_id}"
		self._make_online_fee_payment(student, stu_pay_id, [(d1, 7000)])
		applicant = self._make_applicant(self.reg_prog)
		frappe.db.set_value("Applicant", applicant.name, "mobile_number", "+91-9123456780", update_modified=False)
		self._make_settled_pr("Applicant", applicant.name, 3500, app_pay_id, app_utr)

		def export(mode):
			with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
				out = download_zoho_upload_file(json.dumps({**self.filters, "export_mode": mode}), "csv")
			import base64
			import csv
			import io

			return list(csv.DictReader(io.StringIO(base64.b64decode(out["content"]).decode())))

		student_rows = export("Student Level")
		self.assertIn("Student Email", student_rows[0])
		self.assertIn("Student Phone", student_rows[0])
		stu = [r for r in student_rows if r["Student ID"] == student.name]
		self.assertTrue(stu)
		self.assertEqual({r["Student Email"] for r in stu}, {student.email})
		self.assertEqual({r["Student Phone"] for r in stu}, {"9876543210"})
		app = [r for r in student_rows if r["Student ID"] == applicant.name]
		self.assertEqual({r["Student Email"] for r in app}, {applicant.email})
		self.assertEqual({r["Student Phone"] for r in app}, {"+91-9123456780"})
		self.assertIn("7000.00", {r["Debit"] for r in stu})
		header = list(student_rows[0])
		self.assertEqual(header[:3], ["Journal Date", "Settlement Date", "Reference Number"])
		self.assertEqual(header.index("Payment Reference Number") + 1, header.index("Student ID"))
		self.assertEqual({r["Reference Number"] for r in stu}, {f"utr_{stu_pay_id}"})
		self.assertEqual({r["Payment Reference Number"] for r in stu}, {stu_pay_id})
		self.assertEqual({r["Reference Number"] for r in app}, {app_utr})
		self.assertEqual({r["Payment Reference Number"] for r in app}, {app_pay_id})
		self.assertEqual({r["Department"] for r in app}, {"ACADEMICS - TEACHING"})

		grouped_rows = export("Grouped")
		self.assertEqual(list(grouped_rows[0])[:2], ["Journal Date", "Reference Number"])
		for absent in ("Student Email", "Payment Reference Number", "Settlement Date"):
			self.assertNotIn(absent, grouped_rows[0])
		self.assertNotIn("AAD", {r["Department"] for r in grouped_rows})
		for row in student_rows + grouped_rows:
			self.assertEqual(row["Contact Name"], "Frappe")
			for amount in (row["Debit"], row["Credit"]):
				self.assertNotIn("₹", amount)
				if amount:
					self.assertRegex(amount, r"^\d+\.\d{2}$")

		cols, _rows, _msg = execute({**self.filters, "export_mode": "Grouped"})
		self.assertEqual({c["fieldtype"] for c in cols if c["fieldname"] in ("debit", "credit")}, {"Float"})
		self.assertTrue(all(r.get("contact_name") == "Frappe" for r in _rows))

	def test_excel_export_keeps_amount_format_and_phone_text(self):
		self._use_month(6)
		applicant = self._make_applicant(self.reg_prog)
		frappe.db.set_value("Applicant", applicant.name, "mobile_number", "+91-9123456780", update_modified=False)
		self._make_settled_pr("Applicant", applicant.name, 3500, "pay_zoho_xlsx_app_1", "utr_xlsx_01")

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
			out = download_zoho_upload_file(json.dumps({**self.filters, "export_mode": "Student Level"}))

		import base64
		import io

		from openpyxl import load_workbook

		self.assertTrue(out["filename"].endswith(".xlsx"))
		ws = load_workbook(io.BytesIO(base64.b64decode(out["content"]))).active
		header = [c.value for c in ws[1]]
		debit_col = header.index("Debit") + 1
		rows = [r for r in ws.iter_rows(min_row=2) if r[header.index("Student ID")].value == applicant.name]
		debit_cell = next(r[debit_col - 1] for r in rows if r[debit_col - 1].value)
		self.assertEqual(debit_cell.value, 3500.0)
		self.assertEqual(debit_cell.number_format, "#,##0.00")
		phone_cell = rows[0][header.index("Student Phone")]
		self.assertEqual(phone_cell.value, "+91-9123456780")
		self.assertEqual(phone_cell.data_type, "s")

	def test_rows_sorted_by_journal_date_and_grouped_journals_numbered(self):
		self._use_month(7)
		run_id = frappe.generate_hash(length=6)
		later, earlier = self._make_applicant(self.reg_prog), self._make_applicant(self.reg_prog)
		self.date_str = "2024-07-20"
		self._make_settled_pr("Applicant", later.name, 3500, f"pay_sort_late_{run_id}", f"utr_sort_late_{run_id}")
		self.date_str = "2024-07-05"
		self._make_settled_pr("Applicant", earlier.name, 3000, f"pay_sort_early_{run_id}", f"utr_sort_early_{run_id}")

		with patch("slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source._fetch_live_razorpay_settlements", return_value=([], [])):
			_cols, student_rows, _msg = execute(self.filters)
			_cols, grouped_rows, _msg = execute({**self.filters, "export_mode": "Grouped"})

		for rows in (student_rows, grouped_rows):
			dates = [datetime.strptime(r["journal_date"], "%d-%m-%Y") for r in rows]
			self.assertEqual(dates, sorted(dates))
		mine = [r["student_id"] for r in student_rows if r["student_id"] in (later.name, earlier.name)]
		self.assertEqual(mine, [earlier.name] * 2 + [later.name] * 2)

		suffix_by_ref = {}
		for r in grouped_rows:
			self.assertEqual(suffix_by_ref.setdefault(r["reference_number"], r["journal_number_suffix"]), r["journal_number_suffix"])
		self.assertEqual(sorted(suffix_by_ref.values()), list(range(1, len(suffix_by_ref) + 1)))
		self.assertLess(suffix_by_ref[f"utr_sort_early_{run_id}"], suffix_by_ref[f"utr_sort_late_{run_id}"])

	def _make_online_fee_payment(self, student, pay_id, demand_amounts):
		fp = frappe.get_doc({
			"doctype": "Fee Payment",
			"student": student.name,
			"program": self.reg_prog.name,
			"payment_date": self.date_str,
			"settlement_date": self.date_str,
			"payment_mode": "Online Payment",
			"payment_gateway": "Razorpay",
			"reference_number": pay_id,
			"amount": sum(a for _, a in demand_amounts),
			"payment_demands": [{"fee_demand": d.name, "amount_allocated": a} for d, a in demand_amounts],
		})
		fp.flags.ignore_mandatory = True
		fp.insert(ignore_permissions=True)
		fp.submit()
		self._make_settled_pr("Fee Payment", fp.name, fp.amount, pay_id, f"utr_{pay_id}")
		return fp

	def _assert_balanced(self, rows):
		debits = sum(flt(r.get("debit") or 0) for r in rows)
		credits = sum(flt(r.get("credit") or 0) for r in rows)
		self.assertAlmostEqual(debits, credits, places=2)

	def _ensure_fee_component(self, name, ledger):
		if frappe.db.exists("Fee Component", name):
			frappe.db.set_value("Fee Component", name, "ledger", ledger)
			return
		frappe.get_doc({
			"doctype": "Fee Component",
			"component_name": name,
			"component_type": "Other",
			"demand_type": "Academic",
			"ledger": ledger,
		}).insert(ignore_permissions=True)

	def _ensure_pace_component_list(self, name):
		if frappe.db.exists("PACE Fee Component List", name):
			return
		frappe.get_doc({
			"doctype": "PACE Fee Component List",
			"fee_component_name": name,
			"component_type": "Other",
		}).insert(ignore_permissions=True)

	def _ensure_pace_programme(self, title, zoho_course):
		existing = frappe.db.get_value("PACE Programme", {"programme_name": title}, "name")
		if existing:
			frappe.db.set_value("PACE Programme", existing, "zoho_course", zoho_course)
			return frappe.get_doc("PACE Programme", existing)
		doc = frappe.get_doc({
			"doctype": "PACE Programme",
			"programme_prefix": "PG Diploma in",
			"programme_name": title,
			"zoho_course": zoho_course,
			"published": 1,
		})
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def _ensure_programme(self, name, code, zoho_course):
		if frappe.db.exists("Programme", name):
			frappe.db.set_value("Programme", name, "zoho_course", zoho_course)
			return frappe.get_doc("Programme", name)
		doc = frappe.get_doc({
			"doctype": "Programme",
			"program_name": name,
			"program_code": code,
			"level_of_study": "Postgraduate",
			"program_status": "Active",
			"zoho_course": zoho_course,
		})
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def _ensure_pace_admission(self, prog):
		ay_name = frappe.db.get_value("Academic Year", {"status": "Active"}, "name") or "2026-27"
		if not frappe.db.exists("Academic Year", ay_name):
			frappe.get_doc({
				"doctype": "Academic Year",
				"academic_year_name": ay_name,
				"status": "Active",
			}).insert(ignore_permissions=True, ignore_mandatory=True)

		frappe.db.sql("UPDATE `tabPACE Admission` SET status = 'Closed' WHERE status = 'Active'")
		pa_name = f"PACE-ADM-{ay_name}"
		if frappe.db.exists("PACE Admission", pa_name):
			pa = frappe.get_doc("PACE Admission", pa_name)
			pa.status = "Active"
			pa.admission_close_date = "2030-12-31"
			if not any(p.programme == prog.name for p in pa.programmes):
				pa.append("programmes", {
					"programme": prog.name,
					"application_fee_indian": 1500,
					"application_fee_foreign": 3000,
					"status": "Open",
				})
			pa.save(ignore_permissions=True)
			return pa
		pa = frappe.get_doc({
			"doctype": "PACE Admission",
			"academic_year": ay_name,
			"status": "Active",
			"payment_gateway": "Razorpay",
			"admission_close_date": "2030-12-31",
			"programmes": [{
				"programme": prog.name,
				"application_fee_indian": 1500,
				"application_fee_foreign": 3000,
				"status": "Open",
			}],
		})
		pa.insert(ignore_permissions=True, ignore_mandatory=True)
		return pa

	def _make_pace_application(self, prog):
		email = f"pace_zoho_{frappe.generate_hash(length=6)}@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc({
				"doctype": "User",
				"email": email,
				"first_name": "PaceZoho",
				"user_type": "Website User",
				"send_welcome_email": 0,
			}).insert(ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "PACE Application",
			"first_name": "PaceZoho",
			"last_name": "Tester",
			"email_address": email,
			"programme": prog.name,
			"status": "Draft",
			"ug_degree_certificate": "/files/dummy_certificate.pdf",
			"student_signature": "/files/sig.png",
			"govt_id": "/files/id.pdf",
			"i_agree": 1,
			"ug_degree": [{
				"institution_name": "Test Inst",
				"university": "Test Univ",
				"programme_studied": "Law",
				"year_of_passing": 2020,
				"result_status": "Waiting for result",
			}],
		})
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def _make_pace_assignment(self, papp, prog, fee_type, amount=0, components=None):
		doc = frappe.get_doc({
			"doctype": "PACE Applicant Fee Assignment",
			"applicant": papp.name,
			"applicant_name": "PaceZoho Tester",
			"program": prog.name,
			"fee_type": fee_type,
			"currency": "INR",
			"status": "Assigned",
			"total_amount": amount,
			"final_payable_amount": amount,
		})
		for comp_name, comp_amt in components or []:
			doc.append("fee_components", {
				"fee_component": comp_name,
				"amount": comp_amt,
				"total_amount": comp_amt,
			})
		doc.flags.ignore_permissions = True
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		frappe.db.set_value("PACE Applicant Fee Assignment", doc.name, "status", "Paid", update_modified=False)
		return doc

	def _make_applicant(self, prog):
		doc = frappe.get_doc({
			"doctype": "Applicant",
			"candidate_name": "Zoho Offer Applicant",
			"email": f"app_zoho_{frappe.generate_hash(length=6)}@example.com",
			"program": prog.name,
			"application_fee_status": "Paid",
		})
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def _make_offer_letter(self, applicant, prog):
		doc = frappe.get_doc({
			"doctype": "Offer Letter",
			"applicant": applicant.name,
			"program": prog.name,
			"status": "Full Fee Paid",
			"payable_amount": 12000,
		})
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def _make_student(self, prog):
		doc = frappe.get_doc({
			"doctype": "Student Master",
			"first_name": "ZohoStudent",
			"programme_of_study": prog.name,
			"academic_year": self.academic_year,
			"email": f"stu_zoho_{frappe.generate_hash(length=6)}@example.com",
		})
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def _make_fee_demand(self, student_name, comp, amount):
		doc = frappe.get_doc({
			"doctype": "Fee Demand",
			"student": student_name,
			"academic_year": self.academic_year,
			"fee_component": comp,
			"original_amount": amount,
			"net_payable": amount,
			"outstanding_amount": amount,
			"demand_date": self.date_str,
			"due_date": self.date_str,
			"status": "Pending",
		})
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		return doc

	def _make_settled_pr(self, ref_doctype, ref_name, amount, pay_id, utr):
		pr = frappe.get_doc({
			"doctype": "SLCM Payment Request",
			"reference_doctype": ref_doctype,
			"reference_name": ref_name,
			"payment_gateway": "Razorpay",
			"currency": "INR",
			"amount": amount,
			"status": "Paid",
			"paid_on": f"{self.date_str} 10:00:00",
			"razorpay_payment_id": pay_id,
			"transaction_id": pay_id,
			"settlement_id": f"setl_{utr}",
			"settlement_utr": utr,
			"settlement_date": f"{self.date_str} 12:00:00",
			"settlement_status": "Settled",
			"settlement_amount": amount,
		})
		pr.flags.ignore_permissions = True
		pr.flags.payment_request_status_from_backend = True
		pr.insert(ignore_permissions=True)
		pr.submit()
		return pr
