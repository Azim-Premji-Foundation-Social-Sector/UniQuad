# Copyright (c) 2026, Azim Premji Foundation and contributors
# For license information, please see license.txt

from datetime import datetime, time, timedelta, timezone
import json
import os

import frappe
import requests
from frappe.utils import flt, getdate
from requests.auth import HTTPBasicAuth

RAZORPAY_BASE = "https://api.razorpay.com/v1"
SETTLEMENTS_PAGE_SIZE = 100
RECON_PAGE_SIZE = 1000
IST_OFFSET = timedelta(hours=5, minutes=30)


def get_razorpay_settlements(filters):
	"""Return (settlements, recon_items) from dev mock JSON or live Razorpay + DB fallback."""
	mock = _load_dev_mock_settlements(filters)
	if mock is not None:
		return mock

	settlements, recon_items = _fetch_live_razorpay_settlements(filters)
	_supplement_db_settled_requests(settlements, recon_items, filters)
	return settlements, recon_items


def _load_dev_mock_settlements(filters):
	if not getattr(frappe.conf, "developer_mode", False):
		return None

	start_ts, end_ts = _settlement_ts_bounds(filters)
	conf_path = frappe.conf.get("zoho_report_mock_path")
	if conf_path and os.path.isfile(conf_path):
		try:
			with open(conf_path) as f:  # nosemgrep: frappe-security-file-traversal
				mock_data = json.load(f)
			settlements = []
			for s in mock_data.get("settlements", []):
				s_ts = s.get("settlement_time") or s.get("created_at")
				if start_ts and s_ts < start_ts:
					continue
				if end_ts and s_ts > end_ts:
					continue
				settlements.append(s)
			return settlements, mock_data.get("recon_items", [])
		except Exception as exc:
			frappe.log_error(
				title="Fee Payment Zoho Journal Upload Mock Error",
				message=f"Failed to load mock data from {conf_path}: {exc}",
			)

	return None


def _fetch_live_razorpay_settlements(filters):
	auth = _get_razorpay_auth()
	if not auth:
		return [], []

	start_ts, end_ts = _settlement_ts_bounds(filters)
	api_from_ts, api_to_ts = _api_query_ts_bounds(filters)

	settlements = []
	skip = 0
	while True:
		params = {"count": SETTLEMENTS_PAGE_SIZE, "skip": skip}
		if api_from_ts:
			params["from"] = api_from_ts
		if api_to_ts:
			params["to"] = api_to_ts
		try:
			resp = requests.get(f"{RAZORPAY_BASE}/settlements", params=params, auth=auth, timeout=30)
		except Exception as exc:
			frappe.log_error(
				title="Fee Payment Zoho Journal Upload API Error",
				message=f"Failed to fetch Razorpay settlements: {exc}",
			)
			return [], []

		if resp.status_code != 200:
			frappe.log_error(
				title="Fee Payment Zoho Journal Upload API Error",
				message=f"Razorpay /v1/settlements returned {resp.status_code}: {resp.text[:300]}",
			)
			return [], []

		page = resp.json().get("items", [])
		for s in page:
			s_ts = s.get("settlement_time") or s.get("created_at")
			if start_ts and s_ts < start_ts:
				continue
			if end_ts and s_ts > end_ts:
				continue
			settlements.append(s)

		if len(page) < SETTLEMENTS_PAGE_SIZE:
			break
		skip += SETTLEMENTS_PAGE_SIZE

	if not settlements:
		return [], []

	recon_items = _fetch_recon_items(auth, settlements)
	return settlements, recon_items


def _fetch_recon_items(auth, settlements):
	target_sids = {s["id"] for s in settlements if s.get("id")}
	utr_to_sid = {s["utr"]: s["id"] for s in settlements if s.get("utr") and s.get("id")}
	year_months = _settlement_year_months(settlements)

	seen = set()
	recon_items = []
	recon_url = f"{RAZORPAY_BASE}/settlements/recon/combined"

	for year, month in year_months:
		skip = 0
		while True:
			try:
				r_resp = requests.get(
					recon_url,
					params={"year": year, "month": month, "count": RECON_PAGE_SIZE, "skip": skip},
					auth=auth,
					timeout=60,
				)
			except Exception as exc:
				frappe.log_error(
					title="Fee Payment Zoho Journal Upload Recon Error",
					message=f"Failed to fetch Razorpay recon {year}-{month:02d}: {exc}",
				)
				break

			if r_resp.status_code == 404:
				return recon_items
			if r_resp.status_code != 200:
				frappe.log_error(
					title="Fee Payment Zoho Journal Upload Recon Error",
					message=f"Razorpay recon {year}-{month:02d} returned {r_resp.status_code}: {r_resp.text[:300]}",
				)
				break

			page = r_resp.json().get("items", [])
			for item in page:
				sid = item.get("settlement_id") or utr_to_sid.get(item.get("settlement_utr") or "")
				if sid not in target_sids:
					continue
				if not item.get("settlement_id"):
					item["settlement_id"] = sid
				eid = (item.get("entity_id") or item.get("payment_id") or "").strip()
				dedup_key = (sid, eid)
				if eid and dedup_key in seen:
					continue
				if eid:
					seen.add(dedup_key)
				recon_items.append(item)

			if len(page) < RECON_PAGE_SIZE:
				break
			skip += RECON_PAGE_SIZE

	return recon_items


