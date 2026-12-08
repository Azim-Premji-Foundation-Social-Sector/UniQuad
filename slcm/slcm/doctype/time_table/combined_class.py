# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Combined Class scheduling and roster helpers.

A Combined Class session is a single Time Table entry (and single Attendance
Session) with `based_on = "Combined Class"` and two or more `Classes` rows in
its `combined_classes` child table (`Time Table Combined Class`). Students from
every listed class form one combined attendance roster, while each student's
`Student Attendance` row records their own `Classes` ID so per-class attendance
summaries and portals update accurately for every class.
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, formatdate, getdate

from slcm.slcm.doctype.classes.class_faculty import class_faculty, faculty_display_names
from slcm.slcm.doctype.classes.classes import get_class_students
from slcm.slcm.doctype.time_table.session_faculty import faculty_ids

CHILD = "Time Table Combined Class"
FIELD = "combined_classes"


def combined_class_ids(rows) -> list[str]:
	"""Distinct Classes IDs, in order, from child rows, dicts, or plain strings."""
	ids = []
	for row in rows or []:
		cls = row if isinstance(row, str) else row.get("class_name")
		if cls and cls not in ids:
			ids.append(cls)
	return ids


def session_class_names(doc=None, *, time_table: str | None = None, attendance_session: str | None = None) -> list[str]:
	"""Every Classes ID attached to a Time Table or Attendance Session."""
	if doc is not None:
		ids = combined_class_ids(doc.get(FIELD))
		if ids:
			return ids
		if doc.get("class_name"):
			return [doc.get("class_name")]
		if doc.doctype == "Attendance Session" and doc.get("class_schedule"):
			time_table = doc.get("class_schedule")

	if attendance_session:
		ids = frappe.get_all(
			CHILD,
			filters={"parenttype": "Attendance Session", "parentfield": FIELD, "parent": attendance_session},
			pluck="class_name",
			order_by="idx asc",
			ignore_permissions=True,
		)
		if ids:
			return combined_class_ids(ids)
		sess = frappe.db.get_value(
			"Attendance Session", attendance_session, ["class_name", "class_schedule"], as_dict=True
		)
		if sess and sess.class_name:
			return [sess.class_name]
		if sess and sess.class_schedule:
			time_table = sess.class_schedule

	if time_table:
		ids = frappe.get_all(
			CHILD,
			filters={"parenttype": "Time Table", "parentfield": FIELD, "parent": time_table},
			pluck="class_name",
			order_by="idx asc",
			ignore_permissions=True,
		)
		if ids:
			return combined_class_ids(ids)
		cls = frappe.db.get_value("Time Table", time_table, "class_name")
		return [cls] if cls else []

	return []


def combined_time_table_names(class_names: list[str]) -> list[str]:
	"""Names of Time Table entries that include any of `class_names` as a combined class."""
	if not class_names:
		return []
	return frappe.get_all(
		CHILD,
		filters={"parenttype": "Time Table", "parentfield": FIELD, "class_name": ["in", list(class_names)]},
		pluck="parent",
		distinct=True,
		ignore_permissions=True,
	)


def combined_session_names(class_names: list[str]) -> list[str]:
	"""Names of Attendance Sessions that include any of `class_names` as a combined class."""
	if not class_names:
		return []
	return frappe.get_all(
		CHILD,
		filters={"parenttype": "Attendance Session", "parentfield": FIELD, "class_name": ["in", list(class_names)]},
		pluck="parent",
		distinct=True,
		ignore_permissions=True,
	)


def faculty_attendance_sessions(
	faculty_name: str,
	class_names: list[str],
	extra_filters: list | None = None,
	fields: list[str] | None = None,
	order_by: str | None = None,
	limit: int = 0,
) -> list:
	"""Attendance Sessions belonging to `faculty_name`: any session of their
	`class_names` (direct or combined) or any session where they are listed on
	the Time Table's `faculty` table or as `instructor`."""
	from slcm.slcm.doctype.time_table.session_faculty import faculty_session_filter

	comb_sessions = combined_session_names(class_names)
	tt_names = frappe.get_all(
		"Time Table",
		filters=[["docstatus", "<", 2], faculty_session_filter(faculty_name)],
		pluck="name",
		ignore_permissions=True,
	) if faculty_name else []

	or_filters = []
	if class_names:
		or_filters.append(["class_name", "in", list(class_names)])
	if comb_sessions:
		or_filters.append(["name", "in", comb_sessions])
	if faculty_name:
		or_filters.append(["instructor", "=", faculty_name])
	if tt_names:
		or_filters.append(["class_schedule", "in", tt_names])
	if not or_filters:
		return []

	return frappe.get_all(
		"Attendance Session",
		filters=list(extra_filters or []),
		or_filters=or_filters,
		fields=fields or ["name"],
		order_by=order_by or "session_date desc",
		limit_page_length=limit,
		ignore_permissions=True,
	)


