"""Courses page of the Student Portal app (old www/student-portal/courses.py).

One section per (academic year, year of study) of the student's enrollments, newest first; each
course with its code, credits, type, the next session (date, time, venue, instructor) and the two
sessions after it. Same rules as the Jinja page; the Time Table lookups are batched (the old page
ran two queries per course).
"""

import datetime

import frappe
from frappe.utils import cint, getdate, now_datetime

from slcm.security.access import safe_external_url
from slcm.slcm.doctype.classes.class_faculty import with_class_faculty
from slcm.slcm.doctype.student_enrollment.student_enrollment import get_current_logs

# How far ahead a weekly series is expanded for "next session"
LOOKAHEAD_DAYS = 30


def build(student: str) -> dict:
	enrollments = _enrollments(student)
	year_sections = _year_sections(enrollments)

	# Courses / classes of every section, to batch the lookups
	child_class_names = {r.class_name for _, rows in year_sections for r in rows if r.class_name}
	cohort = _cohort_classes(year_sections)
	classes = _classes(child_class_names)

	entries_by_section = []  # [(enr, [raw entry])]
	for i, (enr, rows) in enumerate(year_sections):
		raw = []
		if rows:
			for ec in rows:
				co = classes.get(ec.class_name) or frappe._dict()
				raw.append(
					frappe._dict(
						class_name=ec.class_name or "",
						course=ec.course or "",
						course_name=co.course_name or ec.course or "—",
						faculty_id=co.faculty,
						credits_fallback=co.credit or ec.credits or 0,
						course_type=ec.course_type or "—",
						status=ec.status or "Ongoing",
					)
				)
		else:
			for co in cohort.get(i, []):
				raw.append(
					frappe._dict(
						class_name=co.name or "",
						course=co.course or "",
						course_name=co.course_name or co.course or "—",
						faculty_id=co.faculty,
						credits_fallback=co.credit or 0,
						course_type="—",
						status="Ongoing",
					)
				)
		entries_by_section.append((enr, raw))

	all_entries = [e for _, raw in entries_by_section for e in raw]
	course_meta = _course_meta({e.course for e in all_entries if e.course})
	schedules = _upcoming_schedules(all_entries)
	faculty_ids = {str(e.faculty_id) for e in all_entries if e.faculty_id}
	faculty_ids |= {str(s.instructor) for rows in schedules.values() for s in rows if s.instructor}
	faculty = _faculty_names(faculty_ids)

	sections = []
	for enr, raw in entries_by_section:
		courses = []
		for e in raw:
			meta = course_meta.get(e.course) or frappe._dict()
			fac = faculty.get(str(e.faculty_id)) if e.faculty_id else "—"
			upcoming = schedules.get(_key(e), [])
			courses.append(
				{
					"class_name": e.class_name,
					"course": e.course,
					"course_code": meta.course_code or "",
					"course_name": e.course_name,
					"faculty": fac or "—",
					"credits": meta.credit_value or e.credits_fallback or 0,
					"course_type": e.course_type,
					"status": e.status,
					"lms_url": safe_external_url(meta.lms_url),
					"next_class": _next_class(upcoming, faculty, fac),
					"upcoming_classes": [
						{"date": _fmt_date(s.schedule_date, "%a, %d %b"), "time": _time_range(s)}
						for s in upcoming[1:3]
					],
				}
			)
		courses.sort(key=lambda c: c["course_name"])
		if not courses:
			continue
		sections.append(
			{
				"key": f"{enr.name or 'none'}:{enr.academic_year or ''}:{enr.year_no or ''}",
				"enrollment": enr.name or "",
				"programme": enr.program or enr.batch or "—",
				"term_label": _term_label(enr.year_no, "Year"),
				"academic_year": enr.academic_year or "",
				"status": enr.status or "",
				"courses": courses,
				"course_count": len(courses),
				"total_credits": sum(c["credits"] for c in courses if c["credits"]),
			}
		)

	return {"sections": sections}


# ── Enrollments ──────────────────────────────────────────────────────────────


