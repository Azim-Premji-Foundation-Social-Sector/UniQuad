"""Time Table page (desk page `timetable`).

A frappe-ui app (frontend/src/timetable) that shows one Academic Term's
sessions on a calendar, filtered by programme, year, section, course, faculty
and combined classes. Editing, swapping, cancelling and deleting a session
reuse the desk dialogs of class_time_table.js, so the rules stay in one place.

Every read goes through frappe.get_list, so a user sees only the Time Table
entries their permissions allow.
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, getdate, nowdate

from slcm.slcm.page.timetable.session_query import SessionQuery, matching_classes, series_roots
from slcm.utils.vite_assets import get_entry_assets

BUNDLE_ENTRY = "src/timetable/main.js"  # key in slcm/public/frontend/manifest.json
COMBINED = "Combined Class"
# Longest date range one get_sessions_in_range call reads (the Agenda view
# shows three months)
MAX_RANGE_DAYS = 100
# Most sessions Delete Sessions lists at once
MAX_LISTED_SESSIONS = 1500
SESSION_FIELDS = [
	"name",
	"title",
	"class_name",
	"based_on",
	"course",
	"section",
	"programme",
	"schedule_date",
	"from_time",
	"to_time",
	"venue",
	"instructor",
	"is_cancelled",
	"session_status",
	"parent_schedule",
]


@frappe.whitelist(methods=["GET"])
def get_bootstrap() -> dict:
	"""Everything the page needs before the first render: built assets, the
	Academic Years and Terms to pick from, and what the user may do."""
	_check_access()
	assets = get_entry_assets(BUNDLE_ENTRY)
	if not assets:
		frappe.throw(
			_("Time Table page assets are not built. Run `bench build --app slcm`."),
			title=_("Assets missing"),
		)
	years, terms = _years_and_terms()
	return {
		"assets": assets,
		"years": years,
		"terms": terms,
		"today": nowdate(),
		"can": {
			"create": bool(frappe.has_permission("Time Table", "create")),
			"write": bool(frappe.has_permission("Time Table", "write")),
			"delete": bool(frappe.has_permission("Time Table", "delete")),
		},
	}


@frappe.whitelist(methods=["GET"])
def get_filter_options(academic_term: str) -> dict:
	"""Programmes, years, sections, courses and faculty of the term's classes."""
	_check_access()
	classes = _term_classes(academic_term)
	faculty = frappe.get_all(
		"Class Faculty",
		filters={"parenttype": "Classes", "parent": ["in", [c.name for c in classes] or [""]]},
		fields=["faculty", "faculty_name"],
	)
	return {
		"programmes": _options((c.programme, c.programme) for c in classes),
		"years": sorted({cint(c.year_no) for c in classes if c.year_no}),
		"sections": _options((c.section, c.section) for c in classes),
		"courses": _options((c.course, c.course_name or c.course) for c in classes),
		"faculty": _options((str(f.faculty), f.faculty_name or str(f.faculty)) for f in faculty),
	}


@frappe.whitelist(methods=["GET"])
def get_sessions(filters: str | dict) -> list[dict]:
	"""The term's sessions that match the filters, one dict per calendar event.

	filters: academic_term (required), programme, year_no, section, course,
	faculty, combined_only, series (first sessions of the series to show)."""
	_check_access()
	f = _parse_filters(filters)
	rows = frappe.get_list(
		"Time Table",
		filters=_session_list_filters(f),
		fields=SESSION_FIELDS,
		order_by="schedule_date asc, from_time asc",
		limit_page_length=0,
	)
	return _build_filtered_events(f, rows)


@frappe.whitelist(methods=["GET"])
def get_sessions_page(filters: str | dict, offset: int = 0, limit: int = 500) -> dict:
	"""Paginated sessions for an Academic Term so large terms report real load progress."""
	_check_access()
	f = _parse_filters(filters)
	list_filters = _session_list_filters(f)
	start = max(0, cint(offset))
	page_size = min(max(1, cint(limit) or 500), 1000)

	total = None
	if start == 0:
		count_rows = frappe.get_list(
			"Time Table",
			filters=list_filters,
			fields=[{"COUNT": "*", "as": "total"}],
			limit_page_length=1,
		)
		total = cint(count_rows[0].total) if count_rows else 0

	rows = frappe.get_list(
		"Time Table",
		filters=list_filters,
		fields=SESSION_FIELDS,
		order_by="schedule_date asc, from_time asc",
		limit_start=start,
		limit_page_length=page_size,
	)
	return {
		"sessions": _build_filtered_events(f, rows),
		"count": len(rows),
		"offset": start,
		"total": total,
	}


