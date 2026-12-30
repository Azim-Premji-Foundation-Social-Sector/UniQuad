# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Time Table series from a slot pattern: a start date, a repeat, and one or
more time slots (per weekday when weekly), each with an optional venue.

Shared by Bulk Time Table (Classes list), Create Time Table (Classes form) and
Combine Class. plan() and create() run the same checks, so what gets created
is what the preview showed, re-checked at the moment of creation.

Every slot becomes one series: its first created session is the root, the
rest point at it through parent_schedule, so "apply to future occurrences"
works on them as on any repeated entry. A slot whose first dates are blocked
simply starts on its first free date.
"""

import copy
import json
from datetime import timedelta

import frappe
from dateutil.relativedelta import relativedelta
from frappe import _
from frappe.utils import cint, formatdate, getdate, to_timedelta

from slcm.slcm.doctype.institutional_calendar.institutional_calendar import DEFAULT_WEEKLY_OFF_DAYS
from slcm.slcm.doctype.time_table.session_faculty import faculty_bookings, faculty_ids
from slcm.slcm.doctype.time_table.time_table import (
	format_time_12h,
	publish_bulk_progress,
	quiet_bulk_operation,
)

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
REPEATS = ("Never", "Daily", "Weekly", "Monthly")
# Institutional Calendar entry types each skip option covers
EXAM_ENTRY_TYPES = ("Exam",)
OTHER_ENTRY_TYPES = ("Event", "Orientation", "Other")
# One request inserts every session (plus its Attendance Session); keep a run
# well inside the web request timeout.
MAX_SESSIONS = 600

OK, WARNING, SKIPPED = "ok", "warning", "skipped"
# Progress label the dialogs map onto their progress bar (slcm_dialog.js run_busy)
PROGRESS_LABEL = "Scheduling"


def parse_schedule(payload) -> frappe._dict:
	"""Dates, repeat, exclusions and slots of a dialog payload. A payload with
	a single from_time / to_time / venue (older callers) is read as one slot."""
	if isinstance(payload, str):
		payload = json.loads(payload)
	payload = frappe._dict(payload or {})
	sched = frappe._dict(
		start_date=payload.start_date or payload.schedule_date,
		repeat=payload.repeat or payload.repeat_frequency or "Never",
		repeats_till=payload.repeats_till,
		# Holidays are skipped unless the caller says otherwise
		skip_holidays=cint(payload.skip_holidays if payload.skip_holidays is not None else 1),
		skip_exams=cint(payload.skip_exams),
		skip_others=cint(payload.skip_others),
	)
	_parse_dates(sched)
	slots = payload.slots
	if not slots and payload.from_time:
		weekday = sched.start_date.strftime("%A")
		slots = [
			{
				"day": weekday,
				"from_time": payload.from_time,
				"to_time": payload.to_time,
				"venue": payload.venue,
			}
		]
	sched.slots = _parse_slots(slots or [], sched.repeat)
	return sched


class SlotSchedule:
	"""Plan and create the series of one session target: a Class, or the
	Classes of a combined session, all taking every session together."""

	def __init__(self, sched, class_names, faculty=None, display=None):
		self.sched = sched
		self.class_names = list(class_names)
		self.faculty = faculty_ids(faculty)
		# class_name / course / group shown on each planned session
		self.display = frappe._dict(display or {})

	def plan(self) -> dict:
		self._load()
		sessions = [
			self._session(slot, day) for slot in self.sched.slots for day in slot_dates(self.sched, slot)
		]
		sessions.sort(key=lambda s: (s["date"], s["from_time"]))
		_describe_conflicts(sessions)
		return {"summary": self._summary(sessions), "sessions": sessions}

	def create(self, plan, base, on_root=None) -> dict:
		"""Insert every planned session that isn't skipped. base: the Time Table
		fields all sessions share (based_on, class or combined classes, title ...).
		on_root(root_name, info) runs once a series is complete."""
		from slcm.slcm.doctype.class_schedule_log.class_schedule_log import add_log, no_schedule_log

		to_create = [s for s in plan["sessions"] if s["status"] != SKIPPED]
		_check_count(len(to_create))

		roots, series = {}, {}
		total = len(to_create)
		with quiet_bulk_operation(), no_schedule_log():
			publish_bulk_progress(PROGRESS_LABEL, 0, total)
			for i, s in enumerate(to_create, 1):
				doc = self._new_doc(base, s, roots.get(s["series"]))
				doc.insert(ignore_permissions=True)
				if s["series"] not in roots:
					roots[s["series"]] = doc.name
					series[doc.name] = frappe._dict(first=s["date"], last=s["date"], count=0, slot=s)
				info = series[roots[s["series"]]]
				info.last, info.count = s["date"], info.count + 1
				publish_bulk_progress(PROGRESS_LABEL, i, total)

		for root, info in series.items():
			self._finish_series(root, info, on_root, add_log)

		summary = plan["summary"]
		root_names = list(series)
		return {
			"name": root_names[0],
			"roots": root_names,
			# Where the Time Table page opens to show what was created
			"academic_term": frappe.db.get_value("Time Table", root_names[0], "academic_term"),
			"first_date": str(to_create[0]["date"]),
			"created": total,
			"sessions": total,
			"skipped": summary["skipped"],
			"warnings": summary["warnings"],
			"series": len(series),
		}

	# ---------------- creation ----------------

	def _new_doc(self, base, s, root):
		doc = frappe.get_doc(
			{
				**copy.deepcopy(base),
				"doctype": "Time Table",
				"faculty": [{"faculty": f} for f in self.faculty],
				"instructor": self.faculty[0] if self.faculty else None,
				"schedule_date": s["date"],
				"from_time": s["from_time"],
				"to_time": s["to_time"],
				"venue": s["venue"] or None,
				"repeat_frequency": "Never",
				"parent_schedule": root,
			}
		)
		doc.flags.allow_non_teaching_day = bool(s["holiday"])
		return doc

	def _finish_series(self, root, info, on_root, add_log):
		# The root carries the series' repeat settings, set after the fact so its
		# own after_insert doesn't generate a second copy of the occurrences.
		# Repeats Till is the last session created, so it stays inside the term.
		repeat = self.sched.repeat
		if repeat != "Never" and info.count > 1:
			frappe.db.set_value(
				"Time Table",
				root,
				{"repeat_frequency": repeat, "repeats_till": info.last},
				update_modified=False,
			)
		if on_root:
			on_root(root, info)
		slot = info.slot
		details = (
			f"{info.count} session(s), {repeat if info.count > 1 else 'Once'}, "
			f"{format_time_12h(slot['from_time'])} – {format_time_12h(slot['to_time'])}"  # noqa: RUF001
			+ (f", {slot['venue']}" if slot["venue"] else "")
			+ (f", {formatdate(info.first)} to {formatdate(info.last)}" if info.count > 1 else "")
		)
		for class_name in self.class_names:
			add_log(class_name, "Created", root, info.first, details)

	# ---------------- planning ----------------

	def _session(self, slot, day):
		status, reason, conflict = self._skip_reason(slot, day)
		conflicts = [conflict] if conflict else []
		holiday = self.non_teaching.get(day)
		if status == OK:
			notes, conflicts = self._faculty_notes(slot, day)
			if holiday:
				notes.append(_("On a non-teaching day: {0}").format(holiday))
			if notes:
				status, reason = WARNING, "; ".join(notes)
		d = self.display
		return {
			"class_name": d.class_name or ", ".join(self.class_names),
			"course": d.course or "",
			"group": d.group or "",
			"faculty": list(self.faculty),
			"instructor": self.faculty[0] if self.faculty else "",
			"faculty_name": ", ".join(self.faculty_names.get(f, f) for f in self.faculty),
			"venue": slot.venue,
			"date": str(day),
			"weekday": day.strftime("%A"),
			"from_time": slot.from_time,
			"to_time": slot.to_time,
			"series": f"{slot.day or 'all'}|{slot.from_time}",
			"holiday": 1 if holiday else 0,
			"status": status,
			"reason": reason,
			# The record a skip clashes with ({doctype, name}), so it can be opened
			"conflict": conflict,
			# Every session it overlaps (the skip's clash, or the faculty's other
			# classes), described by _describe_conflicts
			"conflicts": conflicts,
		}

	def _skip_reason(self, slot, day):
		"""(status, reason, conflict): conflict is the {doctype, name} a clash is with."""
		ft, tt = slot.from_time, slot.to_time
		start, end = self.term
		if start and end and not (start <= day <= end):
			return SKIPPED, _("Outside the term ({0} – {1})").format(formatdate(start), formatdate(end)), None  # noqa: RUF001
		holiday = self.non_teaching.get(day)
		if holiday and self.sched.skip_holidays:
			return SKIPPED, holiday, None
		if day in self.calendar_skip:
			return SKIPPED, self.calendar_skip[day], None
		clash = _first_clash(self.by_class.get(day), ft, tt)
		if clash:
			return (
				SKIPPED,
				_("Class already scheduled {0} – {1} ({2})").format(  # noqa: RUF001
					format_time_12h(clash.from_time), format_time_12h(clash.to_time), _booked_by(clash)
				),
				_conflict(clash),
			)
		clash = slot.venue and _first_clash(self.by_venue.get((slot.venue, day)), ft, tt)
		if clash:
			return (
				SKIPPED,
				_("{0} booked for {1} ({2} – {3})").format(  # noqa: RUF001
					slot.venue,
					_booked_by(clash),
					format_time_12h(clash.from_time),
					format_time_12h(clash.to_time),
				),
				_conflict(clash),
			)
		return OK, "", None

	def _faculty_notes(self, slot, day):
		"""(notes, conflicts): a note and the clashing session per busy faculty."""
		notes, conflicts = [], []
		for fid in self.faculty:
			busy = _first_clash(self.by_faculty.get((fid, day)), slot.from_time, slot.to_time)
			if busy:
				notes.append(
					_("{0} also teaching {1} at this time").format(
						self.faculty_names.get(fid, fid), busy.course
					)
				)
				conflicts.append(_conflict(busy))
		return notes, conflicts

	def _summary(self, sessions):
		s = self.sched
		return {
			"create": sum(1 for x in sessions if x["status"] != SKIPPED),
			"warnings": sum(1 for x in sessions if x["status"] == WARNING),
			"skipped": sum(1 for x in sessions if x["status"] == SKIPPED),
			"start_date": str(s.start_date),
			"end_date": str(s.repeats_till),
			"repeat": s.repeat,
			"slots": [
				{"day": x.day, "from_time": x.from_time, "to_time": x.to_time, "venue": x.venue}
				for x in s.slots
			],
			"max_sessions": MAX_SESSIONS,
		}

	# ---------------- what is already booked ----------------

	def _load(self):
		"""Everything the checks need for the whole range, fetched once."""
		from slcm.slcm.doctype.institutional_calendar.institutional_calendar import (
			get_non_teaching_dates_in_range,
		)

		start, end = self.sched.start_date, self.sched.repeats_till
		self.venues = sorted({s.venue for s in self.sched.slots if s.venue})
		_check_venues(self.venues)
		self.term = self._term_window()
		self.non_teaching = get_non_teaching_dates_in_range(start, end)
		self.calendar_skip = self._calendar_skip(start, end)
		self.faculty_names = _faculty_names(self.faculty)
		self._load_bookings(start, end)

	def _term_window(self):
		"""Dates every class can meet on: the overlap of their Academic Terms."""
		terms = frappe.get_all("Classes", filters={"name": ["in", self.class_names]}, pluck="academic_term")
		rows = frappe.get_all(
			"Academic Term",
			filters={"name": ["in", [t for t in terms if t] or [""]]},
			fields=["term_start_date", "term_end_date"],
		)
		starts = [getdate(r.term_start_date) for r in rows if r.term_start_date]
		ends = [getdate(r.term_end_date) for r in rows if r.term_end_date]
		return (max(starts) if starts else None, min(ends) if ends else None)

	def _calendar_skip(self, start, end):
		from slcm.slcm.doctype.institutional_calendar.institutional_calendar import get_calendar_entries

		skip_types = (EXAM_ENTRY_TYPES if self.sched.skip_exams else ()) + (
			OTHER_ENTRY_TYPES if self.sched.skip_others else ()
		)
		skip = {}
		if not skip_types:
			return skip
		for entry in get_calendar_entries(start, end):
			if entry.entry_type not in skip_types:
				continue
			day = max(getdate(entry.start_date), start)
			while day <= min(getdate(entry.end_date), end):
				skip.setdefault(day, f"{entry.entry_type}: {entry.name1}")
				day += timedelta(days=1)
		return skip

	def _load_bookings(self, start, end):
		from slcm.slcm.doctype.time_table.combined_class import combined_time_table_names
		from slcm.slcm.utils.exam_timetable import get_exam_bookings

		live = {"schedule_date": ["between", [start, end]], "docstatus": ["<", 2], "is_cancelled": 0}
		fields = [
			"name",
			"class_name",
			"venue",
			"instructor",
			"schedule_date",
			"from_time",
			"to_time",
			"course",
			"academic_term",
			"based_on",
		]
		combined = combined_time_table_names(self.class_names)
		or_filters = {
			"class_name": ["in", self.class_names],
			"venue": ["in", self.venues or [""]],
			"instructor": ["in", self.faculty or [""]],
		}
		if combined:
			or_filters["name"] = ["in", combined]
		existing = frappe.get_all("Time Table", filters=live, or_filters=or_filters, fields=fields)
		faculty_rows = faculty_bookings(self.faculty, start, end)
		exams = [e for e in get_exam_bookings(None, start, end) if e.venue in self.venues]

		# Reasons name the course, not its ID, so users can recognise the clash
		names = _course_names({r.course for r in existing + faculty_rows} | {e.course for e in exams})
		for row in existing + faculty_rows:
			row.course = names.get(row.course) or row.course or row.name

		mine = set(self.class_names)
		combined = set(combined)
		self.by_class, self.by_venue, self.by_faculty = {}, {}, {}
		for row in existing:
			day = getdate(row.schedule_date)
			if row.class_name in mine or row.name in combined:
				self.by_class.setdefault(day, []).append(row)
			if row.venue:
				self.by_venue.setdefault((row.venue, day), []).append(row)
			if row.instructor:
				self.by_faculty.setdefault((str(row.instructor), day), []).append(row)
		for row in faculty_rows:
			self.by_faculty.setdefault((str(row.faculty), getdate(row.schedule_date)), []).append(row)
		for exam in exams:
			self.by_venue.setdefault((exam.venue, getdate(exam.exam_date)), []).append(
				frappe._dict(
					doctype="Exam Plan",
					name=exam.exam_plan,
					from_time=exam.start_time,
					to_time=exam.end_time,
					course=f"Exam · {names.get(exam.course) or exam.course}",
				)
			)


def slot_dates(sched, slot):
	"""Candidate dates of one slot, before any skip rule."""
	start, end = sched.start_date, sched.repeats_till
	if sched.repeat == "Never":
		return [start]
	if sched.repeat == "Daily":
		# Sundays are never teaching days; leave them out rather than list each as skipped
		days = (start + timedelta(days=i) for i in range((end - start).days + 1))
		return [d for d in days if not (sched.skip_holidays and d.strftime("%A") in DEFAULT_WEEKLY_OFF_DAYS)]
	if sched.repeat == "Monthly":
		out, n = [], 0
		while (day := start + relativedelta(months=n)) <= end:
			out.append(day)
			n += 1
		return out
	# Weekly: every matching weekday in the range
	target = WEEKDAYS.index(slot.day)
	first = start + timedelta(days=(target - start.weekday()) % 7)
	return [first + timedelta(weeks=i) for i in range((end - first).days // 7 + 1)] if first <= end else []


def _parse_dates(sched):
	if sched.repeat not in REPEATS:
		frappe.throw(_("Invalid Repeat option {0}.").format(sched.repeat))
	if not sched.start_date:
		frappe.throw(_("Select the Start Date."))
	sched.start_date = getdate(sched.start_date)
	if sched.repeat == "Never":
		sched.repeats_till = sched.start_date
		return
	if not sched.repeats_till:
		frappe.throw(_("Select the Repeats Till date."))
	sched.repeats_till = getdate(sched.repeats_till)
	if sched.repeats_till < sched.start_date:
		frappe.throw(_("Repeats Till cannot be before the Start Date."))
	if (sched.repeats_till - sched.start_date).days > 366:
		frappe.throw(_("Repeats Till must be within a year of the Start Date."))


def _parse_slots(raw, repeat):
	"""[{day, from_time, to_time, venue}]; a day may have several slots (e.g. a
	morning and an afternoon session). day is only used when weekly."""
	slots = []
	for d in raw:
		d = frappe._dict(d)
		if repeat == "Weekly":
			if d.day not in WEEKDAYS:
				frappe.throw(_("Invalid weekday {0}.").format(d.day))
		else:
			d.day = None
		slots.append(frappe._dict(day=d.day, from_time=d.from_time, to_time=d.to_time, venue=d.venue or None))
	if not slots:
		frappe.throw(
			_("Select at least one day of the week.")
			if repeat == "Weekly"
			else _("Add at least one time slot.")
		)

	by_day = {}
	for slot in slots:
		label = _(slot.day) if slot.day else _("the session")
		if not (slot.from_time and slot.to_time):
			frappe.throw(_("Set the Start and End time for {0}.").format(label))
		slot.from_time, slot.to_time = _normalise_time(slot.from_time), _normalise_time(slot.to_time)
		if to_timedelta(slot.from_time) >= to_timedelta(slot.to_time):
			frappe.throw(_("End time must be after Start time for {0}.").format(label))
		for other in by_day.get(slot.day, []):
			if _overlaps(slot.from_time, slot.to_time, other.from_time, other.to_time):
				frappe.throw(
					_("Time slots {0} – {1} and {2} – {3} on {4} overlap.").format(  # noqa: RUF001
						format_time_12h(other.from_time),
						format_time_12h(other.to_time),
						format_time_12h(slot.from_time),
						format_time_12h(slot.to_time),
						label,
					)
				)
		by_day.setdefault(slot.day, []).append(slot)
	return sorted(slots, key=lambda x: (WEEKDAYS.index(x.day) if x.day else 0, x.from_time))


def _check_count(count):
	if not count:
		frappe.throw(_("Nothing to create - every session was skipped."), title=_("Nothing to Create"))
	if count > MAX_SESSIONS:
		frappe.throw(
			_(
				"This run would create {0} sessions; the limit is {1}. Shorten the date range or use fewer slots."
			).format(count, MAX_SESSIONS),
			title=_("Too Many Sessions"),
		)


def _check_venues(venues):
	if not venues:
		return
	rows = frappe.get_all("Venue Master", filters={"name": ["in", venues]}, fields=["name", "is_active"])
	unknown = set(venues) - {r.name for r in rows}
	if unknown:
		frappe.throw(_("Venue(s) not found: {0}").format(", ".join(sorted(unknown))))
	inactive = sorted(r.name for r in rows if not cint(r.is_active))
	if inactive:
		frappe.throw(_("Venue {0} is inactive.").format(", ".join(inactive)))


def _faculty_names(faculty):
	if not faculty:
		return {}
	rows = frappe.get_all(
		"Faculty", filters={"name": ["in", faculty]}, fields=["name", "first_name", "last_name"]
	)
	return {str(f.name): " ".join(p for p in (f.first_name, f.last_name) if p) or str(f.name) for f in rows}


def _course_names(courses):
	courses = [c for c in courses if c]
	if not courses:
		return {}
	rows = frappe.get_all("Course", filters={"name": ["in", courses]}, fields=["name", "course_name"])
	return {r.name: r.course_name for r in rows if r.course_name}


def _booked_by(row):
	"""A clash as users can find it: the course, then the class (or Combined
	Class) and its Academic Term. The class calendar and the Time Table page
	show only one class or one term, so a booking of another class or term,
	or one with no class or term, is otherwise hard to find."""
	if row.get("doctype") == "Exam Plan":
		return row.course
	who = row.class_name or (_("Combined Class") if row.based_on == "Combined Class" else _("no class"))
	term = row.academic_term or _("no Academic Term")
	return f"{row.course} · {who}, {term}"


def _conflict(row):
	return {"doctype": row.get("doctype") or "Time Table", "name": row.name, "course": row.course or ""}


def _describe_conflicts(sessions):
	"""Add the course, class, section, faculty, date and time of each clashing
	Time Table session, so the preview says what a session overlaps."""
	names = {c["name"] for s in sessions for c in s["conflicts"] if c["doctype"] == "Time Table"}
	if not names:
		return
	rows = frappe.get_all(
		"Time Table",
		filters={"name": ["in", list(names)]},
		fields=[
			"name",
			"course",
			"class_name",
			"section",
			"instructor_name",
			"academic_term",
			"schedule_date",
			"from_time",
			"to_time",
			"based_on",
			"title",
		],
	)
	courses = _course_names({r.course for r in rows})
	faculty = {}
	for f in frappe.get_all(
		"Class Faculty",
		filters={"parenttype": "Time Table", "parent": ["in", list(names)]},
		fields=["parent", "faculty_name"],
		order_by="idx asc",
	):
		if f.faculty_name:
			faculty.setdefault(f.parent, []).append(f.faculty_name)
	info = {}
	for r in rows:
		info[r.name] = {
			"course": courses.get(r.course) or r.course or r.title or "",
			"class_name": r.class_name or (_("Combined Class") if r.based_on == "Combined Class" else ""),
			"section": r.section or "",
			"faculty": ", ".join(faculty.get(r.name) or [r.instructor_name or ""]),
			"academic_term": r.academic_term or "",
			"date": str(r.schedule_date),
			"from_time": str(r.from_time),
			"to_time": str(r.to_time),
		}
	for s in sessions:
		s["conflicts"] = [{**c, **info.get(c["name"], {})} for c in s["conflicts"]]
		if s["conflict"]:
			s["conflict"] = s["conflicts"][0]


def _first_clash(rows, from_time, to_time):
	return next((c for c in rows or [] if _overlaps(from_time, to_time, c.from_time, c.to_time)), None)


def _normalise_time(value):
	total = int(to_timedelta(value).total_seconds())
	return f"{total // 3600:02d}:{total % 3600 // 60:02d}:00"


def _overlaps(start1, end1, start2, end2):
	return to_timedelta(start1) < to_timedelta(end2) and to_timedelta(end1) > to_timedelta(start2)
