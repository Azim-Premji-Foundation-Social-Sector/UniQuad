"""Parent Portal attendance: course-wise summaries, plus one month of the attendance calendar.

The calendar is built a month at a time (get_month), so the parent can page back through the
whole year; before, only the previous, current and next month were ever loaded.
"""

import calendar
from datetime import date

import frappe
from frappe.utils import flt, getdate

from slcm.parent_portal.common import attendance_band, attendance_stats, fmt_time
from slcm.slcm.doctype.classes.class_faculty import with_class_faculty
from slcm.slcm.utils.parent_portal import get_parent_context


def get_context(context, ward=None):
	student = get_parent_context(context, ward)
	_set_defaults(context)
	if context.is_guest or context.not_a_parent or not student:
		return context

	context.active_page = "attendance"
	context.student_name = student.name

	ps = context.pp_settings or {}
	context.att_good = flt(ps.get("att_good_threshold") or 75)
	context.att_warn = flt(ps.get("att_warn_threshold") or 60)
	labels = {
		"good": ps.get("att_label_good") or "Good",
		"warn": ps.get("att_label_warn") or "Low",
		"danger": ps.get("att_label_danger") or "Critical",
	}

	summaries = frappe.get_all(
		"Attendance Summary",
		filters={"student": student.name},
		fields=[
			"name", "class_name", "course", "department",
			"academic_year", "academic_term",
			"total_classes", "attended_classes",
			"total_class_hours", "total_attended_class_hours",
			"attendance_percentage", "minimum_required_percentage",
			"eligible_for_exam", "last_updated",
		],
		order_by="academic_term desc, class_name asc",
		ignore_permissions=True,
	)

	# One query for every class's course name, faculty and term (was one query per course)
	class_names = sorted({s.class_name for s in summaries if s.class_name})
	classes = {}
	if class_names:
		classes = {
			c.name: c
			for c in with_class_faculty(
				frappe.get_all(
					"Classes",
					filters={"name": ["in", class_names]},
					fields=["name", "course_name", "faculty_name", "academic_term"],
					ignore_permissions=True,
				)
			)
		}

	for s in summaries:
		co = classes.get(s.class_name) or frappe._dict()
		s["course_display"] = co.course_name or s.course or s.class_name or "Unknown"
		s["faculty"] = co.faculty_name or co.faculty or ""
		s["term_name"] = s.academic_term or co.academic_term or ""
		pct = None if s.attendance_percentage is None else round(flt(s.attendance_percentage), 1)
		s["pct"] = pct
		band = attendance_band(pct, ps)
		s["band"] = band
		s["status_label"] = labels.get(band, "")
		required = flt(s.minimum_required_percentage) or context.att_good
		s["required_pct"] = required
		s["shortfall"] = max(0, round(required - pct, 1)) if pct is not None else 0

	context.attendance_summaries = summaries
	stats = attendance_stats(summaries, context.att_good)
	context.avg_attendance = stats.avg
	context.total_courses = stats.total
	context.courses_below_75 = stats.below
	context.courses_eligible = stats.eligible
	context.att_labels = labels
	return context


def get_month(student_name, month=None):
	"""Calendar data for one month ("YYYY-MM", default this month) of one student:
	{"YYYY-MM-DD": {has_present, has_absent, has_scheduled, is_holiday, holiday_name,
	holiday_type, sessions: [...]}}. The caller has already checked the student is the
	parent's own ward."""
	start, end = _month_bounds(month)

	rows = frappe.get_all(
		"Student Attendance",
		filters=[
			["student", "=", student_name],
			["attendance_date", ">=", start],
			["attendance_date", "<=", end],
		],
		fields=[
			"attendance_date", "class_name", "course", "status",
			"in_time", "out_time", "session_type", "hours_counted",
			"class_schedule", "instructor", "room",
		],
		order_by="attendance_date asc",
		ignore_permissions=True,
	)

	schedule_ids = sorted({r.class_schedule for r in rows if r.class_schedule})
	schedules = {}
	if schedule_ids:
		schedules = {
			r.name: r
			for r in frappe.get_all(
				"Time Table",
				filters={"name": ["in", schedule_ids]},
				fields=["name", "from_time", "to_time", "venue"],
				ignore_permissions=True,
			)
		}

	class_ids = sorted({r.class_name for r in rows if r.class_name})
	classes = {}
	if class_ids:
		classes = {
			r.name: r
			for r in frappe.get_all(
				"Classes",
				filters={"name": ["in", class_ids]},
				fields=["name", "course_name", "faculty_name"],
				ignore_permissions=True,
			)
		}

	by_date = {}
	for r in rows:
		cs = schedules.get(r.class_schedule) or frappe._dict()
		co = classes.get(r.class_name) or frappe._dict()
		by_date.setdefault(str(r.attendance_date), []).append({
			"course_name": co.course_name or r.course or r.class_name or "—",
			"session_type": r.session_type or "Lecture",
			"from_time": fmt_time(cs.from_time),
			"to_time": fmt_time(cs.to_time),
			"sort_key": str(cs.from_time or ""),
			"instructor": co.faculty_name or r.instructor or "",
			"venue": cs.venue or r.room or "",
			"status": r.status or "",
			"in_time": _clock(r.in_time),
			"out_time": _clock(r.out_time),
			"hours": flt(r.hours_counted),
		})
	for sessions in by_date.values():
		sessions.sort(key=lambda x: x["sort_key"])
		for x in sessions:
			x.pop("sort_key", None)

	holidays = {}
	try:
		for h in frappe.get_all(
			"Academic Holiday",
			filters=[["holiday_date", ">=", start], ["holiday_date", "<=", end]],
			fields=["holiday_date", "description", "holiday_type"],
			ignore_permissions=True,
		):
			holidays[str(h.holiday_date)] = {
				"description": h.description or "Holiday",
				"type": h.holiday_type or "Holiday",
			}
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Parent Portal Attendance: holidays")

	days = {}
	for d in set(by_date) | set(holidays):
		sessions = by_date.get(d, [])
		hol = holidays.get(d)
		days[d] = {
			"has_present": any(s["status"] == "Present" for s in sessions),
			"has_absent": any(s["status"] == "Absent" for s in sessions),
			"has_scheduled": any(s["status"] == "Scheduled" for s in sessions),
			"is_holiday": bool(hol),
			"holiday_name": hol["description"] if hol else "",
			"holiday_type": hol["type"] if hol else "",
			"sessions": sessions,
		}
	return {"month": start.strftime("%Y-%m"), "today": str(frappe.utils.getdate()), "days": days}


def _month_bounds(month):
	"""First and last day of "YYYY-MM"; this month when blank. Rejects anything else."""
	if month:
		try:
			year, mon = (int(p) for p in str(month).split("-"))
			first = date(year, mon, 1)
		except (TypeError, ValueError):
			frappe.throw(frappe._("Invalid month."), frappe.ValidationError)
		if not 2000 <= year <= 2100:
			frappe.throw(frappe._("Invalid month."), frappe.ValidationError)
	else:
		first = getdate().replace(day=1)
	last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
	return first, last


def _clock(dt):
	"""Just the time of a Datetime value, as "9:05 AM"."""
	if not dt:
		return ""
	text = str(dt)
	return fmt_time(text.split(" ")[1] if " " in text else text)


def _set_defaults(context):
	context.attendance_summaries = []
	context.avg_attendance = None
	context.total_courses = 0
	context.courses_below_75 = 0
	context.courses_eligible = 0
	context.att_good = 75.0
	context.att_warn = 60.0
	context.att_labels = {"good": "Good", "warn": "Low", "danger": "Critical"}
	context.student_name = ""