@frappe.whitelist(methods=["GET"])
def get_sessions_in_range(filters: str | dict, from_date: str, to_date: str) -> list[dict]:
	"""The sessions matching the filters between two dates (at most
	MAX_RANGE_DAYS), filtered in the database. The calendar asks for the
	weeks it shows instead of the whole term."""
	_check_access()
	f = _parse_filters(filters)
	start = getdate(from_date)
	end = min(getdate(to_date), getdate(add_days(start, MAX_RANGE_DAYS - 1)))
	if date_diff(end, start) < 0:
		return []
	list_filters = SessionQuery(f).list_filters(start, end)
	if list_filters is None:
		return []
	rows = frappe.get_list(
		"Time Table",
		filters=list_filters,
		fields=SESSION_FIELDS,
		order_by="schedule_date asc, from_time asc",
		limit_page_length=0,
	)
	return _session_events(rows)


@frappe.whitelist(methods=["GET"])
def get_session_counts(filters: str | dict) -> dict:
	"""How many sessions match the filters in the whole term, and how many of
	them are cancelled, without reading the sessions themselves."""
	_check_access()
	f = _parse_filters(filters)
	list_filters = SessionQuery(f).list_filters()
	if list_filters is None:
		return {"total": 0, "cancelled": 0}
	rows = frappe.get_list(
		"Time Table",
		filters=list_filters,
		fields=["is_cancelled", {"COUNT": "*", "as": "total"}],
		group_by="is_cancelled",
		order_by="is_cancelled asc",
		limit_page_length=0,
	)
	return {
		"total": sum(cint(r.total) for r in rows),
		"cancelled": sum(cint(r.total) for r in rows if cint(r.is_cancelled)),
	}


@frappe.whitelist(methods=["GET"])
def get_sessions_by_date(filters: str | dict, from_date: str, to_date: str) -> dict:
	"""The sessions Delete / Swap Sessions lists: those matching the page
	filters between two dates. Sessions in which attendance was taken are
	marked locked, as Delete and Swap keep them. At most MAX_LISTED_SESSIONS
	at once."""
	from slcm.slcm.doctype.classes.class_time_table import _with_attendance

	_check_access()
	f = _parse_filters(filters)
	start, end = getdate(from_date), getdate(to_date)
	if date_diff(end, start) < 0:
		frappe.throw(_("The To date cannot be before the From date."))
	list_filters = SessionQuery(f).list_filters(start, end)
	if list_filters is None:
		return {"sessions": [], "total": 0}
	rows = frappe.get_list(
		"Time Table",
		filters=list_filters,
		fields=SESSION_FIELDS,
		order_by="schedule_date asc, from_time asc",
		limit_page_length=MAX_LISTED_SESSIONS + 1,
	)
	if len(rows) > MAX_LISTED_SESSIONS:
		frappe.throw(
			_("More than {0} sessions match. Choose fewer dates or add filters.").format(MAX_LISTED_SESSIONS),
			title=_("Too many sessions"),
		)
	events = _session_events(rows)
	taken = _with_attendance([e["name"] for e in events])
	for e in events:
		e["locked"] = e["name"] in taken
	return {"sessions": events, "total": len(events)}


def _parse_filters(filters: str | dict) -> frappe._dict:
	f = frappe._dict(json.loads(filters) if isinstance(filters, str) else filters)
	if not f.academic_term:
		frappe.throw(_("Select an Academic Term."))
	return f


def _session_list_filters(f: frappe._dict) -> dict:
	list_filters = {"academic_term": f.academic_term, "docstatus": ["<", 2]}
	if cint(f.combined_only):
		list_filters["based_on"] = COMBINED
	return list_filters


def _session_events(rows: list[frappe._dict]) -> list[dict]:
	if not rows:
		return []
	names = [r.name for r in rows]
	combined = _child_values("Time Table Combined Class", names, "class_name")
	faculty = _child_values("Class Faculty", names, "faculty")
	return _events(rows, combined, faculty)


def _build_filtered_events(f: frappe._dict, rows: list[frappe._dict]) -> list[dict]:
	if not rows:
		return []
	names = [r.name for r in rows]
	combined = _child_values("Time Table Combined Class", names, "class_name")
	faculty = _child_values("Class Faculty", names, "faculty")

	roots = set(series_roots(f))
	if roots:
		rows = [r for r in rows if r.name in roots or r.parent_schedule in roots]
	wanted = matching_classes(f)
	if wanted is not None:
		rows = [r for r in rows if wanted & ({r.class_name} | set(combined.get(r.name, [])))]
	if f.faculty:
		rows = [
			r
			for r in rows
			if str(f.faculty) in faculty.get(r.name, []) or str(r.instructor or "") == str(f.faculty)
		]
	return _events(rows, combined, faculty)


