"""Parent Portal entry / exit: the ward's full RFID swipe history, a page at a time.

The dashboard shows the latest 5 swipes; the Entry / exit page pages through all of them,
optionally within a date range. The caller has already checked the student is the parent's
own ward.
"""

import frappe
from frappe.utils import cint, format_datetime, formatdate, getdate

MAX_PAGE = 100


def get_page(student_name, start=0, page_length=50, from_date=None, to_date=None):
	start = max(cint(start), 0)
	page_length = min(max(cint(page_length) or 50, 1), MAX_PAGE)
	filters = [["student", "=", student_name]]
	from_d = _date(from_date)
	to_d = _date(to_date)
	if from_d and to_d and from_d > to_d:
		frappe.throw(frappe._("From date must be on or before To date."), frappe.ValidationError)
	if from_d:
		filters.append(["swipe_time", ">=", f"{from_d} 00:00:00"])
	if to_d:
		filters.append(["swipe_time", "<=", f"{to_d} 23:59:59.999999"])

	# One extra row tells the page whether there is more to load
	rows = frappe.get_all(
		"Attendance Log",
		filters=filters,
		fields=["name", "swipe_time", "location", "terminal_alias", "device_id", "source", "student_attendance"],
		order_by="swipe_time desc, name desc",
		offset=start,
		limit=page_length + 1,
		ignore_permissions=True,  # the parent's ward was checked by the caller
	)
	has_more = len(rows) > page_length
	rows = rows[:page_length]
	total = frappe.db.count("Attendance Log", filters)

	courses = _linked_courses([r.student_attendance for r in rows if r.student_attendance])
	return {
		"total": total,
		"start": start,
		"has_more": has_more,
		"items": [_item(r, courses) for r in rows],
	}


def latest(student_name, limit=5):
	"""The dashboard's latest swipes, in the same shape as the Entry / exit page."""
	return get_page(student_name, 0, limit)["items"]


def _item(r, courses):
	return {
		"id": r.name,
		"date": formatdate(r.swipe_time, "dd MMM yyyy") if r.swipe_time else "—",
		"day": formatdate(r.swipe_time, "EEE") if r.swipe_time else "",
		"clock": format_datetime(r.swipe_time, "hh:mm:ss a") if r.swipe_time else "—",
		"iso": str(r.swipe_time or ""),
		"place": r.terminal_alias or r.location or "",
		"location": r.location if r.terminal_alias and r.location != r.terminal_alias else "",
		"device": r.device_id or "",
		"source": r.source or "",
		"course": courses.get(r.student_attendance, ""),
	}


def _linked_courses(attendance_names):
	"""{Student Attendance: course name} for swipes that marked a class, in two queries."""
	names = sorted(set(attendance_names))
	if not names:
		return {}
	att = frappe.get_all(
		"Student Attendance",
		filters={"name": ["in", names]},
		fields=["name", "class_name", "course"],
		ignore_permissions=True,
	)
	class_ids = sorted({a.class_name for a in att if a.class_name})
	course_names = {}
	if class_ids:
		course_names = {
			c.name: c.course_name
			for c in frappe.get_all(
				"Classes", filters={"name": ["in", class_ids]}, fields=["name", "course_name"], ignore_permissions=True
			)
		}
	return {a.name: course_names.get(a.class_name) or a.course or a.class_name or "" for a in att}


def _date(value):
	if not value:
		return None
	try:
		return getdate(value)
	except Exception:
		frappe.throw(frappe._("Invalid date."), frappe.ValidationError)
