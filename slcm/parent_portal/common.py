"""Small rules shared by the parent portal pages, so the dashboard, the Attendance page and the
navbar alerts always agree."""

import frappe
from frappe.utils import flt


def attendance_stats(summaries, good_threshold):
	"""Average, courses below the threshold and courses eligible for the exam.

	A summary without a percentage (no classes held yet) is left out of the average and is
	not counted as below the threshold: it has no attendance to judge yet.
	"""
	percs = [flt(s.get("attendance_percentage")) for s in summaries if s.get("attendance_percentage") is not None]
	return frappe._dict(
		avg=round(sum(percs) / len(percs), 1) if percs else None,
		below=sum(1 for p in percs if p < good_threshold),
		eligible=sum(1 for s in summaries if s.get("eligible_for_exam")),
		total=len(summaries),
	)


def attendance_band(pct, settings):
	"""good / warn / danger for a percentage, from the portal settings' thresholds."""
	if pct is None:
		return ""
	pct = flt(pct)
	if pct >= flt(settings.get("att_good_threshold") or 75):
		return "good"
	if pct >= flt(settings.get("att_warn_threshold") or 60):
		return "warn"
	return "danger"


def class_course_names(class_names):
	"""{Classes name: course_name} in one query."""
	names = sorted({c for c in class_names if c})
	if not names:
		return {}
	return {
		r.name: r.course_name
		for r in frappe.get_all(
			"Classes", filters={"name": ["in", names]}, fields=["name", "course_name"], ignore_permissions=True
		)
		if r.course_name
	}


def course_names(courses):
	"""{Course name: course_name} in one query."""
	names = sorted({c for c in courses if c})
	if not names:
		return {}
	return {
		r.name: r.course_name
		for r in frappe.get_all(
			"Course", filters={"name": ["in", names]}, fields=["name", "course_name"], ignore_permissions=True
		)
		if r.course_name
	}


def fmt_time(t):
	"""A Time / timedelta / "HH:MM:SS" value as "9:05 AM"."""
	if not t:
		return ""
	try:
		if hasattr(t, "seconds") and not hasattr(t, "hour"):  # timedelta (MariaDB TIME)
			h, rem = divmod(int(t.seconds), 3600)
			m = rem // 60
		elif hasattr(t, "hour"):
			h, m = t.hour, t.minute
		else:
			parts = str(t).split(":")
			h, m = int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
		return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"
	except Exception:
		return str(t)