@frappe.whitelist(methods=["GET"])
def get_calendar_days(academic_term: str) -> list[dict]:
	"""Institutional Calendar entries (holidays, exams, events) within the term."""
	_check_access()
	start, end = frappe.db.get_value("Academic Term", academic_term, ["term_start_date", "term_end_date"])
	if not (start and end):
		return []
	rows = frappe.get_all(
		"Institutional Calendar",
		filters={"status": "Active", "start_date": ["<=", end], "end_date": [">=", start]},
		fields=["name", "name1", "entry_type", "start_date", "end_date"],
		order_by="start_date asc",
	)
	return [
		{
			"name": r.name,
			"title": r.name1,
			"type": r.entry_type,
			"start_date": str(r.start_date),
			"end_date": str(r.end_date or r.start_date),
		}
		for r in rows
	]


# ---------------------------------------------------------------- helpers


def _check_access():
	if not frappe.has_permission("Time Table", "read"):
		frappe.throw(_("You are not permitted to view the Time Table."), frappe.PermissionError)


def _years_and_terms():
	years = frappe.get_all(
		"Academic Year",
		fields=["name", "is_current_year", "year_start_date"],
		order_by="year_start_date desc",
	)
	terms = frappe.get_all(
		"Academic Term",
		filters={"academic_year": ["in", [y.name for y in years] or [""]]},
		fields=["name", "academic_year", "term_name", "term_start_date", "term_end_date", "status"],
		order_by="term_start_date asc",
	)
	today = getdate()
	current_term = next(
		(
			t.name
			for t in terms
			if t.term_start_date
			and t.term_end_date
			and getdate(t.term_start_date) <= today <= getdate(t.term_end_date)
		),
		None,
	)
	return (
		[{"value": y.name, "label": y.name, "current": bool(y.is_current_year)} for y in years],
		[
			{
				"value": t.name,
				"label": t.term_name or t.name,
				"academic_year": t.academic_year,
				"start_date": str(t.term_start_date or ""),
				"end_date": str(t.term_end_date or ""),
				"current": t.name == current_term,
			}
			for t in terms
		],
	)


def _term_classes(academic_term):
	return frappe.get_list(
		"Classes",
		filters={"academic_term": academic_term},
		fields=[
			"name",
			"programme",
			"year_no",
			"section",
			"group_name",
			"course",
			"course_name",
			"class_type",
		],
		limit_page_length=0,
	)


def _child_values(doctype, parents, field):
	"""{parent: [value, ...]} of a Time Table child table."""
	out = {}
	for row in frappe.get_all(
		doctype,
		filters={"parenttype": "Time Table", "parent": ["in", parents]},
		fields=["parent", field],
		order_by="idx asc",
	):
		if row.get(field):
			out.setdefault(row.parent, []).append(str(row.get(field)))
	return out


def _events(rows, combined, faculty):
	names = [r.name for r in rows] or [""]
	marked = set(
		frappe.get_all(
			"Attendance Session",
			filters={"class_schedule": ["in", names], "attendance_marked": 1},
			pluck="class_schedule",
		)
	)
	courses = {
		c.name: c.course_name
		for c in frappe.get_all(
			"Course",
			filters={"name": ["in", list({r.course for r in rows if r.course}) or [""]]},
			fields=["name", "course_name"],
		)
	}
	people = {
		str(p.name): " ".join(x for x in (p.first_name, p.last_name) if x)
		for p in frappe.get_all(
			"Faculty",
			filters={"name": ["in", list({x for v in faculty.values() for x in v}) or [""]]},
			fields=["name", "first_name", "last_name"],
		)
	}
	today = getdate()
	return [
		{
			"name": r.name,
			"title": r.title or courses.get(r.course) or r.course or r.name,
			"course": r.course,
			"course_name": courses.get(r.course) or r.course,
			"class_name": r.class_name or (combined.get(r.name) or [None])[0],
			"classes": combined.get(r.name) or ([r.class_name] if r.class_name else []),
			"combined": r.based_on == COMBINED,
			"programme": r.programme,
			"section": r.section,
			"date": str(r.schedule_date),
			"from_time": _hhmm(r.from_time),
			"to_time": _hhmm(r.to_time),
			"venue": r.venue,
			"faculty": [people.get(x, x) for x in faculty.get(r.name, [])],
			"status": "Cancelled" if r.is_cancelled else (r.session_status or "Scheduled"),
			"cancelled": bool(r.is_cancelled),
			"attendance_marked": r.name in marked,
			"is_past": getdate(r.schedule_date) < today,
		}
		for r in rows
	]


def _hhmm(value):
	h, m = str(value or "0:0").split(":")[:2]
	return f"{int(h):02d}:{int(m):02d}"


def _options(pairs):
	seen = {}
	for value, label in pairs:
		if value and value not in seen:
			seen[value] = label or value
	return sorted(
		({"value": v, "label": lbl} for v, lbl in seen.items()), key=lambda o: str(o["label"]).lower()
	)
