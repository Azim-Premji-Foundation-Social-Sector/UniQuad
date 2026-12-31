# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Faculty Portal Grades APIs (slcm/api/faculty_grades.py, faculty_assessment_marks.py) and the
Student Course Marks permission hooks (slcm/faculty_portal/marks_permissions.py).

Run:  bench --site <site> run-tests --module slcm.tests.test_faculty_portal_grades

Uses an existing Course Schema Assignment and Student Enrollment (skipped on a site without them);
the faculty user, Faculty record and Classes record are created inside the test and rolled back.

Rules:
  G1  Writes are POST only; reads GET.
  G2  The Faculty Portal role is required for the APIs too.
  G3  Only the faculty member's own course + term; another course is refused.
  G4  save_changes saves valid cells and refuses invalid ones (above the maximum) per cell.
  G5  Enable Marks Entry off: the sheet is read-only and saves are refused.
  G6  Submitted → Draft only when Allow Marks Edit After Submission is on (S9).
  G7  Improvement marks can't exceed the course's maximum total (S10).
  G8  Student Course Marks: a faculty-only user sees and opens only rows of courses they teach (S5).
  G9  The exam plan in the "not set up" message is escaped.
  G10 An administrator's preview can't save.
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from slcm.api import faculty_assessment_marks as am
from slcm.api import faculty_grades as fg
from slcm.faculty_portal import access, marks_permissions

USER = "fg-test-faculty@example.com"
CLASS_NAME = "FG-TEST-CLASS-0001"


