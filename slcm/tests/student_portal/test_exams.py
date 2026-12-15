"""Student Portal, Examinations area: Exam Timetable, Assessment Schedule, Grades, Re-Exam, Grade Appeal,
and the server-side gate on re-exam / improvement registration.

bench --site <site> run-tests --module slcm.tests.student_portal.test_exams
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from slcm.api import student_payment as pay_api
from slcm.api import student_portal as sp_api
from slcm.api import student_portal_exams as api
from slcm.student_portal import exam_registration, results
from slcm.tests.student_portal.test_shell import _student, _user

STUDENT_USER = "sp-exam-student@example.com"
NOBODY_USER = "sp-exam-nobody@example.com"
PLAN = "SPEX Test Exam Plan"
UNPUBLISHED_PLAN = "SPEX Test Exam Plan Unpublished"
COURSE = "SPEX-C1"  # taken and failed ("Ab")
OTHER_COURSE = "SPEX-C2"  # never taken
UNPUBLISHED_COURSE = "SPEX-C3"  # graded in the unpublished plan
SETTINGS = (
	"menu_results", "menu_grade_appeal", "menu_exam_schedule", "enable_re_exam_menu",
	"enable_counter_payment_re_exam", "enable_improvement_exam_menu", "enable_counter_payment_improvement",
)


def _insert(doc, name=None):
	d = frappe.get_doc(doc)
	if name:
		d.name = name
	d.flags.ignore_links = d.flags.ignore_mandatory = d.flags.ignore_validate = True
	d.db_insert()
	return d.name


def _seed(student):
	for course in (COURSE, OTHER_COURSE, UNPUBLISHED_COURSE):
		if not frappe.db.exists("Course", course):
			_insert({"doctype": "Course", "course_name": f"{course} Name", "course_code": course, "status": "Active"}, course)
	for plan in (PLAN, UNPUBLISHED_PLAN):
		if not frappe.db.exists("Exam Plan", plan):
			_insert({"doctype": "Exam Plan", "exam_name": plan, "status": "Completed"}, plan)
	for doctype in ("Student Course Marks", "Student Result Publish", "Re Exam Course Setting", "Improvement Exam Course Setting",
					"Re Exam Registration", "Improvement Exam Registration", "Grade Appeal", "Re Exam Student Override"):
		frappe.db.delete(doctype, {"exam_plan": ["in", [PLAN, UNPUBLISHED_PLAN]]})
	for plan, course in ((PLAN, COURSE), (UNPUBLISHED_PLAN, UNPUBLISHED_COURSE)):
		_insert({"doctype": "Student Course Marks", "student": student, "exam_plan": plan, "course": course,
				 "grade": "Ab", "total_marks": 21.5, "enrollment_status": "Enrolled"})
	_insert({"doctype": "Student Result Publish", "student": student, "exam_plan": PLAN, "is_published": 1,
			 "cumulative_gpa": 2.5, "term_percentage": 40, "published_on": today()})
	_insert({"doctype": "Student Result Publish", "student": student, "exam_plan": UNPUBLISHED_PLAN, "is_published": 0})
	for course in (COURSE, OTHER_COURSE):
		_insert({"doctype": "Re Exam Course Setting", "exam_plan": PLAN, "course": course, "re_exam_fee": 0,
				 "deadline_from": add_days(today(), -1), "deadline_to": add_days(today(), 5)})
		_insert({"doctype": "Improvement Exam Course Setting", "exam_plan": PLAN, "course": course, "improvement_fee": 0,
				 "deadline_to": add_days(today(), 5)})


class ExamsTestCase(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		_user(NOBODY_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		if not self.student:
			self.skipTest("needs at least one Student Master to copy")
		self._settings = {k: frappe.db.get_single_value("Student Portal Settings", k) for k in SETTINGS}
		for k in SETTINGS:
			frappe.db.set_single_value("Student Portal Settings", k, 1)
		_seed(self.student)

	def tearDown(self):
		frappe.set_user("Administrator")
		for k, v in self._settings.items():
			frappe.db.set_single_value("Student Portal Settings", k, 1 if v is None else v)


class TestAccess(ExamsTestCase):
	READS = (api.get_exam_timetable, api.get_exam_schedule, api.get_results, api.get_re_exam, api.get_grade_appeals)

	def test_guest_refused(self):
		frappe.set_user("Guest")
		for fn in self.READS:
			with self.assertRaises(frappe.AuthenticationError, msg=fn.__name__):
				fn()

	def test_user_without_student_record_refused(self):
		frappe.set_user(NOBODY_USER)
		for fn in self.READS:
			with self.assertRaises(frappe.PermissionError, msg=fn.__name__):
				fn()
		with self.assertRaises(frappe.PermissionError):
			api.submit_grade_appeal(PLAN, COURSE, "Grade Change", "x" * 30)

	def test_switched_off_pages_refused(self):
		for setting, fn in (("menu_results", api.get_results), ("enable_re_exam_menu", api.get_re_exam),
							("menu_grade_appeal", api.get_grade_appeals), ("menu_exam_schedule", api.get_exam_timetable)):
			frappe.set_user("Administrator")
			frappe.db.set_single_value("Student Portal Settings", setting, 0)
			frappe.set_user(STUDENT_USER)
			with self.assertRaises(frappe.PermissionError, msg=setting):
				fn()

	def test_schedule_and_timetable_shape(self):
		frappe.set_user(STUDENT_USER)
		tt = api.get_exam_timetable()
		self.assertEqual(set(tt), {"plans", "upcoming_count", "next_exam", "term"})
		es = api.get_exam_schedule()
		self.assertEqual(set(es), {"plans", "upcoming_count", "next_date", "next_course", "term"})


class TestResults(ExamsTestCase):
	def test_only_published_results(self):
		frappe.set_user(STUDENT_USER)
		out = api.get_results()
		plans = [r["exam_plan"] for r in out["results"]]
		self.assertIn(PLAN, plans)
		self.assertNotIn(UNPUBLISHED_PLAN, plans)
		r = next(r for r in out["results"] if r["exam_plan"] == PLAN)
		c = r["courses"][0]
		self.assertEqual(c["course"], COURSE)
		self.assertEqual(c["display_grade"], "Ab")
		self.assertEqual(c["overall_status"], "Fail")  # no schema: the old heuristic (AB fails)
		self.assertTrue(c["improvement_available"])
		self.assertEqual(c["improvement_state"], "open")
		self.assertEqual(r["fail_count"], 1)

	def test_improvement_switch_hides_the_button(self):
		frappe.db.set_single_value("Student Portal Settings", "enable_improvement_exam_menu", 0)
		frappe.set_user(STUDENT_USER)
		out = api.get_results()
		self.assertFalse(out["improvement"]["enabled"])
		self.assertFalse(next(r for r in out["results"] if r["exam_plan"] == PLAN)["courses"][0]["improvement_available"])

	def test_effective_marks_shown(self):
		# regression (audit academic S5): moderated > revalued > entered, None when nothing entered
		self.assertEqual(results._effective({"marks": 5, "revaluation_marks": 6, "moderated_marks": 7}), 7)
		self.assertEqual(results._effective({"marks": 5, "revaluation_marks": 6}), 6)
		self.assertEqual(results._effective({"marks": 5}), 5)
		self.assertEqual(results._effective({"marks": 0}), 0)
		self.assertIsNone(results._effective(None))

	def test_improvement_state(self):
		# regression: a Pending (free / counter) registration counts as registered, and a student who
		# holds a seat never sees "Seats full"
		reg = lambda status: frappe._dict(payment_status=status)  # noqa: E731
		self.assertEqual(results.improvement_state(None, 100, False), "open")
		self.assertEqual(results.improvement_state(None, 100, True), "full")
		self.assertEqual(results.improvement_state(reg("Pending"), 0, True), "registered")
		self.assertEqual(results.improvement_state(reg("Pending"), 100, True), "counter")
		self.assertEqual(results.improvement_state(reg("Paid"), 100, True), "paid")
		self.assertEqual(results.improvement_state(reg("Payment Failed"), 100, False), "retry")
		self.assertEqual(results.improvement_state(reg("Payment Initiated"), 100, False), "open")


class TestReExam(ExamsTestCase):
	def test_failed_course_listed_with_registration_state(self):
		frappe.set_user(STUDENT_USER)
		rows = [c for c in api.get_re_exam()["courses"] if c["exam_plan"] == PLAN]
		self.assertEqual(len(rows), 1)
		self.assertFalse(rows[0]["is_registered"])
		self.assertTrue(rows[0]["has_setting"])
		# regression (audit fees_exams S3): a paid registration shows as paid, with its receipt name
		frappe.set_user("Administrator")
		reg = _insert({"doctype": "Re Exam Registration", "student": self.student, "exam_plan": PLAN, "course": COURSE,
					   "status": "Registered", "payment_status": "Paid", "re_exam_fee": 500})
		frappe.set_user(STUDENT_USER)
		row = next(c for c in api.get_re_exam()["courses"] if c["exam_plan"] == PLAN)
		self.assertTrue(row["is_paid"])
		self.assertEqual(row["registration_name"], reg)
		self.assertEqual(row["re_exam_fee"], 500)

	def test_registration_for_a_course_never_taken_refused(self):
		# regression (audit fees_exams S1): the endpoints accepted any course with a setting
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			sp_api.initiate_re_exam_registration(PLAN, OTHER_COURSE)
		with self.assertRaises(frappe.PermissionError):
			pay_api.register_re_exam_for_cash(PLAN, OTHER_COURSE)
		with self.assertRaises(frappe.PermissionError):
			sp_api.initiate_improvement_exam_registration(PLAN, OTHER_COURSE)
		self.assertFalse(frappe.db.exists("Re Exam Registration", {"exam_plan": PLAN, "course": OTHER_COURSE}))

	def test_gate_rules(self):
		guard = exam_registration.assert_can_register
		guard(self.student, PLAN, COURSE, exam_registration.RE_EXAM)  # failed, window open: allowed
		guard(self.student, PLAN, COURSE, exam_registration.IMPROVEMENT)

		# not open yet
		frappe.db.set_value("Re Exam Course Setting", {"exam_plan": PLAN, "course": COURSE}, "deadline_from", add_days(today(), 2))
		with self.assertRaisesRegex(frappe.ValidationError, "opens on"):
			guard(self.student, PLAN, COURSE, exam_registration.RE_EXAM)
		frappe.db.set_value("Re Exam Course Setting", {"exam_plan": PLAN, "course": COURSE}, "deadline_from", today())

		# counter payment switched off
		frappe.db.set_single_value("Student Portal Settings", "enable_counter_payment_re_exam", 0)
		with self.assertRaisesRegex(frappe.ValidationError, "counter"):
			guard(self.student, PLAN, COURSE, exam_registration.RE_EXAM, counter=True)
		frappe.db.set_single_value("Student Portal Settings", "enable_counter_payment_re_exam", 1)

		# blocked by the examination office (the free endpoint skipped this)
		_insert({"doctype": "Re Exam Student Override", "exam_plan": PLAN, "course": COURSE, "student": self.student, "is_allowed": 0})
		with self.assertRaisesRegex(frappe.ValidationError, "not allowed"):
			guard(self.student, PLAN, COURSE, exam_registration.RE_EXAM)
		frappe.db.delete("Re Exam Student Override", {"exam_plan": PLAN})

		# page switched off
		frappe.db.set_single_value("Student Portal Settings", "enable_improvement_exam_menu", 0)
		with self.assertRaises(frappe.PermissionError):
			guard(self.student, PLAN, COURSE, exam_registration.IMPROVEMENT)

	def test_passed_course_refused(self):
		frappe.db.set_value("Student Course Marks", {"exam_plan": PLAN, "student": self.student}, "grade", "A")
		# with no failed grades in a schema any grade counts (old rule); give the course a schema
		schema = frappe.db.get_value("Grading Schema Component", {"failed": 1}, "parent")
		if not schema:
			self.skipTest("needs a Grading Schema with a failed grade")
		_insert({"doctype": "Course Schema Assignment", "exam_plan": PLAN, "course": COURSE, "grade_schema": schema})
		try:
			with self.assertRaises(frappe.PermissionError):
				exam_registration.assert_can_register(self.student, PLAN, COURSE, exam_registration.RE_EXAM)
		finally:
			frappe.db.delete("Course Schema Assignment", {"exam_plan": PLAN, "course": COURSE})


class TestGradeAppeal(ExamsTestCase):
	def test_eligible_only_published(self):
		frappe.db.set_value("Student Course Marks", {"exam_plan": PLAN, "student": self.student}, "grade", "C")
		frappe.set_user(STUDENT_USER)
		out = api.get_grade_appeals()
		plans = {r["exam_plan"] for r in out["eligible"]}
		self.assertIn(PLAN, plans)
		self.assertNotIn(UNPUBLISHED_PLAN, plans)
		self.assertEqual([t["value"] for t in out["appeal_types"]], ["Re-evaluation", "Marks Correction", "Grade Change"])

	def test_submit_and_validation(self):
		frappe.db.set_value("Student Course Marks", {"exam_plan": PLAN, "student": self.student}, "grade", "C")
		frappe.set_user(STUDENT_USER)
		with self.assertRaisesRegex(frappe.ValidationError, "20 characters"):
			api.submit_grade_appeal(PLAN, COURSE, "Grade Change", "too short")
		with self.assertRaisesRegex(frappe.ValidationError, "valid appeal type"):
			api.submit_grade_appeal(PLAN, COURSE, "Anything", "x" * 30)
		with self.assertRaisesRegex(frappe.ValidationError, "published"):
			api.submit_grade_appeal(UNPUBLISHED_PLAN, UNPUBLISHED_COURSE, "Grade Change", "x" * 30)
		res = api.submit_grade_appeal(PLAN, COURSE, "Grade Change", "The grade does not match my marks at all.")
		doc = frappe.get_doc("Grade Appeal", res["name"])
		self.assertEqual((doc.student, doc.status, doc.current_grade), (self.student, "Submitted", "C"))
		with self.assertRaisesRegex(frappe.ValidationError, "already exists"):
			api.submit_grade_appeal(PLAN, COURSE, "Grade Change", "The grade does not match my marks at all.")

	def test_rest_insert_cannot_skip_the_rules(self):
		# regression (audit services, Grade Appeal S): a student's direct insert copied unpublished
		# grades and could be created already Resolved
		frappe.set_user(STUDENT_USER)
		base = {"doctype": "Grade Appeal", "student": self.student, "appeal_type": "Grade Change",
				"reason": "The grade does not match my marks at all."}
		with self.assertRaisesRegex(frappe.ValidationError, "published"):
			frappe.get_doc({**base, "exam_plan": UNPUBLISHED_PLAN, "course": UNPUBLISHED_COURSE}).insert()
		frappe.set_user("Administrator")
		frappe.db.set_value("Student Course Marks", {"exam_plan": PLAN, "student": self.student}, "grade", "C")
		frappe.set_user(STUDENT_USER)
		doc = frappe.get_doc({**base, "exam_plan": PLAN, "course": COURSE, "status": "Resolved", "resolution": "Done by me", "current_grade": "A+"}).insert()
		self.assertEqual((doc.status, doc.resolution, doc.current_grade, doc.resolved_by), ("Submitted", None, "C", None))
