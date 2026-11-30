# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""
Exam Planner Access (Examination Settings): each person sees only the exam
plans whose team lists them. Everything is created inside the test and rolled
back afterwards.

Run:
    bench --site slcm.local run-tests --module slcm.slcm.tests.test_exam_plan_access
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from slcm.slcm.utils import exam_plan_access as access

PREFIX = "_EPA Test"


def _user(email, roles):
	if frappe.db.exists("User", email):
		return email
	frappe.get_doc({
		"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0,
		"user_type": "System User", "roles": [{"role": r} for r in roles],
	}).insert(ignore_permissions=True)
	return email


class TestExamPlanAccess(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# nothing may reach the site: every write stays in the test transaction
		cls._no_commit = patch.object(frappe.db, "commit", lambda *args, **kwargs: None)
		cls._no_commit.start()

	@classmethod
	def tearDownClass(cls):
		cls._no_commit.stop()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("epa_test")
		access.clear_cache()
		self.alice = _user("epa.alice@example.com", ["Academics User"])
		self.bob = _user("epa.bob@example.com", ["Academics User"])
		self.boss = _user("epa.boss@example.com", ["Academics User", "Accounts User"])
		s = frappe.get_single("Examination Settings")
		s.restrict_exam_plans_to_team = 1
		s.exam_plan_team_editors = "Plan team"
		s.set("exam_plan_admin_roles", [])
		s.save(ignore_permissions=True)
		frappe.set_user(self.alice)
		self.plan = frappe.get_doc({"doctype": "Exam Plan", "exam_name": f"{PREFIX} Alice plan"}).insert()
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.form_dict = frappe._dict()
		frappe.db.rollback(save_point="epa_test")
		frappe.clear_cache(doctype="Examination Settings")
		frappe.local.request = None
		access.clear_cache()

	def _settings(self, **values):
		frappe.set_user("Administrator")
		s = frappe.get_single("Examination Settings")
		s.update(values)
		s.save(ignore_permissions=True)
		access.clear_cache()

	def test_creator_is_in_the_team(self):
		self.assertEqual([r.user for r in self.plan.team], [self.alice])

	def test_others_do_not_see_the_plan(self):
		frappe.set_user(self.bob)
		self.assertNotIn(self.plan.name, frappe.get_list("Exam Plan", pluck="name"))
		self.assertFalse(frappe.has_permission("Exam Plan", "read", self.plan.name))
		self.assertRaises(frappe.PermissionError, access.check_plan_access, self.plan.name)
		self.assertRaises(frappe.PermissionError, frappe.get_doc("Exam Plan", self.plan.name).check_permission, "read")

	def test_member_sees_the_plan(self):
		frappe.set_user(self.alice)
		self.assertIn(self.plan.name, frappe.get_list("Exam Plan", pluck="name"))
		self.assertTrue(frappe.has_permission("Exam Plan", "write", self.plan.name))
		access.check_plan_access(self.plan.name)   # no error

	def test_plan_admin_role_and_system_manager_see_every_plan(self):
		frappe.set_user(self.boss)
		self.assertFalse(access.can_access_plan(self.plan.name))
		self._settings(exam_plan_admin_roles=[{"role": "Accounts User"}])
		frappe.set_user(self.boss)
		self.assertTrue(access.can_access_plan(self.plan.name))
		self.assertIn(self.plan.name, frappe.get_list("Exam Plan", pluck="name"))
		frappe.set_user("Administrator")
		self.assertTrue(access.can_access_plan(self.plan.name))

	def test_restriction_off_shows_every_plan(self):
		self._settings(restrict_exam_plans_to_team=0)
		frappe.set_user(self.bob)
		self.assertTrue(access.can_access_plan(self.plan.name))
		self.assertIsNone(access.allowed_plan_names())

	def test_scope_plan_filters(self):
		frappe.set_user(self.bob)
		self.assertEqual(access.scope_plan_filters({"status": "Active"})["name"][0], "in")
		self.assertNotIn(self.plan.name, frappe.get_all("Exam Plan", filters=access.scope_plan_filters(), pluck="name"))
		frappe.set_user(self.alice)
		self.assertIn(self.plan.name, frappe.get_all("Exam Plan", filters=access.scope_plan_filters(), pluck="name"))

	def test_api_calls_naming_a_plan_are_checked(self):
		from slcm.slcm.page.examination_result.examination_result import _check_access
		from slcm.slcm.page.term_result.term_result import get_term_stats

		frappe.set_user(self.bob)
		frappe.local.form_dict = frappe._dict(exam_plan=self.plan.name)
		self.assertRaises(frappe.PermissionError, _check_access)
		self.assertRaises(frappe.PermissionError, get_term_stats, self.plan.name)
		frappe.set_user(self.alice)
		_check_access()   # no error

	def test_member_adds_a_colleague(self):
		from slcm.slcm.page.examination_planner.examination_planner import save_team

		frappe.set_user(self.alice)
		frappe.local.form_dict = frappe._dict(exam_plan=self.plan.name)
		team = save_team(self.plan.name, [{"user": self.alice}, {"user": self.bob}, {"user": self.bob}])
		self.assertEqual([r["user"] for r in team], [self.alice, self.bob])
		frappe.set_user(self.bob)
		self.assertTrue(access.can_access_plan(self.plan.name))

	def test_only_admins_change_teams_when_set(self):
		from slcm.slcm.page.examination_planner.examination_planner import save_team

		self._settings(exam_plan_team_editors="Plan admins only")
		frappe.set_user(self.alice)
		frappe.local.form_dict = frappe._dict(exam_plan=self.plan.name)
		self.assertRaises(frappe.PermissionError, save_team, self.plan.name, [{"user": self.alice}, {"user": self.bob}])
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.append("team", {"user": self.bob})
		doc.flags.team_only = True
		self.assertRaises(frappe.PermissionError, doc.save)   # the desk form is guarded too
		frappe.set_user("Administrator")
		self.assertEqual(len(save_team(self.plan.name, [{"user": self.alice}, {"user": self.bob}])), 2)

	def test_inactive_or_website_users_cannot_join(self):
		website = "epa.web@example.com"
		if not frappe.db.exists("User", website):
			frappe.get_doc({"doctype": "User", "email": website, "first_name": "Web", "user_type": "Website User",
			                "send_welcome_email": 0}).insert(ignore_permissions=True)
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.append("team", {"user": website})
		doc.flags.team_only = True
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_member_disabled_later_does_not_block_saving(self):
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.append("team", {"user": self.bob})
		doc.flags.team_only = True
		doc.save()
		frappe.db.set_value("User", self.bob, "enabled", 0)
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.flags.team_only = True
		doc.save()   # no error
		self.assertIn(self.bob, [r.user for r in doc.team])

	def test_workspace_for_a_member_only(self):
		from slcm.slcm.page.examination_planner.examination_planner import get_workspace

		frappe.set_user(self.alice)
		frappe.local.form_dict = frappe._dict(exam_plan=self.plan.name)
		ws = get_workspace(self.plan.name)
		self.assertEqual(ws["courses"], [])   # no term, so no courses
		self.assertEqual([t["user"] for t in ws["team"]], [self.alice])
		self.assertTrue(ws["access"]["member"])
		frappe.set_user(self.bob)
		self.assertRaises(frappe.PermissionError, get_workspace, self.plan.name)

	def test_patch_adds_the_owner_once(self):
		from slcm.patches.v2_0.exam_plan_team_from_owner import execute

		frappe.db.delete("Exam Plan Member", {"parent": self.plan.name})
		execute()
		execute()
		self.assertEqual(
			frappe.get_all("Exam Plan Member", filters={"parent": self.plan.name}, pluck="user"), [self.alice]
		)

	# ── Read only / programmes (team rows) and the request gate ──────────────

	def _programmes(self):
		for name in (f"{PREFIX} LLB", f"{PREFIX} LLM"):
			if not frappe.db.exists("Programme", name):
				frappe.get_doc({"doctype": "Programme", "program_name": name, "program_code": name,
				                "level_of_study": "Undergraduate", "program_status": "Active"}).db_insert()
		return f"{PREFIX} LLB", f"{PREFIX} LLM"

	def _team(self, *rows):
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.set("team", [dict(r) for r in rows])
		doc.flags.team_only = True
		doc.save()
		access.clear_cache()

	def _gate(self, user, method, **form):
		"""Run the before_request gate for an API call."""
		from types import SimpleNamespace

		frappe.set_user(user)
		access.clear_cache()
		frappe.local.request = SimpleNamespace(path=f"/api/method/{method}")
		frappe.local.form_dict = frappe._dict(form)
		try:
			access.gate()
			return True
		except frappe.PermissionError:
			return False
		finally:
			frappe.clear_messages()

	PLANNER = "slcm.slcm.page.examination_planner.examination_planner."
	RESULT = "slcm.slcm.page.examination_result.examination_result."

	def test_read_only_member_reads_but_cannot_change(self):
		self._team({"user": self.alice}, {"user": self.bob, "access": "Read only"})
		plan = self.plan.name
		self.assertTrue(self._gate(self.bob, self.PLANNER + "get_timetable", exam_plan=plan))
		self.assertTrue(self._gate(self.bob, self.RESULT + "export_marks_excel", exam_plan=plan, course="C1"))
		self.assertFalse(self._gate(self.bob, self.PLANNER + "save_timetable", exam_plan=plan, rows="[]"))
		self.assertFalse(self._gate(self.bob, self.RESULT + "save_marks", exam_plan=plan, course="C1"))
		self.assertTrue(self._gate(self.alice, self.RESULT + "save_marks", exam_plan=plan, course="C1"))
		frappe.set_user(self.bob)
		access.clear_cache()
		self.assertTrue(frappe.has_permission("Exam Plan", "read", plan))
		self.assertFalse(frappe.has_permission("Exam Plan", "write", plan))

	def test_programme_member_works_only_on_their_courses(self):
		llb, llm = self._programmes()
		self._team({"user": self.alice}, {"user": self.bob, "programmes": llb})
		plan = self.plan.name
		courses = {llb: {"LLB-1", "LLB-2"}, llm: {"LLM-1"}}
		with patch.object(access, "programme_courses", lambda p, progs: set().union(*(courses[x] for x in progs))):
			self.assertTrue(self._gate(self.bob, self.RESULT + "save_marks", exam_plan=plan, course="LLB-1"))
			self.assertFalse(self._gate(self.bob, self.RESULT + "save_marks", exam_plan=plan, course="LLM-1"))
			self.assertTrue(self._gate(self.bob, self.PLANNER + "save_mapping", exam_plan=plan,
			                           assignments='[{"course": "LLB-2"}]'))
			self.assertFalse(self._gate(self.bob, self.PLANNER + "save_mapping", exam_plan=plan,
			                            assignments='[{"course": "LLB-2"}, {"course": "LLM-1"}]'))
			self.assertFalse(self._gate(self.bob, self.PLANNER + "unmap", exam_plan=plan, courses='["LLM-1"]'))
			# whole-plan actions need every programme
			self.assertFalse(self._gate(self.bob, self.PLANNER + "set_status_all", exam_plan=plan, status="Locked"))
			self.assertFalse(self._gate(self.bob, self.PLANNER + "save_timetable", exam_plan=plan, rows='[{"course": "LLB-1"}]'))
			self.assertFalse(self._gate(self.bob, "slcm.slcm.page.publish_result.publish_result.get_publish_students", exam_plan=plan))
			# the planner's lists are allowed (and filtered in the method)
			self.assertTrue(self._gate(self.bob, self.PLANNER + "get_workspace", exam_plan=plan))
			frappe.set_user(self.bob)
			access.clear_cache()
			self.assertEqual(access.course_scope(plan), {"LLB-1", "LLB-2"})
			self.assertFalse(frappe.has_permission("Exam Plan", "write", plan))
			self.assertTrue(frappe.has_permission("Exam Plan", "read", plan))

	def test_gate_covers_methods_without_their_own_check(self):
		# publish_result.get_publish_students never called _check_access before the gate
		method = "slcm.slcm.page.publish_result.publish_result.get_publish_students"
		self.assertFalse(self._gate(self.bob, method, exam_plan=self.plan.name))
		self.assertTrue(self._gate(self.alice, method, exam_plan=self.plan.name))
		# calls that name no plan (lookups, shared setup) are left to their own checks
		self.assertTrue(self._gate(self.bob, self.RESULT + "get_exam_plans"))
		# other apps' methods are not touched
		self.assertTrue(self._gate(self.bob, "frappe.client.get_list", exam_plan=self.plan.name))

	def test_only_full_members_change_the_team(self):
		from slcm.slcm.page.examination_planner.examination_planner import save_team

		llb, _llm = self._programmes()
		carol = _user("epa.carol@example.com", ["Academics User"])
		self._team({"user": self.alice}, {"user": self.bob, "access": "Read only"}, {"user": carol, "programmes": llb})
		for who in (self.bob, carol):
			frappe.set_user(who)
			access.clear_cache()
			frappe.local.form_dict = frappe._dict(exam_plan=self.plan.name)
			self.assertRaises(frappe.PermissionError, save_team, self.plan.name,
			                  [{"user": self.alice}, {"user": who}])   # e.g. widening their own access
		frappe.set_user(self.alice)
		access.clear_cache()
		team = save_team(self.plan.name, [{"user": self.alice}, {"user": carol, "access": "Read only", "programmes": [llb]}])
		self.assertEqual(team[1], {"user": carol, "full_name": team[1]["full_name"], "access": "Read only", "programmes": [llb]})

	def test_only_team_editors_search_users(self):
		from slcm.slcm.page.examination_planner.examination_planner import search_users

		self._team({"user": self.alice}, {"user": self.bob, "access": "Read only"})
		frappe.set_user(self.alice)
		access.clear_cache()
		frappe.local.form_dict = frappe._dict(exam_plan=self.plan.name)
		found = [u.name for u in search_users(self.plan.name, "epa.bob")]
		self.assertEqual(found, [self.bob])
		frappe.set_user(self.bob)
		access.clear_cache()
		self.assertRaises(frappe.PermissionError, search_users, self.plan.name, "epa")

	def test_planner_lists_run_for_every_access_level(self):
		"""get_mapping / get_timetable / get_students / get_marks_progress / get_workspace
		for a full, a read-only and a programme-limited member (no errors, limited lists)."""
		from slcm.slcm.page.examination_planner import examination_planner as planner

		llb, _llm = self._programmes()
		carol = _user("epa.carol@example.com", ["Academics User"])
		self._team({"user": self.alice}, {"user": self.bob, "access": "Read only"}, {"user": carol, "programmes": llb})
		for who in (self.alice, self.bob, carol):
			frappe.set_user(who)
			access.clear_cache()
			frappe.local.form_dict = frappe._dict(exam_plan=self.plan.name)
			for fn in (planner.get_mapping, planner.get_timetable, planner.get_students, planner.get_marks_progress, planner.get_workspace):
				fn(self.plan.name)
		frappe.set_user(carol)
		access.clear_cache()
		ws = planner.get_workspace(self.plan.name)
		self.assertEqual((ws["access"]["write"], ws["access"]["all_programmes"], ws["access"]["programmes"]), (True, False, [llb]))
		self.assertFalse(ws["access"]["can_edit_team"])

	def test_team_change_log(self):
		"""Each Save team shows who was added, changed or removed; other saves don't show."""
		from slcm.slcm.page.examination_planner.examination_planner import get_team_log, save_team

		llb, _llm = self._programmes()
		carol = _user("epa.carol@example.com", ["Academics User"])
		frappe.set_user(self.alice)
		access.clear_cache()
		save_team(self.plan.name, [{"user": self.alice}, {"user": self.bob, "access": "Read only"}])
		save_team(self.plan.name, [{"user": self.alice}, {"user": self.bob, "programmes": [llb]}])
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.exam_name = f"{PREFIX} Alice plan renamed"   # not a team change
		doc.flags.team_only = True
		doc.save(ignore_version=False)
		save_team(self.plan.name, [{"user": self.alice}, {"user": carol, "programmes": [llb]}])

		log = get_team_log(self.plan.name)
		lines = [[(c["kind"], c["user"]) for c in e["changes"]] for e in log["entries"]]
		self.assertEqual(lines, [
			[("added", carol), ("removed", self.bob)],
			[("changed", self.bob)],
			[("added", self.bob)],
		])
		changed = log["entries"][1]["changes"][0]
		self.assertEqual((changed["old_access"], changed["access"], changed["old_programmes"], changed["programmes"]),
		                 ("Read only", "Read & write", [], [llb]))
		self.assertEqual(log["entries"][0]["by"], self.alice)
		self.assertFalse(log["has_more"])
		self.assertEqual(log["created"]["by"], self.alice)
		# paging: the oldest page carries the plan's creation
		first = get_team_log(self.plan.name, start=0, page_length=2)
		self.assertTrue(first["has_more"])
		self.assertIsNone(first["created"])
		self.assertEqual(len(get_team_log(self.plan.name, start=2, page_length=2)["entries"]), 1)
		# every member may read it, also one limited to some programmes; others may not
		self.assertTrue(self._gate(carol, self.PLANNER + "get_team_log", exam_plan=self.plan.name))
		self.assertFalse(self._gate(self.bob, self.PLANNER + "get_team_log", exam_plan=self.plan.name))
		frappe.set_user(self.bob)
		access.clear_cache()
		self.assertRaises(frappe.PermissionError, get_team_log, self.plan.name)

	def test_team_rows_are_validated(self):
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.append("team", {"user": self.bob, "programmes": "No Such Programme"})
		doc.flags.team_only = True
		self.assertRaises(frappe.ValidationError, doc.save)
		doc = frappe.get_doc("Exam Plan", self.plan.name)
		doc.append("team", {"user": self.bob, "access": "Owner"})
		doc.flags.team_only = True
		self.assertRaises(frappe.ValidationError, doc.save)


class TestCourseStatus(IntegrationTestCase):
	"""examination_planner._course_state: a course's status and next step from its records."""

	def state(self, *, schemas=True, exam=True, students=10, entered=0, submitted=0, locked=0, access=True,
	          deadline=None, published_all=False, all_locked=False, results_made=False):
		from slcm.slcm.page.examination_planner.examination_planner import _course_state

		c = {
			"evaluation_schema": "ES" if schemas else "", "grade_schema": "GS" if schemas else "",
			"exam": {"complete": True} if exam else None,
			"marks": {"students": students, "entered": entered, "submitted": submitted, "locked": locked},
			"access": frappe._dict(edit_deadline=deadline) if access else None,
		}
		status, nxt = _course_state(c, published_all, all_locked, results_made)
		return status, nxt["kind"], nxt["go"]

	def test_setup_and_mapped(self):
		self.assertEqual(self.state(schemas=False), ("Setup", "action", "plan"))
		self.assertEqual(self.state(exam=False, access=False), ("Mapped", "action", "timetable"))

	def test_scheduled(self):
		self.assertEqual(self.state(students=0, access=False), ("Scheduled", "action", "students"))
		self.assertEqual(self.state(access=False), ("Scheduled", "action", "students"))

	def test_marking(self):
		self.assertEqual(self.state(entered=4), ("Marking", "wait", "course"))
		self.assertEqual(self.state(entered=4, deadline="2000-01-01 00:00:00"), ("Marking", "action", "course"))
		self.assertEqual(self.state(entered=10), ("Marking", "ready", "course"))
		# marks decide once marking started, even with no timetable line
		self.assertEqual(self.state(exam=False, entered=4), ("Marking", "wait", "course"))

	def test_submitted_locked_published(self):
		self.assertEqual(self.state(entered=10, submitted=10), ("Submitted", "ready", "course"))
		self.assertEqual(self.state(entered=10, locked=10), ("Locked", "wait", "results"))
		self.assertEqual(self.state(entered=10, locked=10, all_locked=True), ("Locked", "ready", "results"))
		self.assertEqual(self.state(entered=10, locked=10, all_locked=True, results_made=True), ("Locked", "ready", "results"))
		self.assertEqual(self.state(entered=10, locked=10, published_all=True), ("Published", "done", "results"))
