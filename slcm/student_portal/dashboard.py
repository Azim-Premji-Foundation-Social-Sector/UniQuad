"""Dashboard of the Student Portal (old www/student-portal/index.py).

Panels follow Student Portal Settings: show_cgpa, show_today_classes, show_fee_summary,
show_course_insights, show_enrollment_info, show_announcements_ticker (show_quick_actions and the
important links are drawn from the boot settings). A panel that is off is not computed.

Fixes against the old page:
  - upcoming attendance sessions were read site-wide (limit 10) and then filtered to the student's
    classes, and asked for fields Attendance Session doesn't have (status, start_time, venue), so
    the list was always empty: now read for the student's classes only, with the real fields;
  - "Current Courses" counted Withdrawn / Dropped course rows: they are left out;
  - the current term fell back to the site's current term (not the student's): it no longer does;
  - N+1 Classes lookups per attendance summary / course are batched.
"""

import frappe
from frappe.utils import add_days, flt, formatdate, getdate, today

from slcm.slcm.doctype.classes.class_faculty import with_class_faculty
from slcm.slcm.doctype.student_enrollment.student_enrollment import get_current_log
from slcm.student_portal.boot import _ordinal_year

NOT_CURRENT = ("Withdrawn", "Dropped")

PANELS = (
	"show_cgpa",
	"show_today_classes",
	"show_fee_summary",
	"show_course_insights",
	"show_enrollment_info",
	"show_announcements_ticker",
)


def fmt_time(t) -> str:
	"""timedelta / "HH:MM[:SS]" → "9:30 AM"; empty → ""."""
	if t is None or t == "":
		return ""
	if hasattr(t, "seconds"):
		total = int(t.total_seconds()) if hasattr(t, "total_seconds") else int(t.seconds)
		h, rem = divmod(total, 3600)
		m = rem // 60
	elif isinstance(t, str):
		parts = t.split(":")
		try:
			h = int(parts[0])
			m = int(parts[1]) if len(parts) > 1 else 0
		except ValueError:
			return t
	else:
		return str(t)
	h %= 24
	return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def _on(settings, key) -> bool:
	return bool(int(settings.get(key) or 0))


def active_enrollment(student: str):
	"""The latest Enrolled Student Enrollment (else the latest one), with the Academic Log's
	academic year / year of study."""
	fields = ["name", "batch", "program", "status", "faculty_advisor", "enrollment_date"]
	rows = frappe.get_all(
		"Student Enrollment",
		filters={"student": student, "status": "Enrolled"},
		fields=fields,
		order_by="creation desc",
		limit=1,
		ignore_permissions=True,
	) or frappe.get_all(
		"Student Enrollment",
		filters={"student": student},
		fields=fields,
		order_by="creation desc",
		limit=1,
		ignore_permissions=True,
	)
	if not rows:
		return None
	enr = rows[0]
	log = get_current_log(enr.name)
	enr.academic_year = log.academic_year if log else None
	enr.year_no = log.year_no if log else None
	return enr


def _class_names(student, summaries):
	from slcm.api.student_portal import _student_class_names

	try:
		return _student_class_names(student)
	except Exception:
		return {s.class_name for s in summaries if s.class_name}


def _classes_info(names) -> dict:
	names = [n for n in set(names) if n]
	if not names:
		return {}
	rows = with_class_faculty(
		frappe.get_all(
			"Classes",
			filters={"name": ["in", names]},
			fields=["name", "course_name", "faculty_name", "credit", "academic_term"],
			ignore_permissions=True,
		)
	)
	return {r.name: r for r in rows}


def outstanding(student: str) -> tuple[float, int]:
	"""The Fees page's "Outstanding" (every charge: demands, invoices, re-exam fees, fines) and its
	pending charge count; falls back to Fee Invoice balances when the Fees builder is missing or
	fails (as the old dashboard did)."""
	amount, count = None, 0
	try:
		from slcm.student_portal.fees import outstanding_summary

		amount, count = outstanding_summary(student)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Student Dashboard: fee outstanding")
		amount = None
	if amount is None:
		invoices = frappe.get_all(
			"Fee Invoice",
			filters={"student": student},
			fields=["outstanding_amount"],
			order_by="creation desc",
			limit=20,
			ignore_permissions=True,
		)
		amount = sum(flt(i.outstanding_amount) for i in invoices)
		count = sum(1 for i in invoices if flt(i.outstanding_amount) > 0)
	return flt(amount), int(count or 0)