def student_time_table_entries(
	class_names: list[str],
	extra_filters: list | None = None,
	fields: list[str] | None = None,
	order_by: str | None = None,
	limit: int = 0,
) -> list:
	"""Time Table rows for a student's classes (both direct and Combined Class)."""
	if not class_names:
		return []
	comb_tts = combined_time_table_names(list(class_names))
	or_filters = [["class_name", "in", list(class_names)]]
	if comb_tts:
		or_filters.append(["name", "in", comb_tts])
	return frappe.get_all(
		"Time Table",
		filters=list(extra_filters or []),
		or_filters=or_filters,
		fields=fields or ["name"],
		order_by=order_by or "schedule_date asc, from_time asc",
		limit_page_length=limit,
		ignore_permissions=True,
	)


def combined_classes_by_parent(parenttype: str, parents: list[str]) -> dict[str, list[frappe._dict]]:
	"""{parent_name: [Time Table Combined Class rows]} in one query."""
	if not parents:
		return {}
	rows = frappe.get_all(
		CHILD,
		filters={"parenttype": parenttype, "parentfield": FIELD, "parent": ["in", list(parents)]},
		fields=["parent", "class_name", "course", "course_name", "section", "group_name", "academic_term"],
		order_by="idx asc",
		ignore_permissions=True,
	)
	grouped = {}
	for row in rows:
		grouped.setdefault(row.parent, []).append(row)
	return grouped


def combined_session_label(rows, fallback: str = "") -> str:
	"""Readable label for a combined session: 'Course (Sec A + Sec B)' when
	classes share a course, else 'Course 1 (Sec A) + Course 2 (Sec B)'."""
	if not rows:
		return fallback
	courses = list(dict.fromkeys((r.get("course_name") or r.get("course") or "") for r in rows if r.get("course_name") or r.get("course")))
	if len(courses) == 1:
		groups = [r.get("section") or r.get("group_name") or r.get("class_name") for r in rows]
		groups = [g for g in groups if g]
		return f"{courses[0]} ({' + '.join(groups)})" if groups else courses[0]
	parts = []
	for r in rows:
		course = r.get("course_name") or r.get("course") or r.get("class_name") or ""
		group = r.get("section") or r.get("group_name") or ""
		parts.append(f"{course} ({group})" if group else course)
	return " + ".join(p for p in parts if p) or fallback


def student_class_map(class_names: list[str]) -> dict[str, str]:
	"""{student_id: class_name} for enrolled students across `class_names`.
	If a student appears in more than one class, the first listed class wins."""
	mapping = {}
	for class_name in combined_class_ids(class_names):
		for row in get_class_students(class_name):
			if row.student and row.student not in mapping:
				mapping[row.student] = class_name
	return mapping


def combined_roster(class_names: list[str]) -> list[frappe._dict]:
	"""Deduplicated enrolled students across `class_names` with student ID and
	class/section labels for display in the Combine Class modal and rosters."""
	class_names = combined_class_ids(class_names)
	if not class_names:
		return []

	cls_rows = {
		c.name: c
		for c in frappe.get_all(
			"Classes",
			filters={"name": ["in", class_names]},
			fields=["name", "course", "course_name", "section", "group_name", "class_type"],
			ignore_permissions=True,
		)
	}

	by_student = {}
	for cname in class_names:
		cinfo = cls_rows.get(cname) or frappe._dict(name=cname)
		group = cinfo.get("section") or cinfo.get("group_name") or ""
		course = cinfo.get("course_name") or cinfo.get("course") or cname
		label = f"{course} · {group}" if group else course
		for s in get_class_students(cname):
			if not s.student:
				continue
			entry = by_student.get(s.student)
			if entry:
				if cname not in entry.all_classes:
					entry.all_classes.append(cname)
					entry.class_labels.append(label)
				continue
			by_student[s.student] = frappe._dict(
				student=s.student,
				student_name=s.student_name or s.student,
				student_id="",
				class_name=cname,
				course_name=course,
				section=group,
				class_label=label,
				all_classes=[cname],
				class_labels=[label],
			)

	if not by_student:
		return []

	reg_ids = dict(
		frappe.get_all(
			"Student Master",
			filters={"name": ["in", list(by_student)]},
			fields=["name", "registration_id"],
			as_list=True,
			ignore_permissions=True,
		)
	)
	for student_id, entry in by_student.items():
		entry.student_id = reg_ids.get(student_id) or ""

	return sorted(by_student.values(), key=lambda r: ((r.student_name or "").lower(), r.student_id or r.student))


