"""Student Portal app, Academics area: Courses, Attendance, Enrollment, Leave Requests.

bench --site <site> run-tests --module slcm.tests.student_portal.test_academics
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from slcm.api import student_portal_academics as api
from slcm.tests.student_portal.test_shell import _student, _user

STUDENT_USER = "sp-acad-student@example.com"
OTHER_STUDENT_USER = "sp-acad-other@example.com"
NOBODY_USER = "sp-acad-nobody@example.com"
SETTINGS = "Student Portal Settings"
SAVED_KEYS = (
	"menu_courses",
	"menu_attendance",
	"menu_enrollment",
	"att_good_threshold",
	"att_warn_threshold",
)


def _summary(student, class_name, pct, class_hours=10.0, minimum=None):
	"""An Attendance Summary straight into the table (its controller recalculates from sessions)."""
	doc = frappe.get_doc(
		{
			"doctype": "Attendance Summary",
			"student": student,
			"class_name": class_name,
			"attendance_percentage": pct,
			"total_class_hours": class_hours,
			"total_classes": 1 if class_hours else 0,
			"attended_classes": class_hours * pct / 100,
			"minimum_required_percentage": minimum,
			"eligible_for_exam": 1 if pct >= 75 else 0,
		}
	)
	doc.name = frappe.generate_hash(length=12)
	doc.db_insert()
	return doc.name


class TestStudentPortalAcademics(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(STUDENT_USER, ["slcm_Student"])
		_user(OTHER_STUDENT_USER, ["slcm_Student"])
		_user(NOBODY_USER, ["slcm_Student"])
		self.student = _student(STUDENT_USER)
		if not self.student:
			self.skipTest("needs at least one Student Master to copy")
		self.other = _student(OTHER_STUDENT_USER)
		self._saved = {k: frappe.db.get_single_value(SETTINGS, k) for k in SAVED_KEYS}
		for k in ("menu_courses", "menu_attendance", "menu_enrollment"):
			frappe.db.set_single_value(SETTINGS, k, 1)
		frappe.db.set_single_value(SETTINGS, "att_good_threshold", 75)
		frappe.db.set_single_value(SETTINGS, "att_warn_threshold", 60)
		frappe.db.delete("Attendance Summary", {"student": ["in", [self.student, self.other]]})
		frappe.db.delete("Student Leave Applications", {"student": ["in", [self.student, self.other]]})
		frappe.clear_cache(doctype=SETTINGS)

	def tearDown(self):
		frappe.set_user("Administrator")
		for k, v in self._saved.items():
			if v is not None:
				frappe.db.set_single_value(SETTINGS, k, v)
		frappe.clear_cache(doctype=SETTINGS)

	# ── access ──────────────────────────────────────────────────────────────
	def test_guest_refused(self):
		frappe.set_user("Guest")
		for fn in (api.get_courses, api.get_attendance, api.get_enrollment, api.get_leave_requests):
			with self.assertRaises(frappe.AuthenticationError):
				fn()

	def test_user_without_student_record_refused(self):
		frappe.set_user(NOBODY_USER)
		with self.assertRaises(frappe.PermissionError):
			api.get_attendance()
		with self.assertRaises(frappe.PermissionError):
			api.submit_leave_request(from_date=today(), to_date=today(), reason="x")

	def test_switched_off_page_refused(self):
		frappe.db.set_single_value(SETTINGS, "menu_attendance", 0)
		frappe.clear_cache(doctype=SETTINGS)
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			api.get_attendance()
		with self.assertRaises(frappe.PermissionError):
			api.get_attendance_month("2026-01")
		# Other pages stay on; leave requests have no switch
		api.get_courses()
		api.get_leave_requests()

	def test_writes_are_post_only(self):
		from frappe import allowed_http_methods_for_whitelisted_func as allowed

		self.assertEqual(list(allowed[api.submit_leave_request]), ["POST"])
		for fn in (
			api.get_courses,
			api.get_attendance,
			api.get_attendance_month,
			api.get_enrollment,
			api.get_leave_requests,
		):
			self.assertEqual([m for m in allowed[fn] if m != "QUERY"], ["GET"])

	# ── builders ────────────────────────────────────────────────────────────
	def test_courses_shape(self):
		frappe.set_user(STUDENT_USER)
		d = api.get_courses()
		self.assertEqual(set(d), {"sections"})
		for s in d["sections"]:
			self.assertTrue(
				{"key", "term_label", "academic_year", "courses", "course_count", "total_credits"} <= set(s)
			)
			for c in s["courses"]:
				self.assertTrue(
					{"course_name", "course_code", "credits", "next_class", "upcoming_classes"} <= set(c)
				)

	def test_attendance_shape_and_threshold(self):
		_summary(self.student, None, 78.0)
		_summary(self.student, None, 50.0)
		_summary(self.other, None, 10.0)  # another student's: never shown
		frappe.db.set_single_value(SETTINGS, "att_good_threshold", 80)
		frappe.clear_cache(doctype=SETTINGS)
		frappe.set_user(STUDENT_USER)
		d = api.get_attendance()
		self.assertTrue({"thresholds", "stats", "courses", "oh", "cp", "calendar"} <= set(d))
		self.assertEqual(d["stats"]["total"], 2)
		# Regression: the old page counted "< 75" under a "Below 80%" label (78% was missed)
		self.assertEqual(d["stats"]["below"], 2)
		self.assertEqual(d["thresholds"]["good"], 80)
		self.assertEqual(d["calendar"]["month"], today()[:7])
		for c in d["courses"]:
			self.assertEqual(c["minimum"], 80)  # no minimum on the summary → the good threshold

	def test_no_classes_held_is_not_critical(self):
		"""Regression: a course with no classes held showed as 0% Critical, Not eligible, and
		counted as below the threshold."""
		_summary(self.student, None, 0.0, class_hours=0)
		frappe.set_user(STUDENT_USER)
		d = api.get_attendance()
		self.assertIsNone(d["courses"][0]["pct"])
		self.assertIsNone(d["courses"][0]["eligible_for_exam"])
		self.assertEqual(d["stats"]["below"], 0)
		self.assertIsNone(d["stats"]["avg"])

	def test_attendance_with_class_linked(self):
		"""Regression: a summary linked to a class 500'd with "Unknown column 'faculty'"
		(Classes.faculty is a Table MultiSelect, not a column)."""
		class_name = frappe.db.get_value("Class Faculty", {"parenttype": "Classes", "parentfield": "faculty"}, "parent")
		if not class_name:
			self.skipTest("needs a Classes record with a faculty")
		_summary(self.student, class_name, 80.0)
		frappe.set_user(STUDENT_USER)
		d = api.get_attendance()
		self.assertEqual(len(d["courses"]), 1)
		self.assertNotEqual(d["courses"][0]["faculty"], "—")

	def test_attendance_month_validated(self):
		frappe.set_user(STUDENT_USER)
		self.assertEqual(api.get_attendance_month("2025-02")["month"], "2025-02")
		for bad in ("2025-13", "abc", "1800-01"):
			with self.assertRaises(frappe.ValidationError):
				api.get_attendance_month(bad)

	def test_enrollment_shape(self):
		frappe.set_user(STUDENT_USER)
		d = api.get_enrollment()
		self.assertEqual(set(d), {"active", "courses", "dropped", "credits", "history"})
		self.assertEqual(set(d["credits"]), {"total", "core", "elective", "other"})

	# ── leave requests ──────────────────────────────────────────────────────
	def test_leave_submit_and_list(self):
		frappe.set_user(STUDENT_USER)
		res = api.submit_leave_request(
			from_date=add_days(today(), 3), to_date=add_days(today(), 5), reason="  Family event "
		)
		self.assertEqual(res["days"], 3)
		doc = frappe.get_doc("Student Leave Applications", res["name"])
		self.assertEqual(doc.student, self.student)
		self.assertEqual(doc.status, "Pending")
		self.assertEqual(doc.reason, "Family event")
		d = api.get_leave_requests()
		self.assertEqual(d["counts"]["total"], 1)
		self.assertEqual(d["counts"]["Pending"], 1)
		self.assertEqual(d["requests"][0]["name"], res["name"])
		# Another student sees none of it
		frappe.set_user(OTHER_STUDENT_USER)
		self.assertEqual(api.get_leave_requests()["counts"]["total"], 0)

	def test_leave_validation(self):
		frappe.set_user(STUDENT_USER)
		t = today()
		cases = [
			dict(from_date="", to_date=t, reason="x"),
			dict(from_date=t, to_date="", reason="x"),
			dict(from_date="not-a-date", to_date=t, reason="x"),
			dict(from_date=add_days(t, 2), to_date=t, reason="x"),
			dict(from_date=t, to_date=t, reason="   "),
			dict(from_date=t, to_date=t, reason="x" * 2001),
		]
		for kw in cases:
			with self.assertRaises(frappe.ValidationError, msg=str(kw)[:80]):
				api.submit_leave_request(**kw)
		self.assertEqual(frappe.db.count("Student Leave Applications", {"student": self.student}), 0)

	def test_leave_overlap_refused(self):
		frappe.set_user(STUDENT_USER)
		api.submit_leave_request(from_date=add_days(today(), 1), to_date=add_days(today(), 4), reason="Trip")
		with self.assertRaises(frappe.ValidationError):
			api.submit_leave_request(
				from_date=add_days(today(), 4), to_date=add_days(today(), 6), reason="Again"
			)
		# Non-overlapping is fine
		api.submit_leave_request(from_date=add_days(today(), 5), to_date=add_days(today(), 6), reason="Later")

	def test_student_cannot_create_approved_leave(self):
		"""Regression (audit S12): a student creating a request through REST with status Approved
		got it stored Approved, stamped reviewed by themselves, with an approval announcement."""
		frappe.set_user(STUDENT_USER)
		doc = frappe.get_doc(
			{
				"doctype": "Student Leave Applications",
				"student": self.student,
				"from_date": today(),
				"to_date": today(),
				"reason": "self approve",
				"status": "Approved",
				"admin_remarks": "ok by me",
			}
		).insert()
		doc.reload()
		self.assertEqual(doc.status, "Pending")
		self.assertFalse(doc.reviewed_by)
		self.assertFalse(doc.admin_remarks)

	def test_staff_can_still_record_approved_leave(self):
		frappe.set_user("Administrator")
		doc = frappe.get_doc(
			{
				"doctype": "Student Leave Applications",
				"student": self.student,
				"from_date": today(),
				"to_date": today(),
				"reason": "recorded by office",
				"status": "Approved",
			}
		).insert()
		self.assertEqual(doc.status, "Approved")

	# ── old attendance endpoints (slcm.api.student_portal) ──────────────────
	def test_office_hours_self_registration_refused(self):
		"""Regression (audit S2): any student could mark themselves Present for any OH session."""
		from slcm.api.student_portal import register_office_hours_attendance

		frappe.set_user(STUDENT_USER)
		before = frappe.db.count("Student Attendance", {"student": self.student})
		with self.assertRaises(frappe.PermissionError):
			register_office_hours_attendance("anything")
		self.assertEqual(frappe.db.count("Student Attendance", {"student": self.student}), before)

	def test_condonation_only_for_own_class(self):
		"""Regression: condonation could be filed against any class."""
		from slcm.api.student_portal import submit_condonation_application

		foreign = frappe.db.get_value("Classes", {}, "name")
		if not foreign:
			self.skipTest("needs a Classes record")
		frappe.set_user(STUDENT_USER)
		with self.assertRaises(frappe.PermissionError):
			submit_condonation_application(
				class_name=foreign, number_of_sessions=1, number_of_hours=1, condonation_reason="Medical"
			)


class TestCoursesUpcomingSessions(IntegrationTestCase):
	"""courses._upcoming_schedules: future entries + weekly series expanded, cancelled / swapped
	and already-started sessions left out, sorted by real time (the old page compared "9:00:00"
	with "10:30:00" as text, so a 9 AM session sorted after 10:30 and stayed "upcoming" after it
	started)."""

	def _tt(self, class_name, day, start, end="23:59:00", **extra):
		doc = frappe.get_doc(
			{
				"doctype": "Time Table",
				"class_name": class_name,
				"schedule_date": day,
				"from_time": start,
				"to_time": end,
				**extra,
			}
		)
		doc.name = frappe.generate_hash(length=12)
		doc.db_insert()
		return doc.name

	def test_upcoming(self):
		from slcm.student_portal import courses

		cls = "SP-ACAD-TEST-CLASS"
		frappe.db.delete("Time Table", {"class_name": cls})
		d1, d2, d3 = add_days(today(), 1), add_days(today(), 2), add_days(today(), 3)
		self._tt(cls, d1, "10:30:00")
		self._tt(cls, d1, "9:00:00")
		self._tt(cls, d2, "9:00:00", is_cancelled=1)
		self._tt(cls, d3, "9:00:00", session_status="Swapped")
		self._tt(cls, add_days(today(), -1), "00:00:01")  # yesterday: not shown
		self._tt(cls, today(), "00:00:01")  # earlier today: not shown
		# A weekly series that started last week at 8 AM, three days from now's weekday
		self._tt(cls, add_days(today(), -4), "08:00:00", repeat_frequency="Weekly")

		rows = courses._upcoming_schedules([frappe._dict(class_name=cls, course="")])[("class", cls)]
		got = [(str(frappe.utils.getdate(r.schedule_date)), courses._hms(r.from_time)) for r in rows]
		self.assertEqual(got[0], (str(frappe.utils.getdate(add_days(today(), 1))), "09:00:00"))
		self.assertEqual(got[1], (str(frappe.utils.getdate(add_days(today(), 1))), "10:30:00"))
		self.assertIn((str(frappe.utils.getdate(d3)), "08:00:00"), got)  # series expanded
		self.assertNotIn((str(frappe.utils.getdate(d2)), "09:00:00"), got)  # cancelled
		self.assertNotIn((str(frappe.utils.getdate(d3)), "09:00:00"), got)  # swapped
		self.assertTrue(all(g[0] > today() for g in got))
		self.assertEqual(got, sorted(got))