def build(student: str, settings: dict) -> dict:
	on = {k: _on(settings, k) for k in PANELS}
	s = (
		frappe.db.get_value(
			"Student Master",
			student,
			[
				"student_status",
				"registration_status",
				"current_term",
				"current_year",
				"academic_year",
				"is_hosteller",
				"current_cgpa",
			],
			as_dict=True,
		)
		or frappe._dict()
	)
	enrollment = active_enrollment(student)
	now = getdate(today())

	# ── Attendance summaries (courses fallback, course insights, eligibility) ──
	summaries = frappe.get_all(
		"Attendance Summary",
		filters={"student": student},
		fields=["attendance_percentage", "eligible_for_exam", "class_name", "course"],
		order_by="creation desc",
		limit=50,
		ignore_permissions=True,
	)
	att_map = {}
	for a in summaries:
		if a.class_name:
			att_map[a.class_name] = a
		if a.course:
			att_map.setdefault(a.course, a)
	avg_att = (
		round(sum(flt(a.attendance_percentage) for a in summaries) / len(summaries), 1) if summaries else 0.0
	)

	# ── Current courses: this academic year's Student Enrollment Course rows ──
	enrolled = []
	if enrollment:
		filters = {"parent": enrollment.name, "parenttype": "Student Enrollment"}
		if enrollment.academic_year:
			filters["academic_year"] = enrollment.academic_year
		# Withdrawn / dropped courses are not current (the old count included them)
		filters["status"] = ["not in", list(NOT_CURRENT)]
		enrolled = frappe.get_all(
			"Student Enrollment Course",
			filters=filters,
			fields=["class_name", "course", "credits", "course_type", "status", "grade"],
			ignore_permissions=True,
		)
	classes = _classes_info([e.class_name for e in enrolled] + [a.class_name for a in summaries])
	if not enrolled and summaries:
		# Fallback: the courses of the attendance summaries
		enrolled = [
			frappe._dict(class_name=a.class_name or "", course=a.course or "", credits=0, course_type="—")
			for a in summaries
		]

	total_outstanding, outstanding_count = outstanding(student)
	year = (enrollment.year_no if enrollment else None) or s.current_year

	out = {
		"panels": on,
		"student": {
			"status": s.student_status or "Active",
			"registration_status": s.registration_status or "",
			# The student's own programme term (no fallback to the site's term, which is not theirs)
			"current_term": s.current_term or "",
			"year_of_study": _ordinal_year(year) if year else "",
			"academic_year": s.academic_year or "",
			"is_hosteller": bool(s.is_hosteller),
		},
		"kpis": {
			"course_count": len(enrolled),
			"total_outstanding": total_outstanding,
			"outstanding_count": outstanding_count,
			"has_dues": total_outstanding > 0,
			"avg_attendance": avg_att,
			"courses_eligible": sum(1 for a in summaries if a.eligible_for_exam),
			"cgpa": round(flt(s.current_cgpa), 2) if on["show_cgpa"] else None,
		},
		"today": str(now),
	}

	if on["show_course_insights"]:
		course_rows = []
		course_meta = {}
		course_ids = [e.course for e in enrolled[:6] if e.course and not e.class_name]
		if course_ids:
			course_meta = {
				r.name: r
				for r in frappe.get_all(
					"Course",
					filters={"name": ["in", course_ids]},
					fields=["name", "course_name", "credit_value"],
					ignore_permissions=True,
				)
			}
		for e in enrolled[:6]:
			co = classes.get(e.class_name) if e.class_name else None
			cm = course_meta.get(e.course) if not co else None
			att = att_map.get(e.class_name) or att_map.get(e.course) or frappe._dict()
			course_rows.append(
				{
					"class_name": e.class_name or "",
					"course": e.course or "",
					"course_name": (co and co.course_name) or (cm and cm.course_name) or e.course or "—",
					"credits": (co and co.credit) or (cm and cm.credit_value) or e.credits or 0,
					"faculty": (co and (co.faculty_name or co.faculty)) or "—",
					"attendance_pct": round(flt(att.get("attendance_percentage")), 1),
					"has_attendance": bool(att),
					"eligible": bool(att.get("eligible_for_exam")) if att else None,
				}
			)
		out["courses"] = course_rows

	if on["show_enrollment_info"]:
		out["enrollment"] = (
			{
				"name": enrollment.name,
				"program": enrollment.program or "",
				"batch": enrollment.batch or "",
				"status": enrollment.status or "",
				"faculty_advisor": enrollment.faculty_advisor or "",
				"enrollment_date": str(enrollment.enrollment_date or ""),
				"academic_year": enrollment.academic_year or "",
				"year_no": enrollment.year_no or "",
			}
			if enrollment
			else None
		)

	if on["show_today_classes"]:
		out.update(_schedule(student, summaries, now))

	if on["show_fee_summary"]:
		invoices = frappe.get_all(
			"Fee Invoice",
			filters={"student": student},
			fields=[
				"name",
				"academic_term",
				"final_payable_amount",
				"paid_amount",
				"outstanding_amount",
				"status",
				"due_date",
			],
			order_by="creation desc",
			limit=3,
			ignore_permissions=True,
		)
		out["fee_invoices"] = [
			{
				"name": i.name,
				"academic_term": i.academic_term or "",
				"amount": flt(i.final_payable_amount),
				"paid": flt(i.paid_amount),
				"outstanding": flt(i.outstanding_amount),
				"status": i.status or "",
				"due_date": str(i.due_date or ""),
			}
			for i in invoices
		]

	if on["show_announcements_ticker"]:
		from slcm.student_portal.announcements import ticker

		try:
			out["ticker"] = ticker(student)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Student Dashboard: announcements ticker")
			out["ticker"] = []

	return out