def _faculty_details_map(faculty_list: list[str]) -> dict[str, str]:
	if not faculty_list:
		return {}
	rows = frappe.get_all(
		"Faculty",
		filters={"name": ["in", faculty_list]},
		fields=["name", "first_name", "last_name"],
		ignore_permissions=True,
	)
	return {
		str(f.name): " ".join(p for p in (f.first_name, f.last_name) if p) or str(f.name)
		for f in rows
	}


def _parse_class_names(class_names) -> list[str]:
	if isinstance(class_names, str):
		class_names = json.loads(class_names)
	return combined_class_ids(class_names or [])


def _compute_term_window(classes_info: list[dict]) -> dict:
	"""Overlapping Academic Term date window across all selected classes."""
	from slcm.slcm.doctype.classes.class_time_table import _term_holidays

	starts = [getdate(c["term_start_date"]) for c in classes_info if c.get("term_start_date")]
	ends = [getdate(c["term_end_date"]) for c in classes_info if c.get("term_end_date")]
	term_ids = list(dict.fromkeys(c["academic_term"] for c in classes_info if c.get("academic_term")))

	term_start = max(starts) if starts else None
	term_end = min(ends) if ends else None
	has_overlap = not (term_start and term_end and term_start > term_end)

	warning = None
	if not has_overlap:
		warning = _("The selected classes have non-overlapping Academic Term dates.")
	elif len(term_ids) > 1:
		warning = _("Selected classes span multiple Academic Terms; schedule dates must fit inside the overlapping window ({0} – {1}).").format(
			formatdate(term_start), formatdate(term_end)
		)

	holidays = _term_holidays(term_start, term_end) if (term_start and term_end and has_overlap) else []
	term_name = classes_info[0]["term_name"] if len(term_ids) == 1 and classes_info else ", ".join(term_ids)

	return {
		"term_name": term_name,
		"term_start_date": str(term_start) if term_start else None,
		"term_end_date": str(term_end) if term_end else None,
		"has_overlap": has_overlap,
		"term_warning": warning,
		"holidays": holidays,
	}


@frappe.whitelist()
def get_combine_classes_info(class_names=None):
	"""Details of selected classes, their faculty, combined student roster,
	overlapping term dates, and holidays for the Combine Class dialog."""
	frappe.has_permission("Time Table", "read", throw=True)
	names = _parse_class_names(class_names)
	if not names:
		return {
			"classes": [],
			"faculty": [],
			"faculty_names": {},
			"students": [],
			"suggested_title": "",
			"term_name": "",
			"term_start_date": None,
			"term_end_date": None,
			"has_overlap": True,
			"term_warning": None,
			"holidays": [],
		}

	raw_classes = {
		c.name: c
		for c in frappe.get_all(
			"Classes",
			filters={"name": ["in", names]},
			fields=[
				"name", "class_type", "course", "course_name", "programme",
				"section", "group_name", "academic_year", "academic_term", "total_students",
			],
		)
	}
	missing = [n for n in names if n not in raw_classes]
	if missing:
		frappe.throw(_("Class {0} does not exist.").format(missing[0]))

	term_ids = list({c.academic_term for c in raw_classes.values() if c.academic_term})
	terms = {
		t.name: t
		for t in frappe.get_all(
			"Academic Term",
			filters={"name": ["in", term_ids]},
			fields=["name", "term_name", "term_start_date", "term_end_date"],
		)
	} if term_ids else {}

	prog_ids = list({c.programme for c in raw_classes.values() if c.programme})
	progs = dict(
		frappe.get_all(
			"Programme", filters={"name": ["in", prog_ids]}, fields=["name", "program_name"], as_list=True
		)
	) if prog_ids else {}

	all_faculty_ids = []
	faculty_by_cls = {}
	for cname in names:
		facs = class_faculty(cname)
		faculty_by_cls[cname] = facs
		for f in facs:
			if f not in all_faculty_ids:
				all_faculty_ids.append(f)

	faculty_names = _faculty_details_map(all_faculty_ids)

	roster = combined_roster(names)
	student_counts = {}
	for r in roster:
		for cname in r.all_classes:
			student_counts[cname] = student_counts.get(cname, 0) + 1

	classes_info = []
	for cname in names:
		c = raw_classes[cname]
		t = terms.get(c.academic_term) or frappe._dict()
		facs = faculty_by_cls[cname]
		classes_info.append({
			"name": c.name,
			"class_type": c.class_type,
			"course": c.course,
			"course_name": c.course_name or c.course or c.name,
			"programme": c.programme,
			"programme_name": progs.get(c.programme) or c.programme or "",
			"section": c.section or "",
			"group_name": c.group_name or "",
			"academic_year": c.academic_year or "",
			"academic_term": c.academic_term or "",
			"term_name": t.get("term_name") or c.academic_term or "",
			"term_start_date": str(t.term_start_date) if t.get("term_start_date") else None,
			"term_end_date": str(t.term_end_date) if t.get("term_end_date") else None,
			"faculty": facs,
			"faculty_items": [{"faculty": f, "faculty_name": faculty_names.get(f, f)} for f in facs],
			"faculty_display": ", ".join(faculty_names.get(f, f) for f in facs),
			"student_count": student_counts.get(cname, cint(c.total_students)),
		})

	term_window = _compute_term_window(classes_info)
	suggested_title = combined_session_label(classes_info)

	return {
		"classes": classes_info,
		"faculty": all_faculty_ids,
		"faculty_names": faculty_names,
		"students": roster,
		"suggested_title": suggested_title,
		**term_window,
	}


