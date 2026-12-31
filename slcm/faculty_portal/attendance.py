"""Data of the Faculty Portal Attendance page (slcm.api.faculty_portal.get_attendance_page).

Port of the old server-rendered page (www/faculty-portal/attendance.py): every Attendance Session
of the classes the faculty member teaches (Active academic years), with its lock state, pending
tasks, "Session N of M" number and today's sessions grouped by class. The browser filters by
term, course, type, date and status; the rules that classify a session stay here.
"""

import frappe
from frappe.utils import format_datetime, formatdate, getdate, now_datetime, to_timedelta

from slcm.slcm.utils.attendance_lock import compute_lock_state, get_lock_hours
from slcm.faculty_portal.identity import fmt_time

# Sessions that didn't take place: not counted in the stats or the Session 1, 2, 3… numbering.
NOT_HELD_STATUSES = ("Cancelled", "Postponed")
DT_FMT = "dd MMM yyyy, hh:mm a"


def _time_sort_key(t):
	"""Zero-padded seconds, so times sort correctly as strings."""
	if not t:
		return ""
	return "%05d" % int(to_timedelta(t).total_seconds())


def _hhmm(t):
	if not t:
		return ""
	total = int(to_timedelta(t).total_seconds())
	return "%02d:%02d" % (total // 3600, (total % 3600) // 60)


def faculty_classes(faculty_name):
	from slcm.api.faculty_portal import _class_label, _get_faculty_classes

	classes = _get_faculty_classes(
		faculty_name,
		fields=["name", "course", "course_name", "class_type", "section", "group_name",
				"academic_term as term_name", "academic_year", "programme as program"],
	)
	programme_ids = list({c.program for c in classes if c.program})
	programme_names = {
		p.name: p.program_name or p.name
		for p in frappe.get_all(
			"Programme", filters={"name": ["in", programme_ids]}, fields=["name", "program_name"],
			ignore_permissions=True,  # names of the faculty member's own classes' programmes
		)
	} if programme_ids else {}
	for c in classes:
		c.label = _class_label(c)
		c.programme_name = programme_names.get(c.program) or c.program or ""
	classes.sort(key=lambda c: c.label or "")
	return classes


def build_attendance_page(faculty_name):
	classes = faculty_classes(faculty_name)
	co_map = {c.name: c for c in classes}
	today = getdate()
	today_str = str(today)
	now = now_datetime()

	sessions = []
	if co_map or faculty_name:
		from slcm.slcm.doctype.time_table.combined_class import faculty_attendance_sessions

		raw = faculty_attendance_sessions(
			faculty_name,
			list(co_map),
			extra_filters=[["docstatus", "<", 2]],
			fields=["name", "based_on", "class_name", "session_date", "session_type", "session_start_time",
					"session_end_time", "room", "class_schedule", "session_status", "total_students",
					"present_count", "absent_count", "attendance_percentage", "attendance_marked",
					"rfid_activated_by", "rfid_activation_time", "rfid_active_until",
					"attendance_reopened", "reopened_by", "reopened_on", "reopen_reason"],
			order_by="session_date desc",
		)
		sessions = _shape_sessions(raw, co_map, today, now)

	# Terms present (sessions first, most recent activity first; then classes with no sessions yet)
	latest, labels = {}, {}
	for s in sessions:
		labels[s["term_key"]] = f"{s['term_name']} · {s['academic_year']}"
		if s["session_date"] > latest.get(s["term_key"], ""):
			latest[s["term_key"]] = s["session_date"]
	for c in classes:
		key = f"{c.term_name or '—'}|{c.academic_year or '—'}"
		if key not in latest:
			latest[key] = ""
			labels[key] = f"{c.term_name or '—'} · {c.academic_year or '—'}"
	terms = [{"key": k, "label": labels[k]} for k in sorted(latest, key=lambda k: latest[k], reverse=True)]

	# Default order: today and past sessions newest first, then upcoming soonest first
	held = [s for s in sessions if s["session_date"] <= today_str]
	future = [s for s in sessions if s["session_date"] > today_str]
	held.sort(key=lambda s: (s["session_date"], s["from_time_sort"]), reverse=True)
	future.sort(key=lambda s: (s["session_date"], s["from_time_sort"]))

	return {
		"today": today_str,
		"classes": [
			{"name": c.name, "label": c.label, "programme_name": c.programme_name,
			 "term_key": f"{c.term_name or '—'}|{c.academic_year or '—'}"}
			for c in classes
		],
		"sessions": held + future,
		"terms": terms,
		"condonation_pending": pending_condonation_count(list(co_map)),
	}


def _shape_sessions(raw, co_map, today, now):
	from slcm.slcm.utils.class_participation import get_session_task_flags

	lock_hours = get_lock_hours()
	today_str = str(today)
	reopener_ids = list({s.reopened_by for s in raw if s.reopened_by})
	reopener_names = {
		u.name: u.full_name or u.name
		for u in frappe.get_all("User", filters={"name": ["in", reopener_ids]}, fields=["name", "full_name"],
								ignore_permissions=True)
	} if reopener_ids else {}
	tt_names = list({s.class_schedule for s in raw if s.class_schedule and not s.room})
	tt_venue = dict(frappe.get_all("Time Table", filters={"name": ["in", tt_names]}, fields=["name", "venue"],
								   as_list=True, ignore_permissions=True)) if tt_names else {}
	cp_ranges = _class_participation_ranges([s.class_schedule for s in raw if s.class_schedule])
	task_flags = get_session_task_flags(raw)

	from slcm.slcm.doctype.time_table.combined_class import combined_classes_by_parent, combined_session_label

	comb_map = combined_classes_by_parent("Attendance Session", [s.name for s in raw if not s.class_name])

	out = []
	for s in raw:
		comb_rows = comb_map.get(s.name) or []
		# For a Combined Class session, pick the first matching faculty class for term/programme context
		match_co = next((co_map[r.class_name] for r in comb_rows if r.class_name in co_map), None)
		co = co_map.get(s.class_name) or match_co or frappe._dict()
		comb_label = combined_session_label(comb_rows) if comb_rows else ""
		session_type = s.session_type or "Lecture"
		day = getdate(s.session_date) if s.session_date else None
		date_str = str(day) if day else ""
		not_held = s.session_status in NOT_HELD_STATUSES
		lock = compute_lock_state(s, now=now, lock_hours=lock_hours)
		rfid_left = 0
		if s.rfid_activation_time and s.rfid_active_until and now < s.rfid_active_until:
			rfid_left = int((s.rfid_active_until - now).total_seconds())

		if not_held:
			computed = s.session_status
		elif date_str > today_str:
			computed = "Upcoming"
		elif s.attendance_marked:
			computed = "Marked"
		else:
			computed = "Pending" if date_str < today_str else "Active"

		term_name = co.get("term_name") or "—"
		academic_year = co.get("academic_year") or "—"
		eff_class = s.class_name or (match_co.name if match_co else (comb_rows[0].class_name if comb_rows else ""))
		out.append({
			"name": s.name,
			"course_name": comb_label or co.get("label") or eff_class or s.name,
			"class_name": eff_class,
			"is_combined": bool(comb_rows),
			"combined_classes": [r.class_name for r in comb_rows],
			"programme_name": co.get("programme_name") or "",
			"session_date": date_str,
			"session_date_fmt": formatdate(day, "dd MMM yyyy") if day else "",
			"session_type": session_type,
			"session_type_label": "Office Hours" if session_type == "Office Hour" else session_type,
			"category": "oh" if session_type == "Office Hour" else "class",
			"has_cp": bool(day and session_type != "Office Hour"
						   and any(a <= day <= b for a, b in cp_ranges.get(s.class_schedule, ()))),
			"tasks": sorted(task_flags.get(s.name, ())),
			"from_time": fmt_time(s.session_start_time),
			"to_time": fmt_time(s.session_end_time),
			"start": _hhmm(s.session_start_time),
			"end": _hhmm(s.session_end_time),
			"from_time_sort": _time_sort_key(s.session_start_time),
			"venue": s.room or tt_venue.get(s.class_schedule) or "—",
			"status": s.session_status or "Active",
			"not_held": not_held,
			"computed_status": computed,
			"locked": bool(lock.locked),
			"reopened": bool(lock.reopened and lock.past_lock),
			"lock_at_fmt": format_datetime(lock.lock_at, DT_FMT) if lock.lock_at else "",
			"reopened_by_name": reopener_names.get(s.reopened_by, s.reopened_by or ""),
			"reopened_on_fmt": format_datetime(s.reopened_on, DT_FMT) if s.reopened_on else "",
			"reopen_reason": s.reopen_reason or "",
			"total": s.total_students or 0,
			"present": s.present_count or 0,
			"absent": s.absent_count or 0,
			"pct": round(float(s.attendance_percentage or 0), 1),
			"marked": bool(s.attendance_marked),
			"rfid_activated": bool(s.rfid_activation_time),
			"rfid_seconds_left": rfid_left,
			"term_name": term_name,
			"academic_year": academic_year,
			"term_key": f"{term_name}|{academic_year}",
		})

	# Session N of M: chronological per class and category, over every term, skipping not-held
	counts = {}
	for s in sorted(out, key=lambda x: (x["session_date"], x["from_time_sort"], x["name"])):
		if s["not_held"]:
			s["seq"] = 0
			continue
		key = (s["class_name"], s["category"])
		counts[key] = counts.get(key, 0) + 1
		s["seq"] = counts[key]
	for s in out:
		s["seq_total"] = counts.get((s["class_name"], s["category"]), 0)
	return out


def _class_participation_ranges(time_table_names):
	"""{Time Table: [(start, end), ...]} of the series' Class Participation weeks (two queries)."""
	names = list(set(time_table_names))
	if not names:
		return {}
	tts = frappe.get_all("Time Table", filters={"name": ["in", names]}, fields=["name", "parent_schedule"],
						 ignore_permissions=True)
	parents = {t.name for t in tts} | {t.parent_schedule for t in tts if t.parent_schedule}
	by_parent = {}
	for row in frappe.get_all(
		"Class Participation Week",
		filters={"parenttype": "Time Table", "parent": ["in", list(parents)]},
		fields=["parent", "start_date", "end_date"],
		ignore_permissions=True,
	):
		if row.start_date and row.end_date:
			by_parent.setdefault(row.parent, []).append((getdate(row.start_date), getdate(row.end_date)))
	return {t.name: by_parent.get(t.parent_schedule) or by_parent.get(t.name) or [] for t in tts}


# ── Condonation ──────────────────────────────────────────────────────────────

def pending_condonation_count(class_names):
	if not class_names:
		return 0
	return frappe.db.count(
		"Student Attendance Condonation",
		filters={
			"class_name": ["in", class_names],
			"final_status": "Pending",
			"docstatus": ["<", 2],
			"faculty_recommendation": ["in", ["", None, "Pending"]],
		},
	)


def condonation_requests(faculty_name):
	"""Pending condonation requests of the faculty member's classes (any recommendation)."""
	classes = {c.name: c for c in faculty_classes(faculty_name)}
	if not classes:
		return []
	rows = frappe.get_all(
		"Student Attendance Condonation",
		filters={"class_name": ["in", list(classes)], "final_status": "Pending", "docstatus": ["<", 2]},
		fields=["name", "student", "student_name", "class_name", "number_of_sessions", "number_of_hours",
				"condonation_reason", "absence_from_date", "absence_to_date", "faculty_recommendation",
				"faculty_remarks", "faculty_recommended_on", "final_status", "creation"],
		order_by="creation desc",
		ignore_permissions=True,  # limited to the faculty member's own classes
	)
	return [
		{
			"name": r.name,
			"student": r.student,
			"student_name": r.student_name or r.student,
			"class_name": r.class_name,
			"course_name": classes[r.class_name].label,
			"sessions": r.number_of_sessions or 0,
			"hours": round(float(r.number_of_hours or 0), 1),
			"reason": r.condonation_reason or "",
			"from_date": formatdate(r.absence_from_date, "dd MMM yyyy") if r.absence_from_date else "",
			"to_date": formatdate(r.absence_to_date, "dd MMM yyyy") if r.absence_to_date else "",
			"recommendation": r.faculty_recommendation or "Pending",
			"remarks": r.faculty_remarks or "",
			"recommended_on": format_datetime(r.faculty_recommended_on, DT_FMT) if r.faculty_recommended_on else "",
			"submitted_on": formatdate(r.creation, "dd MMM yyyy"),
		}
		for r in rows
	]
