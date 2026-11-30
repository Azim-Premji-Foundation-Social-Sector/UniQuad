"""Faculty Announcements a faculty member may see: active, published, not expired, and targeted at
all faculty, their department or them. Used by the Announcements page and the navbar bell
(which, before the Vue rebuild, read the admission "Portal Announcement" DocType by mistake)."""

import frappe
from frappe.utils import formatdate, nowdate
from frappe.utils.html_utils import sanitize_html

PRIORITY_ORDER = {"Urgent": 0, "Important": 1, "Normal": 2}


def visible_announcements(faculty_name, limit=None, with_content=True):
	today = nowdate()
	department = frappe.db.get_value("Faculty", faculty_name, "department") or ""
	fa = frappe.qb.DocType("Faculty Announcement")
	dept = frappe.qb.DocType("Announcement Department Target")
	fac = frappe.qb.DocType("Announcement Faculty Target")
	from frappe.query_builder.functions import Coalesce

	fields = [fa.name, fa.title, fa.announcement_type, fa.priority, fa.publish_date, fa.expiry_date, fa.target_audience, fa.creation]
	if with_content:
		fields.append(fa.content)
	q = (
		frappe.qb.from_(fa)
		.select(*fields)
		.where(fa.is_active == 1)
		.where(fa.publish_date <= today)
		.where(Coalesce(fa.expiry_date, "9999-12-31") >= today)
		.where(
			(Coalesce(fa.target_audience, "All Faculty") == "All Faculty")
			| (
				(fa.target_audience == "Specific Department(s)")
				& fa.name.isin(frappe.qb.from_(dept).select(dept.parent).where(dept.department == department))
			)
			| (
				(fa.target_audience == "Specific Faculty")
				& fa.name.isin(frappe.qb.from_(fac).select(fac.parent).where(fac.faculty == str(faculty_name)))
			)
		)
	)
	rows = q.run(as_dict=True)
	# Urgent first, then Important, then Normal; newest first within each
	rows.sort(key=lambda r: (PRIORITY_ORDER.get(r.priority or "Normal", 3), -(r.publish_date or r.creation.date()).toordinal()))
	if limit:
		rows = rows[:limit]
	out = []
	for r in rows:
		item = {
			"name": r.name,
			"title": r.title or "",
			"announcement_type": r.announcement_type or "General",
			"priority": r.priority or "Normal",
			"publish_date": str(r.publish_date or ""),
			"publish_fmt": formatdate(r.publish_date, "dd MMM yyyy") if r.publish_date else "",
			"expiry_fmt": formatdate(r.expiry_date, "dd MMM yyyy") if r.expiry_date else "",
			"target_audience": r.target_audience or "All Faculty",
		}
		if with_content:
			# Text Editor HTML, sanitised again on the way out (the app shows it with v-html)
			item["content"] = sanitize_html(r.content or "")
		out.append(item)
	return out
