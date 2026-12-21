# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Venue availability for one slot of the Time Slots & Schedule editor.

The venue picker shows a badge per venue: free on every date of the slot,
booked on some of them, or on all. Uses the same bookings as the venue check
of SlotSchedule (class sessions and exam sittings), but only for the slot's
dates and time, so it stays cheap enough to run on each dropdown open.
"""

import frappe
from frappe import _
from frappe.utils import formatdate, getdate

from slcm.slcm.doctype.time_table.session_faculty import CHILD as FACULTY_CHILD
from slcm.slcm.doctype.time_table.session_faculty import FIELD as FACULTY_FIELD
from slcm.slcm.doctype.time_table.slot_schedule import (
	_course_names,
	_faculty_names,
	_overlaps,
	parse_schedule,
	slot_dates,
)
from slcm.slcm.doctype.time_table.time_table import format_time_12h


@frappe.whitelist(methods=["POST"])
def get_venue_availability(schedule: str | dict, time_table: str | None = None, scope: str = "this") -> dict:
	"""schedule: a SlotEditor payload with exactly one slot. time_table / scope:
	the session being edited, and "this" or "future" (it and the following
	ones of its series); they don't count as clashes with themselves.
	Returns {total, venues: {venue: {clashes, reason}}}; a venue missing from
	`venues` is free on every date."""
	if time_table:
		frappe.get_doc("Time Table", time_table).check_permission("write")
	elif not frappe.has_permission("Time Table", "create"):
		frappe.throw(_("You are not permitted to create Time Table entries."), frappe.PermissionError)
	return VenueAvailability(parse_schedule(schedule), _edited_sessions(time_table, scope)).check()


class VenueAvailability:
	def __init__(self, sched, exclude=()):
		if len(sched.slots) != 1:
			frappe.throw(_("Check one time slot at a time."))
		self.slot = sched.slots[0]
		self.dates = slot_dates(sched, self.slot)
		self.exclude = list(exclude)

	def check(self) -> dict:
		if not self.dates:
			return {"total": 0, "venues": {}}
		clashes = {}
		for row in self._bookings():
			hit = clashes.setdefault(row.venue, {"days": set(), "first": row})
			hit["days"].add(row.day)
			if row.day < hit["first"].day:
				hit["first"] = row
		who = _who([hit["first"] for hit in clashes.values() if hit["first"].get("doctype") != "Exam Plan"])
		return {
			"total": len(self.dates),
			"venues": {
				venue: {"clashes": len(hit["days"]), "reason": self._reason(hit["first"], who)}
				for venue, hit in clashes.items()
			},
		}

	def _bookings(self):
		"""Class sessions and exam sittings that overlap the slot on its dates."""
		rows = self._sessions() + self._exams()
		names = _course_names({r.course for r in rows})
		for r in rows:
			r.course = names.get(r.course) or r.course or r.name
		return rows

	def _sessions(self):
		filters = {"name": ["not in", self.exclude]} if self.exclude else {}
		rows = frappe.get_all(
			"Time Table",
			filters={
				**filters,
				"schedule_date": ["in", self.dates],
				"venue": ["is", "set"],
				"docstatus": ["<", 2],
				"is_cancelled": 0,
				"from_time": ["<", self.slot.to_time],
				"to_time": [">", self.slot.from_time],
			},
			fields=["name", "venue", "schedule_date", "from_time", "to_time", "course", "class_name",
				"based_on", "instructor"],
		)
		for r in rows:
			r.day = getdate(r.schedule_date)
		return rows

	def _exams(self):
		from slcm.slcm.utils.exam_timetable import get_exam_bookings

		days = set(self.dates)
		rows = []
		for e in get_exam_bookings(None, min(days), max(days)):
			day = getdate(e.exam_date)
			if day in days and _overlaps(self.slot.from_time, self.slot.to_time, e.start_time, e.end_time):
				rows.append(frappe._dict(
					doctype="Exam Plan", name=e.exam_plan, venue=e.venue, day=day, course=e.course,
					from_time=e.start_time, to_time=e.end_time,
				))
		return rows

	def _reason(self, row, who):
		"""'22-12-2026: Contract Law · Section A · Dr Rao (05:00 PM - 05:50 PM)'"""
		if row.get("doctype") == "Exam Plan":
			label = _("Exam · {0}").format(row.course)
		else:
			label = " · ".join(p for p in (row.course, *who.get(row.name, ())) if p)
		return _("{0}: {1} ({2} – {3})").format(  # noqa: RUF001
			formatdate(row.day), label, format_time_12h(row.from_time), format_time_12h(row.to_time)
		)


def _edited_sessions(time_table, scope):
	"""The sessions an edit replaces: this one, or it and the following ones."""
	if not time_table:
		return []
	if scope != "future":
		return [time_table]
	from slcm.slcm.doctype.classes.class_time_table import _series

	tt = frappe.get_doc("Time Table", time_table)
	_root, names = _series(tt)
	return frappe.get_all(
		"Time Table", filters={"name": ["in", names], "schedule_date": [">=", tt.schedule_date]}, pluck="name"
	)


def _who(sessions):
	"""{session: (section, faculty names)} for Time Table rows, shown in place
	of class and session IDs, which users don't recognise."""
	if not sessions:
		return {}
	faculty = {}
	for f in frappe.get_all(
		FACULTY_CHILD,
		filters={"parenttype": "Time Table", "parentfield": FACULTY_FIELD, "parent": ["in", [r.name for r in sessions]]},
		fields=["parent", "faculty"],
		order_by="idx asc",
	):
		faculty.setdefault(f.parent, []).append(str(f.faculty))
	for r in sessions:  # older sessions have only the lead
		if not faculty.get(r.name) and r.instructor:
			faculty[r.name] = [str(r.instructor)]
	fac_names = _faculty_names(sorted({f for ids in faculty.values() for f in ids}))
	sections = _sections({r.class_name for r in sessions if r.class_name})
	return {
		r.name: (
			_("Combined Class") if r.based_on == "Combined Class" else sections.get(r.class_name, ""),
			", ".join(fac_names.get(f, f) for f in faculty.get(r.name, [])),
		)
		for r in sessions
	}


def _sections(class_names):
	"""{class: 'Section A' or its group name}."""
	if not class_names:
		return {}
	rows = frappe.get_all(
		"Classes", filters={"name": ["in", list(class_names)]}, fields=["name", "section", "group_name"]
	)
	return {
		r.name: _("Section {0}").format(r.section) if r.section else (r.group_name or "")
		for r in rows
	}
