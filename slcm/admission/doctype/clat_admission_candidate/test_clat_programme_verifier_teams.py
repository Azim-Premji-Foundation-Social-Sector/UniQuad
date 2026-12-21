# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Verifier teams on the CLAT Programme: every round of the programme uses them unless the round lists
its own people of that kind (round list, else programme list, else any user)."""

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.clat import PROGRAMME, ROUND, check_verifier, resolve_team, verifier_team
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	CANDIDATE,
	IGNORE_TEST_RECORD_DEPENDENCIES,  # read by the test runner
	_user,
	make_candidate,
	make_round,
	set_team,
)

VERIFIER = "CLAT Document Verifier"
REVIEWER = "CLAT Correction Reviewer"
TEAMS = ("interview_verifier_team", "document_verifier_team", "correction_reviewer_team")


def set_programme_team(programme, field, users):
	doc = frappe.get_doc(PROGRAMME, programme)
	doc.set(field, [{"user": u} for u in users])
	doc.save()


class TestCLATProgrammeVerifierTeams(IntegrationTestCase):
	def setUp(self):
		self.round = make_round(round_title=f"_Test CLAT {self._testMethodName}")
		self.programme = self.round.clat_programme
		# the programme is shared with the other tests of this class (rolled back only per class)
		for field in TEAMS:
			frappe.db.delete(
				"CLAT Verifier", {"parenttype": PROGRAMME, "parent": self.programme, "parentfield": field}
			)
		self.a = _user("clat-team-a@example.com", VERIFIER)
		self.b = _user("clat-team-b@example.com", VERIFIER)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_round_without_a_list_uses_the_programme_team(self):
		from slcm.admission.clat.verifiers import auto_assign, get_verifier_board

		set_programme_team(self.programme, "document_verifier_team", [self.a])
		self.assertEqual(resolve_team(self.round.name, "document"), ([self.a], "programme"))
		self.assertEqual(resolve_team(self.round.name, "interview"), ([], ""))

		check_verifier(self.round.name, self.a, "document")
		with self.assertRaises(frappe.ValidationError):
			check_verifier(self.round.name, self.b, "document")
		cand = make_candidate(self.round.name, "900000901", rank=1)
		doc = frappe.get_doc(CANDIDATE, cand.name)
		doc.document_verifier = self.b
		with self.assertRaises(frappe.ValidationError):
			doc.save()

		frappe.db.set_value(CANDIDATE, cand.name, "status", "Form Submitted")
		self.assertEqual(auto_assign(self.round.name, kind="document")["assigned"], 1)
		self.assertEqual(frappe.db.get_value(CANDIDATE, cand.name, "document_verifier"), self.a)
		board = get_verifier_board(self.round.name)
		self.assertEqual(board["team_source"], {"interview": "", "document": "programme", "review": ""})
		self.assertEqual([v["user"] for v in board["document_verifiers"]], [self.a])

	def test_round_list_replaces_the_programme_list_of_that_kind_only(self):
		set_programme_team(self.programme, "interview_verifier_team", [self.a])
		set_programme_team(self.programme, "document_verifier_team", [self.a])
		set_team(self.round, "interview_verifier_team", [self.b])

		self.assertEqual(resolve_team(self.round.name, "interview"), ([self.b], "round"))
		self.assertEqual(verifier_team(self.round.name, "document"), [self.a])  # still the programme's
		check_verifier(self.round.name, self.b, "interview")
		with self.assertRaises(frappe.ValidationError):
			check_verifier(self.round.name, self.a, "interview")
		# another round of the same programme is not affected
		other = make_round(round_title=f"_Test CLAT {self._testMethodName} other")
		self.assertEqual(resolve_team(other.name, "interview"), ([self.a], "programme"))

	def test_interview_slot_verifier_must_be_in_the_team_in_force(self):
		set_programme_team(self.programme, "interview_verifier_team", [self.a])
		self.round.reload()
		self.round.interview_slots[0].verifier = self.a
		self.round.save()  # in the programme team
		self.round.reload()
		self.round.interview_slots[0].verifier = self.b
		with self.assertRaises(frappe.ValidationError):
			self.round.save()

	def test_no_list_anywhere_means_any_user(self):
		self.assertEqual(resolve_team(self.round.name, "interview"), ([], ""))
		check_verifier(self.round.name, self.b, "interview")

	def test_programme_correction_reviewers_get_the_role_and_decide(self):
		from slcm.admission.clat.permissions import can_review_corrections, correction_reviewers

		reviewer = _user("clat-team-reviewer@example.com")
		if REVIEWER in frappe.get_roles(reviewer):
			frappe.get_doc("User", reviewer).remove_roles(REVIEWER)
		outsider = _user("clat-team-other-reviewer@example.com", REVIEWER)
		set_programme_team(self.programme, "correction_reviewer_team", [reviewer])

		self.assertIn(REVIEWER, frappe.get_roles(reviewer))  # given on the programme's save
		self.assertEqual(correction_reviewers(self.round.name), [reviewer])
		self.assertTrue(can_review_corrections(reviewer, self.round.name))
		self.assertFalse(can_review_corrections(outsider, self.round.name))

	def test_programme_team_needs_programme_write(self):
		frappe.set_user(self.a)  # a verifier reads programmes but cannot change their teams
		doc = frappe.get_doc(PROGRAMME, self.programme)
		doc.set("interview_verifier_team", [{"user": self.a}])
		with self.assertRaises(frappe.PermissionError):
			doc.save()


class TestCLATProgrammeVerifierTeamsPatch(IntegrationTestCase):
	def test_patch_moves_round_lists_to_the_programme(self):
		from slcm.patches.v2_0 import clat_programme_verifier_teams

		a = _user("clat-team-a@example.com", VERIFIER)
		b = _user("clat-team-b@example.com", VERIFIER)
		c = _user("clat-team-c@example.com", VERIFIER)
		older = make_round(round_title="_Test CLAT patch older")
		latest = make_round(round_title="_Test CLAT patch latest")
		empty = make_round(round_title="_Test CLAT patch empty")  # no list: follows the programme after
		programme = latest.clat_programme
		for field in TEAMS:
			frappe.db.delete(
				"CLAT Verifier", {"parenttype": PROGRAMME, "parent": programme, "parentfield": field}
			)
		# every other round of the programme without a list, so "latest with a list" is ours
		for r in frappe.get_all(ROUND, filters={"clat_programme": programme}, pluck="name"):
			frappe.db.delete("CLAT Verifier", {"parenttype": ROUND, "parent": r})
		set_team(older, "interview_verifier_team", [c])  # its own people: kept
		set_team(latest, "interview_verifier_team", [a, b])  # the newest list: moves up

		clat_programme_verifier_teams.execute()
		clat_programme_verifier_teams.execute()  # second run changes nothing

		self.assertEqual(resolve_team(latest.name, "interview"), ([a, b], "programme"))
		self.assertEqual(resolve_team(older.name, "interview"), ([c], "round"))
		self.assertEqual(resolve_team(empty.name, "interview"), ([a, b], "programme"))
		self.assertEqual(resolve_team(latest.name, "document"), ([], ""))
