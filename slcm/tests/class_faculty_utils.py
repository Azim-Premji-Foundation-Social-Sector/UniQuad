"""Test helper: give a class its faculty without saving the whole Classes document.

Classes.faculty is a Table MultiSelect (Class Faculty rows), so it can't be set with
frappe.db.set_value like a column.
"""

import frappe


def set_class_faculty(class_name: str, faculty: str | list[str] | None) -> None:
	"""Replace the class's faculty rows with `faculty` (one ID, a list, or None to clear)."""
	ids = [str(f) for f in ([faculty] if isinstance(faculty, str | int) else (faculty or []))]
	frappe.db.delete("Class Faculty", {"parenttype": "Classes", "parentfield": "faculty", "parent": class_name})
	for idx, fac in enumerate(ids, start=1):
		frappe.get_doc(
			{
				"doctype": "Class Faculty",
				"parenttype": "Classes",
				"parentfield": "faculty",
				"parent": class_name,
				"idx": idx,
				"faculty": fac,
			}
		).db_insert()


def clear_faculty_classes(faculty: str) -> None:
	"""Take this faculty member off every class."""
	frappe.db.delete("Class Faculty", {"parenttype": "Classes", "parentfield": "faculty", "faculty": str(faculty)})
