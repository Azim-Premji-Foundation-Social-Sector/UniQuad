"""Attendance page of the Student Portal app (old www/student-portal/attendance.py).

Overview (KPIs, a box per course, the month calendar), OH and Class Participation (from
slcm.slcm.utils.class_participation, attendance + participation only, never marks). The calendar
is one month at a time (month()); the old page carried a fixed three-month window. The old page's
condonation leftovers (reasons, applications, upload helper) had no UI and are not carried over.
"""

import frappe
from frappe.utils import flt

from slcm.parent_portal.attendance import get_month as _attendance_month
from slcm.slcm.doctype.classes.class_faculty import with_class_faculty
from slcm.student_portal.boot import get_settings


def thresholds(settings: dict | None = None) -> dict:
	"""Student Portal Settings > Attendance Thresholds, with the old page's defaults."""
	s = settings if settings is not None else get_settings()
	return {
		"good": flt(s.get("att_good_threshold") or 75),
		"warn": flt(s.get("att_warn_threshold") or 60),
		"label_good": s.get("att_label_good") or "Good",
		"label_warn": s.get("att_label_warn") or "Low",
		"label_danger": s.get("att_label_danger") or "Critical",
	}


def build(student: str) -> dict:
	th = thresholds()
	courses = _courses(student, th)
	# A course with no classes held yet has no attendance to judge: left out of the average and
	# the "below" count (the old page showed it as 0% Critical)
	pcts = [c["pct"] for c in courses if c["pct"] is not None]
	participation = _participation(student)

	return {
		"thresholds": th,
		"stats": {
			"total": len(courses),
			"avg": round(sum(pcts) / len(pcts), 1) if pcts else None,
			# Old page counted "< 75" under a "Below <good threshold>%" label; both use the
			# admin's good threshold now.
			"below": sum(1 for p in pcts if p < th["good"]),
			"eligible": sum(1 for c in courses if c["eligible_for_exam"]),
		},
		"courses": courses,
		"oh": participation["oh"],
		"cp": participation["cp"],
		"calendar": month(student, None, participation["oh"]),
	}


def month(student: str, month: str | None = None, oh_groups: list | None = None) -> dict:
	"""One month of the calendar: {month, today, days: {"YYYY-MM-DD": {...}}}. Same day data as
	the Parent Portal, plus the student's upcoming OH sessions as Scheduled (as the old page)."""
	data = _attendance_month(student, month)
	if oh_groups is None:
		oh_groups = _participation(student)["oh"]
	prefix = data["month"] + "-"
	days = data["days"]
	for grp in oh_groups:
		for oh in grp["sessions"]:
			if oh["attendance"] != "Upcoming" or not str(oh["date"]).startswith(prefix):
				continue
			day = days.setdefault(
				oh["date"],
				{
					"has_present": False,
					"has_absent": False,
					"has_scheduled": False,
					"is_holiday": False,
					"holiday_name": "",
					"holiday_type": "",
					"sessions": [],
				},
			)
			day["sessions"].append(
				{
					"course_name": grp["course_name"] or grp["title"] or "Office Hours",
					"session_type": "Office Hour",
					"from_time": oh["from_fmt"],
					"to_time": oh["to_fmt"],
					"instructor": oh["faculty"],
					"venue": oh["venue"],
					"status": "Scheduled",
					"in_time": "",
					"out_time": "",
					"hours": 0,
				}
			)
			day["has_scheduled"] = True
	return data


# ── Course-wise attendance ───────────────────────────────────────────────────


def _courses(student, th):
	summaries = frappe.get_all(
		"Attendance Summary",
		filters={"student": student},
		fields=[
			"name",
			"class_name",
			"course",
			"academic_term",
			"total_classes",
			"attended_classes",
			"total_class_hours",
			"total_attended_class_hours",
			"total_office_hours",
			"total_condonation_hours",
			"attendance_percentage",
			"minimum_required_percentage",
			"eligible_for_exam",
		],
		order_by="academic_term desc, class_name asc",
		ignore_permissions=True,  # the student's own summaries
	)
	class_ids = sorted({s.class_name for s in summaries if s.class_name})
	classes = {}
	if class_ids:
		classes = {
			c.name: c
			# Classes.faculty is a child table: with_class_faculty sets each row's first faculty
			for c in with_class_faculty(
				frappe.get_all(
					"Classes",
					filters={"name": ["in", class_ids]},
					fields=[
						"name",
						"course_name",
						"faculty_name",
						"academic_term",
						"course",
						"credit",
					],
					ignore_permissions=True,
				)
			)
		}

	course_ids = sorted(
		{c.course for c in classes.values() if c.course} | {s.course for s in summaries if s.course}
	)
	codes = {}
	if course_ids:
		codes = dict(
			frappe.get_all(
				"Course",
				filters={"name": ["in", course_ids]},
				fields=["name", "course_code"],
				as_list=True,
				ignore_permissions=True,
			)
		)

	out = []
	for s in summaries:
		co = classes.get(s.class_name) or frappe._dict()
		held = flt(s.total_class_hours) > 0 or flt(s.total_classes) > 0
		pct = round(flt(s.attendance_percentage), 1) if held else None
		# One minimum for the bar, the "low" flag and the shortfall (the old page used the good
		# threshold in the template and 75 in the shortfall when a summary had none)
		minimum = flt(s.minimum_required_percentage) or th["good"]
		out.append(
			{
				"class_name": s.class_name or "",
				"term": s.academic_term or co.academic_term or "",
				"course_name": co.course_name or s.course or s.class_name or "Unknown Course",
				# The Course's code (the old page showed the Course record name, "CODE-Title")
				"course_code": codes.get(co.course or s.course) or co.course or "",
				"credits": co.credit or "",
				"faculty": co.faculty_name or co.faculty or "—",
				"pct": pct,
				"minimum": minimum,
				"shortfall": max(0, round(minimum - pct, 1)) if pct is not None else 0,
				"attended_hours": flt(s.attended_classes),
				"class_hours": flt(s.total_class_hours),
				"office_hours": flt(s.total_office_hours),
				"condonation_hours": flt(s.total_condonation_hours),
				# None until classes are held (the calculator stores 0 = "not eligible" then)
				"eligible_for_exam": bool(s.eligible_for_exam) if held else None,
			}
		)
	# Grouped by term in the order the summaries came (as the old page's term groups)
	order = {}
	for c in out:
		order.setdefault(c["term"] or "Other", len(order))
	out.sort(key=lambda c: order[c["term"] or "Other"])
	return out


# ── OH and Class Participation ───────────────────────────────────────────────


def _participation(student):
	try:
		from slcm.slcm.utils.class_participation import get_student_participation

		data = get_student_participation(student)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Portal: OH / Class Participation")
		return {"oh": [], "cp": []}
	return {kind: [_group(g) for g in data.get(kind) or []] for kind in ("oh", "cp")}


def _group(g):
	return {
		"group": g.group,
		"title": g.title or g.group,
		"course_name": g.course_name or "",
		"start_date_fmt": g.start_date_fmt or "",
		"end_date_fmt": g.end_date_fmt or "",
		"attended": g.attended,
		"participated": g.participated,
		"held": g.held,
		"sessions": [
			{
				"date": s.date,
				"date_fmt": s.date_fmt,
				"weekday": s.weekday,
				"time": s.time or "",
				"from_fmt": s.from_fmt or "",
				"to_fmt": s.to_fmt or "",
				"venue": s.venue or "",
				"faculty": s.faculty or "",
				"slot_label": s.slot_label,
				"attendance": s.attendance,
				"participation": s.participation,
			}
			for s in g.sessions
		],
	}
