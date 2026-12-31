# Copyright (c) 2026, Azim Premji Foundation and contributors
# For license information, please see license.txt

import base64
from datetime import datetime, timezone
import json

import frappe
from frappe import _
from frappe.utils import flt, getdate

from slcm.slcm.report.fee_payment_zoho_journal_upload.export_file import JournalExport
from slcm.slcm.report.fee_payment_zoho_journal_upload.journal_builders import (
	append_request_rows,
	append_student_fee_rows,
	fetch_clat_offline,
	fetch_request_sources,
)
from slcm.slcm.report.fee_payment_zoho_journal_upload.settlement_source import get_razorpay_settlements


def execute(filters=None):
	filters = filters or {}
	export_mode = filters.get("export_mode", "Student Level")
	columns = get_grouped_columns() if export_mode == "Grouped" else get_columns()

	data, warnings = get_data(filters)
	if export_mode == "Grouped":
		data = group_data(data)

	for r in data:
		if r.get("debit") == 0:
			r["debit"] = None
		if r.get("credit") == 0:
			r["credit"] = None

	msg = ""
	if warnings:
		warn_text = "<br>".join(
			f"Ref: {w['reference_number']} | Student: {w['student']} | Reason: {w['reason']}"
			for w in warnings[:20]
		)
		msg = f"<div style='color: orange'><b>{len(warnings)} Warnings (Showing first 20)</b><br>{warn_text}</div>"

	return columns, data, msg


def get_columns():
	return [
		{"fieldname": "journal_date", "label": _("Journal Date"), "fieldtype": "Data", "width": 120},
		{"fieldname": "settlement_date", "label": _("Settlement Date"), "fieldtype": "Data", "width": 120},
		{"fieldname": "reference_number", "label": _("Reference Number"), "fieldtype": "Data", "width": 150},
		{"fieldname": "journal_number_prefix", "label": _("Journal Number Prefix"), "fieldtype": "Data", "width": 150},
		{"fieldname": "journal_number_suffix", "label": _("Journal Number Suffix"), "fieldtype": "Data", "width": 150},
		{"fieldname": "notes", "label": _("Notes"), "fieldtype": "Data", "width": 200},
		{"fieldname": "journal_type", "label": _("Journal Type"), "fieldtype": "Data", "width": 100},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Data", "width": 80},
		{"fieldname": "account", "label": _("Account"), "fieldtype": "Data", "width": 150},
		{"fieldname": "description", "label": _("Description"), "fieldtype": "Data", "width": 150},
		{"fieldname": "contact_name", "label": _("Contact Name"), "fieldtype": "Data", "width": 120},
		# Float, not Currency: Zoho import wants plain numbers without the rupee symbol.
		{"fieldname": "debit", "label": _("Debit"), "fieldtype": "Float", "precision": 2, "width": 100},
		{"fieldname": "credit", "label": _("Credit"), "fieldtype": "Float", "precision": 2, "width": 100},
		{"fieldname": "department", "label": _("Department"), "fieldtype": "Data", "width": 180},
		{"fieldname": "course", "label": _("Course"), "fieldtype": "Data", "width": 120},
		{"fieldname": "payment_reference_number", "label": _("Payment Reference Number"), "fieldtype": "Data", "width": 170},
		{"fieldname": "student_id", "label": _("Student ID"), "fieldtype": "Data", "width": 120},
		{"fieldname": "student_name", "label": _("Student Name"), "fieldtype": "Data", "width": 150},
		{"fieldname": "student_email", "label": _("Student Email"), "fieldtype": "Data", "width": 200},
		{"fieldname": "student_phone", "label": _("Student Phone"), "fieldtype": "Data", "width": 130},
	]


STUDENT_ONLY_FIELDS = ("payment_reference_number", "student_id", "student_name", "student_email", "student_phone")
NOT_IN_GROUPED_EXPORT = (*STUDENT_ONLY_FIELDS, "settlement_date")
CONTACT_NAME = "Frappe"


def get_grouped_columns():
	return [c for c in get_columns() if c["fieldname"] not in NOT_IN_GROUPED_EXPORT]


def get_data(filters):
	rows = []
	warnings = []
	transaction_type = filters.get("transaction_type")
	want_students, req_kinds = _wanted_sources(filters)

	if not transaction_type or transaction_type == "Online":
		settlements, recon_items = get_razorpay_settlements(filters)
		pay_ids = {
			(r.get("entity_id") or r.get("payment_id") or "").strip()
			for r in recon_items
			if (r.get("entity_id") or r.get("payment_id")) and (r.get("type") or "").lower() in ("payment", "")
		}
		if pay_ids:
			_process_online_requests(rows, warnings, req_kinds, pay_ids, settlements, recon_items, filters)
			if want_students:
				_process_online_student_payments(rows, warnings, pay_ids, settlements, recon_items, filters)

	if not transaction_type or transaction_type == "Offline":
		if req_kinds:
			offline_reqs = fetch_request_sources(req_kinds, offline=True, filters=filters)
			if "clat" in req_kinds:
				offline_reqs += fetch_clat_offline(filters)
			append_request_rows(rows, warnings, offline_reqs, filters, is_online=False)
		if want_students:
			fp_list = _fetch_offline_student_payments(filters)
			append_student_fee_rows(rows, warnings, fp_list, is_online=False, filters=filters)

	# Stable sort: a payment's credit and debit rows share a date, so they stay together.
	rows.sort(key=_journal_date)
	return rows, warnings