def _enrollments(student):
	enrollments = frappe.get_all(
		"Student Enrollment",
		filters={"student": student},
		fields=["name", "batch", "program", "status", "faculty_advisor", "enrollment_date"],
		order_by="creation desc",
		ignore_permissions=True,  # the student's own enrollments (require_student resolved them)
	)
	logs = get_current_logs([e.name for e in enrollments])
	for enr in enrollments:
		log = logs.get(enr.name)
		enr.academic_year = log.academic_year if log else None
		enr.year_no = log.year_no if log else None

	if not enrollments:
		# No enrollment record: one synthesised from the Student Master (as the old page)
		sm = (
			frappe.db.get_value(
				"Student Master",
				student,
				["batch", "programme_of_study", "academic_year", "current_year"],
				as_dict=True,
			)
			or frappe._dict()
		)
		year_no = cint(sm.current_year)
		if sm.programme_of_study and sm.academic_year and year_no:
			enrollments = [
				frappe._dict(
					name=None,
					batch=sm.batch,
					program=sm.programme_of_study,
					academic_year=sm.academic_year,
					year_no=year_no,
					status="Enrolled",
					faculty_advisor=None,
					enrollment_date=None,
				)
			]
	return enrollments


def _year_sections(enrollments):
	"""One enrollment holds the courses of every year: split them per (academic year, year of
	study), newest first. Years other than the current one show as Completed."""
	names = [e.name for e in enrollments if e.name]
	rows_by_parent = {}
	if names:
		for row in frappe.get_all(
			"Student Enrollment Course",
			filters={"parent": ["in", names], "parenttype": "Student Enrollment"},
			fields=[
				"parent",
				"class_name",
				"course",
				"credits",
				"course_type",
				"status",
				"grade",
				"academic_year",
				"year_no",
			],
			order_by="idx asc",
			ignore_permissions=True,
		):
			rows_by_parent.setdefault(row.parent, []).append(row)

	sections = []
	for enr in enrollments:
		rows = rows_by_parent.get(enr.name, []) if enr.name else []
		if not rows:
			sections.append((enr, []))
			continue
		groups = {}
		for row in rows:
			key = (row.academic_year or enr.academic_year or "", cint(row.year_no or enr.year_no))
			groups.setdefault(key, []).append(row)
		current_key = (enr.academic_year or "", cint(enr.year_no))
		for (ay, yn), grp in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0]), reverse=True):
			view = frappe._dict(enr)
			view.academic_year = ay or None
			view.year_no = yn or None
			if (ay, yn) != current_key:
				view.status = "Completed"
			sections.append((view, grp))
	return sections


def _cohort_classes(year_sections):
	"""Fallback for a section without course rows: the Classes of its programme + year, one per
	course. {section index: [class]}"""
	out = {}
	for i, (enr, rows) in enumerate(year_sections):
		if rows or not (enr.program and enr.academic_year and enr.year_no):
			continue
		seen, picked = set(), []
		for cls in with_class_faculty(
			frappe.get_all(
				"Classes",
				filters={"programme": enr.program, "academic_year": enr.academic_year, "year_no": enr.year_no},
				fields=["name", "course_name", "course", "credit", "academic_term"],
				order_by="academic_term asc, name asc",
				ignore_permissions=True,
			)
		):
			if cls.course in seen:
				continue
			seen.add(cls.course)
			picked.append(cls)
		out[i] = picked
	return out


# ── Lookups ──────────────────────────────────────────────────────────────────


def _classes(names):
	if not names:
		return {}
	return {
		c.name: c
		for c in with_class_faculty(
			frappe.get_all(
				"Classes",
				filters={"name": ["in", list(names)]},
				fields=["name", "course_name", "credit"],
				ignore_permissions=True,
			)
		)
	}


def _course_meta(courses):
	if not courses:
		return {}
	return {
		c.name: c
		for c in frappe.get_all(
			"Course",
			filters={"name": ["in", list(courses)]},
			fields=["name", "course_code", "credit_value", "lms_url"],
			ignore_permissions=True,
		)
	}


def _faculty_names(ids):
	ids = [i for i in ids if i]
	if not ids:
		return {}
	return {
		str(f.name): " ".join(x for x in (f.first_name, f.last_name) if x) or str(f.name)
		for f in frappe.get_all(
			"Faculty",
			filters={"name": ["in", ids]},
			fields=["name", "first_name", "last_name"],
			ignore_permissions=True,
		)
	}


# ── Upcoming sessions ────────────────────────────────────────────────────────


def _key(entry):
	"""A course's sessions are found by its class; without one, by its course."""
	return ("class", entry.class_name) if entry.class_name else ("course", entry.course)


