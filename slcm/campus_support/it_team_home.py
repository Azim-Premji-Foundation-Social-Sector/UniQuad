"""Numbers for the IT Team workspace home block (Custom HTML Block "IT Team Home").

Every count goes through `_agg`, which returns None when the user can't read the
DocType and otherwise applies the user's permissions (DocPerm, User Permissions,
permission_query_conditions), so the block never reveals restricted records.
"""

import frappe
from frappe.utils import add_days, cint, get_datetime, get_first_day, now_datetime, today

from slcm.slcm.page.fee_dashboard.fee_dashboard import _agg

ACTIVE = {"student_status": "Active"}


def _cnt(doctype, filters=None):
	res = _agg(doctype, filters)
	return None if res is None else res[0]


def _sum(doctype, filters, field):
	res = _agg(doctype, filters, [field])
	return None if res is None else {"count": res[0], "amount": res[1][field]}


def _sync_status():
	"""RFID SQL poller health, only for users who can read its settings (System Manager)."""
	if not frappe.has_permission("RFID SQL Agent Settings", "read"):
		return None
	cfg = frappe.db.get_values(
		"RFID SQL Agent Settings", "RFID SQL Agent Settings",
		["enabled", "db_server", "last_polled_at", "poll_interval_seconds"], as_dict=True,
	)[0]
	interval = max(60, cint(cfg.poll_interval_seconds) or 300)
	last = get_datetime(cfg.last_polled_at) if cfg.last_polled_at else None
	# stalled = enabled but no poll for 3 intervals (at least 15 minutes)
	stalled = bool(cfg.enabled and cfg.db_server and (
		not last or (now_datetime() - last).total_seconds() > max(3 * interval, 900)
	))
	return {
		"enabled": cint(cfg.enabled),
		"configured": bool(cfg.db_server),
		"last_polled_at": cfg.last_polled_at,
		"stalled": stalled,
	}


@frappe.whitelist(methods=["GET"])
def get_home():
	d = today()
	month = str(get_first_day(d))
	week_ago = str(add_days(d, -7))
	month_ago = str(add_days(d, -30))
	day_ago = add_days(now_datetime(), -1)

	return {
		"tiles": {
			"students": _cnt("Student Master", ACTIVE),
			"rfid": _cnt("Student Master", dict(ACTIVE, rfid_uid=["is", "set"])),
			"id_cards": _cnt("Student Master", dict(ACTIVE, id_card_issued="Yes")),
			"swipes": _cnt("RFID SQL Punch Log", {"punch_date": d}),
			"devices": _cnt("RFID Device", {"is_active": 1}),
			"mapped": _cnt("RFID Device Room Mapping", {"is_active": 1}),
			"printed": _sum("ID Card Print Log", {"printed_on": [">=", month]}, "total_cards_in_bulk"),
		},
		"sync": _sync_status(),
		"attention": {
			"rfid_errors": _cnt("Error Log", {"method": ["like", "RFID SQL Agent%"], "creation": [">=", day_ago]}),
			"no_rfid": _cnt("Student Master", dict(ACTIVE, rfid_uid=["is", "not set"])),
			"no_id_card": _cnt("Student Master", dict(ACTIVE, id_card_issued=["!=", "Yes"])),
			"no_photo": _cnt("Student Master", dict(ACTIVE, passport_size_photo=["is", "not set"])),
			"unmatched": _cnt("RFID SQL Punch Log", {"sync_status": "Unmatched", "punch_date": [">=", week_ago]}),
			"card_errors": _cnt("ID Card Generation", {"card_status": "Error"}),
			"draft_cards": _cnt("ID Card Generation", {"card_status": "Draft"}),
			"to_print": _cnt("ID Card Generation", {"card_status": "Generated"}),
			"failed_runs": _cnt("ID Card Generation Tool Log", {
				"generation_status": ["in", ["Failed", "Partial"]], "creation": [">=", month_ago],
			}),
		},
		"setup": {
			"ID Card Template": _cnt("ID Card Template"),
			"RFID Device": _cnt("RFID Device", {"is_active": 1}),
			"RFID Device Room Mapping": _cnt("RFID Device Room Mapping", {"is_active": 1}),
			"Student RFID Card": _cnt("Student RFID Card", {"is_active": 1}),
		},
	}
