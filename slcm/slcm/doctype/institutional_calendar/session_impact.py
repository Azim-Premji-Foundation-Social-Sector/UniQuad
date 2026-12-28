"""Time Table sessions on the dates of an Institutional Calendar entry.

After a Holiday, Weekly Off, Exam or Event is saved, its form lists the
classes already scheduled on those dates (frontend/src/calendar_impact), so
they can be rescheduled, cancelled or deleted through session_batch.py.
"""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from slcm.utils.vite_assets import get_entry_assets

BUNDLE_ENTRY = "src/calendar_impact/main.js"  # key in slcm/public/frontend/manifest.json
# Entry types during which classes should not run
IMPACT_TYPES = ("Holiday", "Weekly Off", "Exam", "Event")
# Most sessions one check lists
MAX_SESSIONS = 1500


@frappe.whitelist(methods=["GET"])
def get_calendar_impact(entry: str) -> dict:
	"""The active sessions on the entry's dates (for a Weekly Off, only on its
	days), what the user may do with them, and the dialog's built assets."""
	from slcm.slcm.doctype.classes.class_time_table import _with_attendance
	from slcm.slcm.page.timetable.timetable import SESSION_FIELDS, _session_events

	doc = frappe.get_doc("Institutional Calendar", entry)
	doc.check_permission("read")
	info = _entry_info(doc)
	if (
		doc.status != "Active"
		or doc.entry_type not in IMPACT_TYPES
		or not frappe.has_permission("Time Table", "read")
	):
		return {"entry": info, "sessions": [], "applies": False}

	rows = frappe.get_list(
		"Time Table",
		filters={
			"schedule_date": ["in", info["dates"] or [""]],
			"docstatus": ["<", 2],
			"is_cancelled": 0,
		},
		fields=SESSION_FIELDS,
		order_by="schedule_date asc, from_time asc",
		limit_page_length=MAX_SESSIONS + 1,
	)
	if len(rows) > MAX_SESSIONS:
		frappe.throw(
			_(
				"More than {0} sessions fall on these dates. Open the Time Table page to change them in parts."
			).format(MAX_SESSIONS),
			title=_("Too many sessions"),
		)
	sessions = _session_events(rows)
	taken = _with_attendance([s["name"] for s in sessions])
	for s in sessions:
		s["locked"] = s["name"] in taken
	return {
		"entry": info,
		"sessions": sessions,
		"applies": True,
		"today": nowdate(),
		"can": {
			"write": bool(frappe.has_permission("Time Table", "write")),
			"delete": bool(frappe.has_permission("Time Table", "delete")),
		},
		"assets": get_entry_assets(BUNDLE_ENTRY) if sessions else None,
	}


def _entry_info(doc):
	return {
		"name": doc.name,
		"title": doc.name1 or doc.name,
		"type": doc.entry_type,
		"start_date": str(doc.start_date),
		"end_date": str(doc.end_date or doc.start_date),
		"weekly_off_days": [d.day for d in doc.get("weekly_off_days") or []],
		"dates": _entry_dates(doc),
	}


def _entry_dates(doc):
	"""ISO dates the entry blocks: every day of its range, or for a Weekly Off
	only its weekdays."""
	start = getdate(doc.start_date)
	end = getdate(doc.end_date or doc.start_date)
	days = {d.day for d in doc.get("weekly_off_days") or []} if doc.entry_type == "Weekly Off" else None
	out = []
	day = start
	while day <= end:
		if days is None or day.strftime("%A") in days:
			out.append(str(day))
		day += timedelta(days=1)
	return out