def _journal_date(row):
	return getdate(row.get("raw_date") or "2099-01-01")


def group_data(data):
	groups = {}
	for row in data:
		groups.setdefault(row.get("batch_id"), []).append(row)

	def sort_key(item):
		base = item[1][0]
		return (_journal_date(base), 1 if base.get("is_online") else 0, base.get("reference_number") or "")

	grouped_rows = []
	for _batch_id, group_rows in sorted(groups.items(), key=sort_key):
		if not group_rows:
			continue

		credit_sums = {}
		total_debit = 0.0
		base_row = group_rows[0]
		debit_account = None

		for r in group_rows:
			if r.get("is_credit"):
				key = (r["account"], r["course"], r.get("department") or "ACADEMICS - TEACHING")
				credit_sums[key] = credit_sums.get(key, 0.0) + flt(r["credit"])
			else:
				total_debit += flt(r["debit"])
				if not debit_account:
					debit_account = r["account"]

		for (account, course, department), amt in credit_sums.items():
			if abs(amt) < 0.01:
				continue
			new_r = base_row.copy()
			new_r.update(dict.fromkeys(STUDENT_ONLY_FIELDS, ""))
			new_r.update({
				"account": account,
				"course": course,
				"debit": 0.0,
				"credit": round(amt, 2),
				"department": department,
				"contact_name": CONTACT_NAME,
			})
			grouped_rows.append(new_r)

		if total_debit > 0:
			new_r = base_row.copy()
			new_r.update(dict.fromkeys(STUDENT_ONLY_FIELDS, ""))
			new_r.update({
				"account": debit_account or "",
				"course": "",
				"department": "",
				"debit": round(total_debit, 2),
				"credit": 0.0,
				"is_credit": False,
				"contact_name": CONTACT_NAME,
			})
			grouped_rows.append(new_r)

	_number_journals(grouped_rows)
	return grouped_rows


def _number_journals(rows):
	"""Set Journal Number Suffix to 1, 2, 3... per reference number, in journal date order."""
	serials = {}
	for row in rows:
		key = row.get("reference_number") or row.get("batch_id")
		row["journal_number_suffix"] = serials.setdefault(key, len(serials) + 1)


@frappe.whitelist(methods=["POST"])
def download_zoho_upload_file(filters: str | dict | None = None, file_format: str = "xlsx") -> dict:
	if isinstance(filters, str):
		filters = json.loads(filters)
	filters = filters or {}

	export_mode = filters.get("export_mode", "Student Level")
	columns = get_grouped_columns() if export_mode == "Grouped" else get_columns()
	data, warnings = get_data(filters)

	if export_mode == "Grouped":
		data = group_data(data)

	debits = sum(flt(d.get("debit") or 0) for d in data)
	credits = sum(flt(d.get("credit") or 0) for d in data)
	for r in data:
		r["contact_name"] = CONTACT_NAME

	content, filename, mime = JournalExport(columns, data).build(
		file_format, f"zoho_journal_{export_mode.lower().replace(' ', '_')}"
	)
	return {
		"content": base64.b64encode(content).decode("utf-8"),
		"filename": filename,
		"mime": mime,
		"row_count": len(data),
		"balanced": abs(debits - credits) < 0.1,
		"warnings": len(warnings),
	}


def _wanted_sources(filters):
	src = filters.get("fee_source")
	want_students = src in (None, "", "Student Fee")
	if filters.get("student"):
		return want_students, []

	kind_map = {
		"": ["regular", "pace_app", "pace_course", "offer", "clat"],
		None: ["regular", "pace_app", "pace_course", "offer", "clat"],
		"Application Fee": ["regular", "pace_app"],
		"Regular Application Fee": ["regular"],
		"PACE Application Fee": ["pace_app"],
		"PACE Course Fee": ["pace_course"],
		"Admission Fee": ["offer"],
		"CLAT University Fee": ["clat"],
	}
	return want_students, kind_map.get(src, [])


