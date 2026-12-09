# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Bulk Time Table creation from the Classes list.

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
