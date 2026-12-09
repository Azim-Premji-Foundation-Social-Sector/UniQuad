"""Classes.faculty: one Faculty link -> Table MultiSelect of Class Faculty.

Runs after model sync. The old `faculty` column is no longer a field, but the
table still has it: each class gets its faculty as the first Class Faculty
row and faculty_name is rebuilt from the list. The column is then dropped, so
code that still reads it fails loudly instead of reading stale data.
"""

import frappe

from slcm.slcm.doctype.classes.class_faculty import faculty_display_names


def execute():
	if "faculty" in frappe.db.get_table_columns("Classes"):
		copy_old_faculty()
		frappe.db.sql_ddl("ALTER TABLE `tabClasses` DROP COLUMN `faculty`")
	refresh_faculty_names()


def copy_old_faculty():
	rows = frappe.db.sql(
		"""SELECT name, faculty FROM `tabClasses` WHERE IFNULL(faculty, '') != ''""", as_dict=True
	)
	listed = set(frappe.get_all("Class Faculty", filters={"parenttype": "Classes"}, pluck="parent"))
	now = frappe.utils.now()
	for r in rows:
		if r.name in listed or not frappe.db.exists("Faculty", r.faculty):
			continue
		frappe.get_doc(
			{
				"doctype": "Class Faculty",
				"parent": r.name,
				"parenttype": "Classes",
				"parentfield": "faculty",
				"idx": 1,
				"faculty": r.faculty,
				"creation": now,
				"modified": now,
				"faculty_name": frappe.db.get_value("Faculty", r.faculty, "first_name"),
			}
		).db_insert()


def refresh_faculty_names():
	by_class = {}
	for r in frappe.get_all(
		"Class Faculty", filters={"parenttype": "Classes"}, fields=["parent", "faculty"], order_by="idx asc"
	):
		by_class.setdefault(r.parent, []).append(r.faculty)
	for name in frappe.get_all("Classes", pluck="name"):
		frappe.db.set_value(
			"Classes",
			name,
			"faculty_name",
			faculty_display_names(by_class.get(name, [])),
			update_modified=False,
		)