def _schedule(student, summaries, now) -> dict:
	"""Today's classes, the next 7 days of classes and the next attendance sessions."""
	cos = _class_names(student, summaries)
	if not cos:
		return {"todays_classes": [], "week_classes": [], "upcoming_sessions": []}
	cos = list(cos)

	week = frappe.get_all(
		"Time Table",
		filters=[
			["class_name", "in", cos],
			["schedule_date", "between", [now, add_days(now, 6)]],
			["docstatus", "<", 2],
		],
		fields=[
			"name",
			"course",
			"class_name",
			"instructor",
			"schedule_date",
			"from_time",
			"to_time",
			"venue",
			"title",
		],
		order_by="schedule_date asc, from_time asc",
		limit=40,
		ignore_permissions=True,
	)
	sessions = frappe.get_all(
		"Attendance Session",
		filters=[
			["class_name", "in", cos],
			["session_date", ">=", now],
			["session_status", "not in", ["Cancelled", "Conducted"]],
			["docstatus", "<", 2],
		],
		fields=[
			"name",
			"session_date",
			"session_start_time",
			"session_end_time",
			"class_name",
			"session_type",
			"room",
		],
		order_by="session_date asc, session_start_time asc",
		limit=4,
		ignore_permissions=True,
	)
	info = _classes_info([r.class_name for r in week] + [s.class_name for s in sessions])

	def name_of(class_name, *fallbacks):
		co = info.get(class_name)
		return (co and co.course_name) or next((f for f in fallbacks if f), None) or "Class"

	todays, week_out = [], []
	for r in week:
		is_today = getdate(r.schedule_date) == now
		row = {
			"name": r.name,
			"class_name": r.class_name or "",
			"course_name": name_of(r.class_name, r.title, r.course, r.class_name),
			"faculty": (info.get(r.class_name) or {}).get("faculty_name") or r.instructor or "",
			"date": str(r.schedule_date),
			"date_fmt": formatdate(r.schedule_date, "EEE, dd MMM"),
			"is_today": is_today,
			"from_time": fmt_time(r.from_time),
			"to_time": fmt_time(r.to_time),
			"venue": r.venue or "",
		}
		if is_today and len(todays) < 6:
			todays.append(row)
		if len(week_out) < 8:
			week_out.append(row)

	return {
		"todays_classes": todays,
		"week_classes": week_out,
		"upcoming_sessions": [
			{
				"name": s.name,
				"course_name": name_of(s.class_name, s.class_name),
				"date": str(s.session_date),
				"date_fmt": formatdate(s.session_date, "EEE, dd MMM"),
				"from_time": fmt_time(s.session_start_time),
				"to_time": fmt_time(s.session_end_time),
				"session_type": s.session_type or "",
				"venue": s.room or "",
			}
			for s in sessions
		],
	}
