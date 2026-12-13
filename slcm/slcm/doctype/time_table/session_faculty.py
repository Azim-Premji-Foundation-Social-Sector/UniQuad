# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Faculty of a Time Table session.

Time Table.faculty is a Table MultiSelect of Class Faculty rows: everyone who
takes the session. Time Table.instructor stays as the lead faculty (always the
first row), so code that reads one faculty per session keeps working. Clash
checks and "my sessions" lists read the table, so co-faculty count too.
"""

import frappe

CHILD = "Class Faculty"
FIELD = "faculty"


def sync_session_faculty(doc):
	"""Make the faculty rows and the lead (instructor) agree.

	No rows: the lead becomes the only row, or else every faculty of the class.
	Older single-faculty paths (Apply to Future Occurrences, Bulk Time Table)
	still set only `instructor`; on an existing session a changed lead replaces
	the first row instead of being overwritten by it."""
	ids = faculty_ids(doc.get(FIELD))
	lead = str(doc.instructor) if doc.instructor else None
	if not ids:
		ids = [lead] if lead else _default_faculty(doc)
	elif lead and lead not in ids and _lead_was_changed(doc, lead):
		ids = [lead] + ids[1:]
	if ids != faculty_ids(doc.get(FIELD)):
		doc.set(FIELD, [{"faculty": f} for f in ids])
	doc.instructor = ids[0] if ids else None


def faculty_ids(rows) -> list[str]:
	"""Faculty IDs, in order and without repeats, from Class Faculty rows,
	dicts or plain IDs (the dialog sends either)."""
	ids = []
	for row in rows or []:
		fac = row if isinstance(row, str | int) else row.get("faculty")
		if fac and str(fac) not in ids:
			ids.append(str(fac))
	return ids


def faculty_bookings(faculty, from_date, to_date, exclude=()) -> list:
	"""Live (not cancelled) sessions of any of these faculty between the dates:
	name, schedule_date, from_time, to_time, course, title and the faculty."""
	ids = faculty_ids(faculty)
	if not ids:
		return []
	tt = frappe.qb.DocType("Time Table")
	cf = frappe.qb.DocType(CHILD)
	query = (
		frappe.qb.from_(tt)
		.join(cf)
		.on((cf.parent == tt.name) & (cf.parenttype == "Time Table") & (cf.parentfield == FIELD))
		.select(tt.name, tt.schedule_date, tt.from_time, tt.to_time, tt.course, tt.title, cf.faculty)
		.where(cf.faculty.isin(ids))
		.where(tt.schedule_date.between(from_date, to_date))
		.where(tt.docstatus < 2)
		.where(tt.is_cancelled == 0)
	)
	if exclude:
		query = query.where(tt.name.notin(list(exclude)))
	return query.run(as_dict=True)


def faculty_session_filter(faculty) -> list:
	"""frappe.get_all filter on Time Table: sessions this faculty takes."""
	return [CHILD, FIELD, "=", str(faculty)]


def faculty_session_subquery(faculty) -> str:
	"""SQL: names of the Time Table sessions this faculty takes."""
	return (
		f"SELECT parent FROM `tab{CHILD}` WHERE parenttype = 'Time Table'"
		f" AND parentfield = '{FIELD}' AND faculty = {frappe.db.escape(str(faculty))}"
	)


def _lead_was_changed(doc, lead) -> bool:
	# Against the stored value, not has_value_changed: bulk edits run
	# validate before save, when there is no doc_before_save yet.
	if doc.is_new():
		return False
	stored = doc.get_db_value("instructor")
	return str(stored or "") != lead


def _default_faculty(doc) -> list[str]:
	if doc.get("based_on") == "Combined Class":
		from slcm.slcm.doctype.classes.class_faculty import class_faculty
		from slcm.slcm.doctype.time_table.combined_class import combined_class_ids

		ids = []
		for cname in combined_class_ids(doc.get("combined_classes")):
			ids.extend(class_faculty(cname))
		return faculty_ids(ids)
	if not doc.class_name:
		return []
	from slcm.slcm.doctype.classes.class_faculty import class_faculty

	return faculty_ids(class_faculty(doc.class_name))
