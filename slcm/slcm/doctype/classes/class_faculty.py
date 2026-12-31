# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Faculty of a class.

Classes.faculty is a Table MultiSelect of Class Faculty rows. Every faculty
listed has the same rights on the class: teach it, see its students and mark
its attendance. Read the list through these helpers, never as a column.
"""

import frappe

CHILD = "Class Faculty"


def class_faculty(class_name: str) -> list[str]:
	"""Faculty IDs of a class, in the order they were added."""
	if not class_name:
		return []
	return frappe.get_all(
		CHILD,
		filters={"parenttype": "Classes", "parentfield": "faculty", "parent": class_name},
		pluck="faculty",
		order_by="idx asc",
		ignore_permissions=True,
	)


def first_class_faculty(class_name: str) -> str | None:
	"""The first faculty of a class: the default instructor of new sessions."""
	ids = class_faculty(class_name)
	return ids[0] if ids else None


def is_class_faculty(class_name: str, faculty: str) -> bool:
	if not (class_name and faculty):
		return False
	return bool(
		frappe.db.exists(
			CHILD,
			{
				"parenttype": "Classes",
				"parentfield": "faculty",
				"parent": class_name,
				"faculty": faculty,
			},
		)
	)


def faculty_class_names(faculty: str | list[str]) -> list[str]:
	"""Names of every class this faculty (or any of these faculty) is listed on."""
	if not faculty:
		return []
	match = faculty if isinstance(faculty, str) else ["in", list(faculty)]
	return frappe.get_all(
		CHILD,
		filters={"parenttype": "Classes", "parentfield": "faculty", "faculty": match},
		pluck="parent",
		distinct=True,
		ignore_permissions=True,
	)


def classes_with_faculty(class_names: list[str]) -> set[str]:
	"""The given classes that have at least one faculty."""
	if not class_names:
		return set()
	return set(
		frappe.get_all(
			CHILD,
			filters={"parenttype": "Classes", "parentfield": "faculty", "parent": ["in", list(class_names)]},
			pluck="parent",
			distinct=True,
			ignore_permissions=True,
		)
	)


def faculty_by_class(class_names: list[str]) -> dict[str, list[str]]:
	"""{class name: [faculty IDs]} for many classes in one query."""
	result = {}
	if not class_names:
		return result
	for row in frappe.get_all(
		CHILD,
		filters={"parenttype": "Classes", "parentfield": "faculty", "parent": ["in", list(class_names)]},
		fields=["parent", "faculty"],
		order_by="idx asc",
		ignore_permissions=True,
	):
		result.setdefault(row.parent, []).append(row.faculty)
	return result


def with_class_faculty(rows: list) -> list:
	"""Set row.faculty to each class's first faculty ID (rows of Classes, keyed by name),
	for callers that read one faculty per class. Classes.faculty is a child table, so it
	cannot be selected as a column."""
	by_class = faculty_by_class([r.name for r in rows])
	for r in rows:
		r.faculty = (by_class.get(r.name) or [None])[0]
	return rows


def faculty_display_names(faculty_ids: list[str]) -> str:
	"""'First Last, First Last' for the given faculty, in that order."""
	if not faculty_ids:
		return ""
	# Faculty is autoincrement-named: names come back as ints, links as strings
	names = {
		str(f.name): " ".join(p for p in (f.first_name, f.last_name) if p) or str(f.name)
		for f in frappe.get_all(
			"Faculty",
			filters={"name": ["in", faculty_ids]},
			fields=["name", "first_name", "last_name"],
			ignore_permissions=True,
		)
	}
	return ", ".join(names.get(str(f), str(f)) for f in faculty_ids)