def _process_online_requests(rows, warnings, req_kinds, pay_ids, settlements, recon_items, filters):
	if not req_kinds:
		return
	req_map = {}
	for ar in fetch_request_sources(req_kinds, pay_ids=pay_ids):
		for pid in (ar.razorpay_payment_id, ar.gateway_payment_id, ar.transaction_id):
			if pid:
				req_map[pid.strip()] = ar
	if not req_map:
		return

	settlements_by_id = {s["id"]: s for s in settlements}
	for item in recon_items:
		if (item.get("type") or "").lower() not in ("payment", ""):
			continue
		pid = (item.get("entity_id") or item.get("payment_id") or "").strip()
		ar = req_map.get(pid)
		s = settlements_by_id.get(item.get("settlement_id"))
		if not ar or not s:
			continue
		s_date = _settlement_date_utc(s)
		if not s_date or not _in_journal_date_range(s_date, filters):
			continue
		amount = _collected_amount(ar.amount, item)
		if amount <= 0:
			continue
		append_request_rows(
			rows,
			warnings,
			[frappe._dict(ar, amount=amount, payment_id=pid)],
			filters,
			is_online=True,
			s_date_override=s_date,
			ref_override=(s.get("utr") or "").strip(),
		)


def _process_online_student_payments(rows, warnings, pay_ids, settlements, recon_items, filters):
	fp_filters = {
		"reference_number": ("in", list(pay_ids)),
		"status": ("!=", "Cancelled"),
	}
	for key in ("student", "academic_year", "academic_term"):
		if filters.get(key):
			fp_filters[key] = filters.get(key)

	fp_list = frappe.db.get_all(
		"Fee Payment",
		filters=fp_filters,
		fields=[
			"name", "reference_number", "student", "student_name", "program", "amount",
			"payment_mode", "university_bank_account", "fee_invoice", "fee_component",
		],
	)
	if not fp_list:
		return

	fp_map = {f.reference_number: f for f in fp_list}
	settlements_by_id = {s["id"]: s for s in settlements}
	items_by_sid = {}
	for item in recon_items:
		items_by_sid.setdefault(item.get("settlement_id"), []).append(item)

	for sid, items in items_by_sid.items():
		s = settlements_by_id.get(sid)
		if not s:
			continue
		s_date = _settlement_date_utc(s)
		if not s_date or not _in_journal_date_range(s_date, filters):
			continue
		utr = (s.get("utr") or "").strip()

		valid_fps = []
		for item in items:
			if (item.get("type") or "").lower() not in ("payment", ""):
				continue
			pay_id = (item.get("entity_id") or item.get("payment_id") or "").strip()
			fp = fp_map.get(pay_id)
			if not fp:
				continue
			amount = _collected_amount(fp.amount, item)
			if amount <= 0:
				continue
			valid_fps.append(frappe._dict(fp, amount=amount, payment_id=pay_id))

		append_student_fee_rows(rows, warnings, valid_fps, is_online=True, filters=filters, s_date_override=s_date, ref_override=utr)


def _collected_amount(doc_amount, recon_item):
	"""Amount the payer paid towards the fee, excluding payment gateway charges.

	The candidate pays the gateway charge on top, so Razorpay's `amount` is the fee
	plus its `fee` (which already includes GST): 351416 - 1416 = 3500.00. When nothing
	was added on top (gateway amount <= fee due), the whole amount is the fee.
	"""
	fee_due = flt(doc_amount)
	gross = flt(recon_item.get("amount")) / 100
	if not gross:
		return round(fee_due, 2)
	if not fee_due or gross <= fee_due:
		return round(gross, 2)

	gateway_fee = flt(recon_item.get("fee")) / 100
	if not gateway_fee:
		# Fee not reported: the surplus over the fee due is the gateway charge.
		return round(fee_due, 2)
	return round(gross - gateway_fee, 2)


def _fetch_offline_student_payments(filters):
	fp_filters = [
		["status", "!=", "Cancelled"],
		["payment_mode", "!=", "Online Payment"],
	]
	for key in ("student", "academic_year", "academic_term"):
		if filters.get(key):
			fp_filters.append([key, "=", filters.get(key)])
	for key, op in (("from_date", ">="), ("from_settlement_date", ">="), ("to_date", "<="), ("to_settlement_date", "<=")):
		if filters.get(key):
			fp_filters.append(["settlement_date", op, filters.get(key)])

	return frappe.db.get_all(
		"Fee Payment",
		filters=fp_filters,
		fields=[
			"name", "reference_number", "student", "student_name", "program", "amount",
			"payment_mode", "settlement_date", "remarks", "university_bank_account", "fee_invoice", "fee_component",
		],
	)


def _settlement_date_utc(settlement):
	s_ts = settlement.get("settlement_time") or settlement.get("created_at")
	if not s_ts:
		return None
	return datetime.fromtimestamp(int(s_ts), tz=timezone.utc).date()


def _in_journal_date_range(s_date, filters):
	if filters.get("from_date") and s_date < getdate(filters.get("from_date")):
		return False
	if filters.get("to_date") and s_date > getdate(filters.get("to_date")):
		return False
	return True