def _supplement_db_settled_requests(settlements, recon_items, filters):
	"""Include settled SLCM Payment Requests already recorded in DB (e.g. Easebuzz or synced offline of API window)."""
	if not frappe.db.table_exists("SLCM Payment Request"):
		return

	pr_filters = [
		["docstatus", "<", 2],
		["status", "=", "Paid"],
		["settlement_status", "in", ["Settled", "processed"]],
		["settlement_date", "is", "set"],
		["payment_gateway", "!=", "Manual Payment"],
	]
	for key, op, bound in (
		("from_date", ">=", time.min),
		("from_settlement_date", ">=", time.min),
		("to_date", "<=", time.max),
		("to_settlement_date", "<=", time.max),
	):
		if filters.get(key):
			pr_filters.append(["settlement_date", op, datetime.combine(getdate(filters.get(key)), bound)])

	rows = frappe.db.get_all(
		"SLCM Payment Request",
		filters=pr_filters,
		fields=[
			"name", "amount", "settlement_amount", "settlement_id", "settlement_utr",
			"settlement_date", "razorpay_payment_id", "gateway_payment_id", "transaction_id",
			"gateway_fees",
		],
	)
	if not rows:
		return

	existing_pay_ids = {
		(item.get("entity_id") or item.get("payment_id") or "").strip()
		for item in recon_items
		if item.get("entity_id") or item.get("payment_id")
	}
	existing_sids = {s.get("id") for s in settlements if s.get("id")}

	for pr in rows:
		pid = (pr.razorpay_payment_id or pr.gateway_payment_id or pr.transaction_id or "").strip()
		if not pid or pid in existing_pay_ids:
			continue

		s_date = getdate(pr.settlement_date)
		s_ts = int(datetime.combine(s_date, time.min).replace(tzinfo=timezone.utc).timestamp())
		sid = (pr.settlement_id or "").strip() or f"db_{pr.name}"
		if sid not in existing_sids:
			settlements.append({
				"id": sid,
				"utr": (pr.settlement_utr or "").strip(),
				"settlement_time": s_ts,
				"created_at": s_ts,
				"status": "processed",
			})
			existing_sids.add(sid)

		# settlement_amount is the gateway amount, including any charge the payer added on top.
		gross = flt(pr.settlement_amount) or flt(pr.amount)
		if gross <= 0:
			continue
		recon_items.append({
			"entity_id": pid,
			"settlement_id": sid,
			"type": "payment",
			"amount": int(round(gross * 100)),
			"fee": int(round(flt(pr.gateway_fees) * 100)),
		})
		existing_pay_ids.add(pid)


def _get_razorpay_auth():
	api_key = None
	api_secret = None
	try:
		settings = frappe.get_doc("Razorpay Settings", "Razorpay Settings")
		api_key = settings.api_key
		api_secret = settings.get_password("api_secret")
	except Exception:
		pass

	if not (api_key and api_secret):
		api_key = next((frappe.conf.get(k) for k in ("razorpay_api_key", "razorpay_key_id") if frappe.conf.get(k)), None)
		api_secret = next((frappe.conf.get(k) for k in ("razorpay_api_secret", "razorpay_key_secret") if frappe.conf.get(k)), None)

	if not (api_key and api_secret):
		return None
	return HTTPBasicAuth(api_key, api_secret)


def _settlement_ts_bounds(filters):
	start_ts = None
	end_ts = None
	if filters.get("from_settlement_date"):
		start_ts = int(
			datetime.combine(getdate(filters.get("from_settlement_date")), time.min)
			.replace(tzinfo=timezone.utc)
			.timestamp()
		)
	if filters.get("to_settlement_date"):
		end_ts = int(
			datetime.combine(getdate(filters.get("to_settlement_date")), time.max)
			.replace(tzinfo=timezone.utc)
			.timestamp()
		)
	return start_ts, end_ts


def _api_query_ts_bounds(filters):
	"""Return buffered UTC timestamps for /v1/settlements so boundary-day settlements are not clipped."""
	start_dates = [getdate(filters[k]) for k in ("from_date", "from_settlement_date") if filters.get(k)]
	end_dates = [getdate(filters[k]) for k in ("to_date", "to_settlement_date") if filters.get(k)]

	api_from = None
	api_to = None
	if start_dates:
		effective_start = max(start_dates) - timedelta(days=1)
		api_from = int(datetime.combine(effective_start, time.min).replace(tzinfo=timezone.utc).timestamp())
	if end_dates:
		effective_end = min(end_dates) + timedelta(days=1)
		api_to = int(datetime.combine(effective_end, time.max).replace(tzinfo=timezone.utc).timestamp())
	return api_from, api_to


def _settlement_year_months(settlements):
	ym = set()
	for s in settlements:
		ts = s.get("settlement_time") or s.get("created_at")
		if not ts:
			continue
		try:
			dt_utc = datetime.fromtimestamp(int(ts), tz=timezone.utc)
			ym.add((dt_utc.year, dt_utc.month))
			dt_ist = dt_utc + IST_OFFSET
			ym.add((dt_ist.year, dt_ist.month))
		except Exception:
			pass
	return sorted(ym)