def _upcoming_schedules(entries):
	"""{key: [Time Table row, ...]} from now on, sorted, for every course in two queries.
	Weekly series are expanded over the next LOOKAHEAD_DAYS days, skipping a date that already
	has its own entry at the same start time (a cancelled entry too: it still stands for that
	date). Cancelled sessions are not shown."""
	class_names = sorted({e.class_name for e in entries if e.class_name})
	courses = sorted({e.course for e in entries if not e.class_name and e.course})
	if not class_names and not courses:
		return {}

	now = now_datetime()
	today = now.date()
	current_time = now.strftime("%H:%M:%S")
	fields = [
		"name",
		"class_name",
		"course",
		"schedule_date",
		"from_time",
		"to_time",
		"venue",
		"instructor",
		"is_cancelled",
		"session_status",
	]

	def fetch(extra_filters, extra_fields=()):
		rows = []
		for field, values in (("class_name", class_names), ("course", courses)):
			if values:
				rows += frappe.get_all(
					"Time Table",
					filters=[[field, "in", values], *extra_filters],
					fields=fields + list(extra_fields),
					ignore_permissions=True,
				)
		return rows

	def keys_of(row):
		out = []
		if row.class_name in class_names:
			out.append(("class", row.class_name))
		if row.course in courses:
			out.append(("course", row.course))
		return out

	by_key = {}
	for r in fetch([["schedule_date", ">=", str(today)]]):
		for k in keys_of(r):
			by_key.setdefault(k, []).append(r)

	end = today + datetime.timedelta(days=LOOKAHEAD_DAYS)
	for r in fetch(
		[["repeat_frequency", "=", "Weekly"], ["parent_schedule", "is", "not set"]], ("repeats_till",)
	):
		orig = getdate(r.schedule_date)
		till = getdate(r.repeats_till) if r.repeats_till else None
		for k in keys_of(r):
			existing = by_key.setdefault(k, [])
			taken = {(getdate(s.schedule_date), str(s.from_time)) for s in existing}
			day = max(today, orig)
			while day <= end:
				if (
					day.weekday() == orig.weekday()
					and (not till or day <= till)
					and (day, str(r.from_time)) not in taken
				):
					copy = frappe._dict(r)
					copy.schedule_date = day
					copy.is_cancelled = 0
					copy.session_status = "Scheduled"
					existing.append(copy)
				day += datetime.timedelta(days=1)

	for rows in by_key.values():
		rows[:] = sorted(
			(
				s
				for s in rows
				if not _is_off(s)
				and not (getdate(s.schedule_date) == today and _hms(s.from_time) < current_time)
			),
			key=lambda s: (str(getdate(s.schedule_date)), _hms(s.from_time)),
		)
	return by_key


def _is_off(s):
	"""A cancelled or swapped-away session is not one the student attends."""
	return bool(cint(s.is_cancelled)) or s.session_status in ("Cancelled", "Swapped")


def _next_class(upcoming, faculty, course_faculty):
	if not upcoming:
		return None
	nc = upcoming[0]
	return {
		"date": _fmt_date(nc.schedule_date),
		"time": _time_range(nc),
		"room": nc.venue or "TBA",
		"instructor": (faculty.get(str(nc.instructor)) if nc.instructor else None) or course_faculty or "—",
	}


def _hms(t):
	"""Time / timedelta → "HH:MM:SS" (zero-padded, so it compares as text)."""
	if t is None or t == "":
		return ""
	if hasattr(t, "total_seconds"):
		total = int(t.total_seconds()) % 86400
		return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"
	text = str(t)
	return text if len(text) >= 8 else "0" + text


def _fmt_time(t):
	hms = _hms(t)
	if not hms:
		return ""
	try:
		return datetime.datetime.strptime(hms[:8], "%H:%M:%S").strftime("%I:%M %p")
	except ValueError:
		return hms


def _time_range(s):
	return f"{_fmt_time(s.from_time)} - {_fmt_time(s.to_time)}"


def _fmt_date(d, fmt="%a, %d %b %Y"):
	if not d:
		return ""
	try:
		return getdate(d).strftime(fmt)
	except Exception:
		return str(d)


def _term_label(term_raw, prefix="Term"):
	"""Year of study → label: a number becomes "<prefix> <n>", a label is kept."""
	if not term_raw:
		return "—"
	value = str(term_raw).strip()
	if any(c.isalpha() for c in value):
		return value
	try:
		return f"{prefix} {int(value)}"
	except (TypeError, ValueError):
		return value
