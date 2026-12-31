"""Time Table.faculty: a Table MultiSelect of Class Faculty rows.

Every existing session gets its lead (`instructor`) as its only faculty row,
so clash checks and faculty session lists, which now read the table, still
find it. One INSERT ... SELECT: there can be tens of thousands of sessions.
"""

import frappe


def execute():
	now = frappe.utils.now()
	frappe.db.sql(
		"""
		INSERT INTO `tabClass Faculty`
			(name, creation, modified, modified_by, owner, docstatus, idx,
			 parent, parentfield, parenttype, faculty, faculty_name)
		SELECT
			SUBSTRING(MD5(CONCAT('tt-faculty-', tt.name)), 1, 10), %(now)s, %(now)s,
			'Administrator', 'Administrator', tt.docstatus, 1,
			tt.name, 'faculty', 'Time Table', tt.instructor, f.first_name
		FROM `tabTime Table` tt
		JOIN `tabFaculty` f ON f.name = tt.instructor
		WHERE IFNULL(tt.instructor, '') != ''
			AND NOT EXISTS (
				SELECT 1 FROM `tabClass Faculty` cf
				WHERE cf.parenttype = 'Time Table' AND cf.parentfield = 'faculty' AND cf.parent = tt.name
			)
		""",
		{"now": now},
	)
