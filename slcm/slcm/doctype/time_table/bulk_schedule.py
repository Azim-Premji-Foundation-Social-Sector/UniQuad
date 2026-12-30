# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Time Table Creation (bulk) from the Classes list and the Time Table page.

One run schedules a single Class on a slot pattern (dates, weekdays, one or
more times per day), each slot with an optional Venue. Planning and creation
are done by slot_schedule.SlotSchedule, shared with Create Time Table and
Combine Class.
"""

import json

import frappe
from frappe import _

from slcm.slcm.doctype.classes.class_faculty import faculty_by_class
from slcm.slcm.doctype.time_table.session_faculty import faculty_ids
from slcm.slcm.doctype.time_table.slot_schedule import SKIPPED, WARNING, SlotSchedule, parse_schedule
from slcm.utils.vite_assets import get_entry_assets

# The Time Table Creation and Combine Class dialogs (frontend/src/schedule_dialogs)
DIALOGS_ENTRY = "src/schedule_dialogs/main.js"  # key in slcm/public/frontend/manifest.json
FACULTY_PAGE = 20


@frappe.whitelist(methods=["GET"])
def get_dialog_assets() -> dict | None:
	"""Built JS and CSS of the scheduling dialogs, or None when not built."""
	if not frappe.has_permission("Time Table", "create"):
		frappe.throw(_("You are not permitted to create Time Table entries."), frappe.PermissionError)
	return get_entry_assets(DIALOGS_ENTRY)


@frappe.whitelist(methods=["GET"])
def search_faculty(txt: str = "", ids: str | list | None = None) -> list[dict]:
	"""Faculty for the dialogs' faculty field: name, email, Faculty ID and photo.
	With ids, those faculty (to show the faculty already picked); else the
	active faculty whose name, Faculty ID or email matches txt."""
	fields = ["name", "first_name", "last_name", "faculty_id", "official_email_id", "email", "photo"]
	if ids is not None:
		ids = frappe.parse_json(ids) if isinstance(ids, str) else ids
		ids = [str(i) for i in ids or []][:FACULTY_PAGE]
		rows = frappe.get_list("Faculty", filters={"name": ["in", ids]}, fields=fields) if ids else []
	else:
		like = f"%{txt.strip()}%"
		or_filters = [[f, "like", like] for f in ("first_name", "last_name", "faculty_id", "official_email_id", "email")]
		rows = frappe.get_list(
			"Faculty",
			filters={"status": "Active"},
			or_filters=or_filters if txt.strip() else None,
			fields=fields,
			order_by="first_name asc",
			limit_page_length=FACULTY_PAGE,
		)
	return [
		{
			"value": str(r.name),
			"label": " ".join(p for p in (r.first_name, r.last_name) if p) or str(r.name),
			"email": r.official_email_id or r.email or "",
			"faculty_id": r.faculty_id or "",
			"avatar": r.photo or "",
		}
		for r in rows
	]


@frappe.whitelist(methods=["POST"])
def preview_bulk_schedule(args: str | dict):
	planner = _planner(args)
	plan = planner.plan()
	return {"summary": plan["summary"], "classes": [_class_row(planner, plan)], "sessions": plan["sessions"]}


@frappe.whitelist(methods=["POST"])
def create_bulk_schedule(args: str | dict):
	planner = _planner(args)
	res = planner.create(planner.plan(), {"based_on": "Class", "class_name": planner.class_names[0]})
	res["classes"] = planner.class_names
	return res


def _planner(payload):
	if isinstance(payload, str):
		payload = json.loads(payload)
	payload = frappe._dict(payload or {})
	if not frappe.has_permission("Time Table", "create"):
		frappe.throw(_("You are not permitted to create Time Table entries."), frappe.PermissionError)

	row = _class_arg(payload.classes)
	cls = frappe.db.get_value(
		"Classes", row.class_name, ["name", "course", "course_name", "section", "group_name"], as_dict=True
	)
	if not cls or not frappe.has_permission("Classes", "read", cls.name):
		frappe.throw(_("Class(es) not found or not permitted: {0}").format(row.class_name))

	# Every faculty assigned to the class is the default when none is passed
	faculty = faculty_ids(row.get("faculty") or ([row.instructor] if row.get("instructor") else []))
	faculty = faculty or list(faculty_by_class([cls.name]).get(cls.name) or [])
	display = {"class_name": cls.name, "course": cls.course_name or cls.course, "group": cls.section or cls.group_name or ""}
	return SlotSchedule(parse_schedule(payload), [cls.name], faculty, display)


def _class_arg(classes):
	"""The run's one Class row ({class_name, faculty})."""
	rows, seen = [], set()
	for r in classes or []:
		r = frappe._dict(r)
		if r.class_name and r.class_name not in seen:
			seen.add(r.class_name)
			rows.append(r)
	if not rows:
		frappe.throw(_("Select a Class."))
	if len(rows) > 1:
		frappe.throw(_("Bulk Time Table schedules one Class at a time."))
	return rows[0]


def _class_row(planner, plan):
	"""Class Breakdown row of the preview."""
	sessions = plan["sessions"]
	d = planner.display
	return {
		"class_name": d.class_name,
		"course": d.course,
		"group": d.group,
		"faculty_name": sessions[0]["faculty_name"] if sessions else "",
		"venue": ", ".join(sorted({s.venue for s in planner.sched.slots if s.venue})),
		"create": sum(1 for s in sessions if s["status"] != SKIPPED),
		"warnings": sum(1 for s in sessions if s["status"] == WARNING),
		"skipped": sum(1 for s in sessions if s["status"] == SKIPPED),
	}