class TestFacultyPortalGrades(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.ready = False
		csa = frappe.db.sql(
			"""SELECT csa.course, csa.exam_plan, ep.term, csa.evaluation_schema
			FROM `tabCourse Schema Assignment` csa JOIN `tabExam Plan` ep ON ep.name = csa.exam_plan
			WHERE IFNULL(csa.evaluation_schema, '') != '' LIMIT 1""",
			as_dict=True,
		)
		enrollment = frappe.db.sql(
			"SELECT name, student FROM `tabStudent Enrollment` WHERE docstatus < 2 AND IFNULL(student, '') != '' LIMIT 1",
			as_dict=True,
		)
		if not csa or not enrollment:
			return
		cls.csa, cls.enrollment = csa[0], enrollment[0]
		cls.student = cls.enrollment.student
		cls.columns = fg._get_marks_columns(cls.csa.evaluation_schema)
		if not cls.columns:
			return
		cls.ready = True

		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{"doctype": "User", "email": USER, "first_name": "FG Test", "user_type": "Website User", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", USER).add_roles("slcm_Faculty")
		faculty = frappe.get_doc(
			{
				"doctype": "Faculty",
				"faculty_id": "FG-TEST-001",
				"first_name": "FG Test",
				"status": "Active",
				"email": USER,
				"user_id": USER,
				"photo": "/files/x.png",
			}
		)
		faculty.flags.ignore_mandatory = True  # test fixture only
		faculty.insert(ignore_permissions=True)
		cls.faculty = str(faculty.name)
		frappe.get_doc(
			{
				"doctype": "Classes",
				"name": CLASS_NAME,
				"course": cls.csa.course,
				"academic_term": cls.csa.term,
				"faculty": cls.faculty,
			}
		).db_insert()
		frappe.get_doc(
			{
				"doctype": "Class Enrolled Student",
				"parent": CLASS_NAME,
				"parenttype": "Classes",
				"parentfield": "enrolled_students",
				"student_enrollment": cls.enrollment.name,
				"status": "Enrolled",
				"idx": 1,
			}
		).db_insert()

	def setUp(self):
		if not self.ready:
			self.skipTest("needs a Course Schema Assignment with assessments and a Student Enrollment")
		# Each test starts from the class fixtures; tearDown undoes what it changed
		frappe.db.savepoint("fg_test")
		frappe.db.set_single_value("Faculty Portal Settings", "enable_marks_entry", 1)
		frappe.db.set_single_value("Faculty Portal Settings", "allow_marks_edit_after_submission", 0)
		frappe.set_user(USER)
		self.args = {"course": self.csa.course, "academic_term": self.csa.term, "exam_plan": self.csa.exam_plan}

	def tearDown(self):
		frappe.set_user("Administrator")
		if self.ready:
			frappe.db.rollback(save_point="fg_test")
			frappe.flags.pop("scm_perm_faculty", None)
			frappe.clear_cache(user=USER)

	def col(self, i=0):
		c = self.columns[i]
		return {"component": c.component, "assessment_type": c.assessment_type, "max": c.maximum_marks}

	# G1
	def test_writes_are_post_only(self):
		allowed = frappe.allowed_http_methods_for_whitelisted_func
		for fn in (fg.save_changes, fg.set_status, fg.auto_generate_grades, fg.import_marks, am.save_marks, am.import_sheet):
			self.assertEqual(allowed[fn], ["POST"], fn.__name__)
		for fn in (fg.get_courses, fg.get_grade_sheet, fg.get_reexam_sheet, am.get_assessments, am.get_marks_sheet):
			self.assertEqual(allowed[fn], ["GET"], fn.__name__)
		# Unused single-cell saves (they committed inside the request): save_changes does all of it
		for name in ("save_mark", "save_grade", "save_remark", "save_reexam_mark", "save_improvement_mark"):
			self.assertFalse(hasattr(fg, name), name)

	# G2
	def test_portal_role_required(self):
		with patch("slcm.utils.portal_access.get_portal_roles", return_value={"faculty": ["No Such Role"], "student": [], "parent": []}):
			with self.assertRaises(frappe.PermissionError):
				fg.get_courses()

	# G3
	def test_only_own_course(self):
		keys = [c["key"] for c in fg.get_courses()]
		self.assertIn(f"{self.csa.course}::{self.csa.term}", keys)
		sheet = fg.get_grade_sheet(**self.args)
		self.assertEqual([s["student"] for s in sheet["students"]], [self.student])
		self.assertIn("max_total", sheet["info"])
		with self.assertRaises(frappe.PermissionError):
			fg.get_grade_sheet(course=self.csa.course, academic_term="Not My Term")

	# G4
	def test_save_changes_per_cell(self):
		c = self.col()
		r = fg.save_changes(
			**self.args,
			changes=[
				{"kind": "mark", "student": self.student, "component": c["component"], "assessment_type": c["assessment_type"], "value": "7.456"},
				{"kind": "mark", "student": self.student, "component": c["component"], "assessment_type": c["assessment_type"], "value": str(c["max"] + 1)},
				{"kind": "mark", "student": "NOT-MINE", "component": c["component"], "assessment_type": c["assessment_type"], "value": "1"},
			],
		)
		self.assertTrue(r["results"][0]["ok"])
		self.assertFalse(r["results"][1]["ok"])
		self.assertFalse(r["results"][2]["ok"])
		entry = r["rows"][self.student]["entries"][f"{c['component']}|{c['assessment_type']}"]
		# The value of the last valid write survives; the invalid one was rolled back
		self.assertIn(entry["marks"], (7.46,))

	# G5
	def test_marks_entry_off(self):
		frappe.db.set_single_value("Faculty Portal Settings", "enable_marks_entry", 0)
		self.assertTrue(fg.get_grade_sheet(**self.args)["info"]["edit_block"])
		c = self.col()
		with self.assertRaises(frappe.PermissionError):
			fg.save_changes(**self.args, changes=[{"kind": "mark", "student": self.student, **c, "value": "1"}])

	# G6
	def test_submitted_back_to_draft_needs_setting(self):
		self.assertEqual(fg.set_status(**self.args, status="Submitted", students=[self.student])["updated"], 1)
		with self.assertRaises(frappe.PermissionError):
			fg.set_status(**self.args, status="Draft", students=[self.student])
		frappe.db.set_single_value("Faculty Portal Settings", "allow_marks_edit_after_submission", 1)
		self.assertEqual(fg.set_status(**self.args, status="Draft", students=[self.student])["updated"], 1)

	# G7
	def test_improvement_capped(self):
		ctx = fg._context(**self.args)
		top = fg.course_max_total(ctx.evaluation_schema)
		self.assertTrue(top)
		self.assertEqual(fg._capped_improvement(ctx, str(top)), top)
		with self.assertRaises(frappe.ValidationError):
			fg._capped_improvement(ctx, str(top + 1))

	# G8
	def test_student_course_marks_scoped(self):
		mine = frappe.get_doc({"doctype": "Student Course Marks", "course": self.csa.course, "academic_term": self.csa.term})
		other = frappe.get_doc({"doctype": "Student Course Marks", "course": self.csa.course, "academic_term": "Other Term"})
		self.assertTrue(marks_permissions.has_permission(mine, "write", USER))
		self.assertFalse(marks_permissions.has_permission(other, "write", USER))
		self.assertIn(frappe.db.escape(self.faculty), marks_permissions.query_conditions(USER))
		# Another role with marks access (e.g. Academics User) is not restricted
		frappe.set_user("Administrator")
		frappe.get_doc("User", USER).add_roles("Academics User")
		frappe.flags.pop("scm_perm_faculty", None)
		frappe.clear_cache(user=USER)
		self.assertEqual(marks_permissions.query_conditions(USER), "")
		self.assertTrue(marks_permissions.has_permission(other, "write", USER))

	# G9
	def test_exam_plan_escaped(self):
		with self.assertRaises(frappe.ValidationError) as cm:
			fg.get_grade_sheet(course=self.csa.course, academic_term=self.csa.term, exam_plan="<img src=x onerror=alert(1)>")
		self.assertNotIn("<img", str(cm.exception))

	# G10
	def test_preview_is_read_only(self):
		with patch("slcm.faculty_portal.access.is_admin_preview", return_value=True):
			with self.assertRaises(frappe.PermissionError):
				access.require_write()
		with patch("slcm.api.faculty_grades.require_write", side_effect=frappe.PermissionError):
			with self.assertRaises(frappe.PermissionError):
				fg.save_changes(**self.args, changes=[{"kind": "remark", "student": self.student, "value": "x"}])