@frappe.whitelist()
def preview_combine_class(data):
	"""Date-by-date preview for a Combined Class schedule: holidays, venue
	conflicts, faculty overlaps, and duplicate class schedules."""
	from slcm.slcm.doctype.classes.class_time_table import _check_dates, _overlaps, _series_dates

	data = frappe._dict(json.loads(data) if isinstance(data, str) else data)
	frappe.has_permission("Time Table", "read", throw=True)
	classes = _parse_class_names(data.get("combined_classes"))
	if len(classes) < 2:
		return {"dates": [], "errors": [_("Select at least 2 classes to combine.")]}
	if not (data.schedule_date and data.from_time and data.to_time):
		return {"dates": [], "errors": []}

	dates = _series_dates(data.schedule_date, data.repeat_frequency, data.repeats_till)
	result = _check_dates(dates, data)

	# Also flag if any combined class already has a session at this venue/time on these dates
	date_objs = sorted(getdate(d) for d in dates)
	if date_objs:
		direct_tts = frappe.get_all(
			"Time Table",
			filters={
				"class_name": ["in", classes],
				"schedule_date": ["between", [date_objs[0], date_objs[-1]]],
				"docstatus": ["<", 2],
				"is_cancelled": 0,
			},
			fields=["name", "class_name", "schedule_date", "from_time", "to_time", "venue", "title"],
		)
		comb_names = combined_time_table_names(classes)
		comb_tts = frappe.get_all(
			"Time Table",
			filters={
				"name": ["in", comb_names],
				"schedule_date": ["between", [date_objs[0], date_objs[-1]]],
				"docstatus": ["<", 2],
				"is_cancelled": 0,
			},
			fields=["name", "class_name", "schedule_date", "from_time", "to_time", "venue", "title"],
		) if comb_names else []
		seen = set()
		by_date = {}
		for row in direct_tts + comb_tts:
			if row.name in seen:
				continue
			seen.add(row.name)
			if _overlaps(data.from_time, data.to_time, row.from_time, row.to_time) and (row.venue or "") == (data.venue or ""):
				by_date.setdefault(str(getdate(row.schedule_date)), []).append(row)

		for i, r in enumerate(result["dates"]):
			if r["status"] == "ok" and r["date"] in by_date:
				clash = by_date[r["date"]][0]
				r["status"] = "venue"
				r["note"] = _("One of the selected classes already has a session ({0}) at this time").format(
					clash.title or clash.name
				)
				if i == 0:
					result["errors"].append(r["note"])

	return result


@frappe.whitelist()
def create_combine_class(data):
	"""Create a Combined Class Time Table series (and its Attendance Sessions)."""
	data = frappe._dict(json.loads(data) if isinstance(data, str) else data)
	frappe.has_permission("Time Table", "create", throw=True)
	classes = _parse_class_names(data.get("combined_classes"))
	if len(classes) < 2:
		frappe.throw(_("Select at least 2 classes to combine."), title=_("Combined Classes Required"))

	facs = faculty_ids(data.get("faculty"))
	if not facs:
		frappe.throw(_("Select at least one Faculty for the combined session."), title=_("Faculty Required"))

	doc = frappe.get_doc({
		"doctype": "Time Table",
		"based_on": "Combined Class",
		"combined_classes": [{"class_name": c} for c in classes],
		"faculty": [{"faculty": f} for f in facs],
		"schedule_date": data.schedule_date,
		"from_time": data.from_time,
		"to_time": data.to_time,
		"venue": data.venue or None,
		"repeat_frequency": data.repeat_frequency or "Never",
		"repeats_till": data.repeats_till if data.repeat_frequency not in (None, "", "Never") else None,
		"title": data.title,
		"color": data.color,
	})
	doc.insert(ignore_permissions=True)
	occurrences = frappe.db.count("Time Table", {"parent_schedule": doc.name})
	return {"name": doc.name, "sessions": occurrences + 1}
