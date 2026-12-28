# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT allotment fields (round, admit card, rank, categories, PwD, Karnataka) are permission level 2:
read only for CLAT Document Verifier and CLAT Correction Reviewer, editable by the office roles.
Role Permissions Manager can change who edits them (spec/admission/clat_admission.md).

bench --site slcm.local run-tests --module slcm.tests.test_clat_allotment_permlevel
"""

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.clat.office import get_record_meta
from slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate import (
	_user,
	cleanup_test_data,
	make_candidate,
	make_round,
)
from slcm.patches.v2_0 import clat_allotment_permlevel

CANDIDATE = "CLAT Admission Candidate"
FIELDS = (
	"admission_round",
	"admit_card_number",
	"application_number",
	"clat_rank",
	"category",
	"allotted_category",
	"horizontal_category",
	"is_pwd",
	"is_karnataka_student",
)
READ_ONLY_ROLES = ("CLAT Document Verifier", "CLAT Correction Reviewer")
VERIFIER = "clat-permlevel-verifier@example.com"
REVIEWER = "clat-permlevel-reviewer@example.com"
ADMIN = "clat-permlevel-admin@example.com"


def _std_perm(role, level):
	return next(
		(p for p in frappe.get_meta(CANDIDATE).permissions if p.role == role and (p.permlevel or 0) == level),
		None,
	)


class TestCLATAllotmentPermlevel(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.get_value("Programme", {}, "name"):
			raise cls.skipTest(cls, "needs at least one Programme")
		_user(VERIFIER, "CLAT Document Verifier")
		_user(REVIEWER, "CLAT Correction Reviewer")
		_user(ADMIN, "CLAT Admin")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		cleanup_test_data()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		self.round = make_round(round_title=f"_Test CLAT {self._testMethodName}")
		self.cand = make_candidate(
			self.round.name, admit="900000771", rank=40, category="OBC", allotted_category="OBC"
		)
		self.cand.db_set("verifier", VERIFIER)  # assigned: a verifier sees and edits only their candidates

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_fields_and_rules_in_the_doctype(self):
		meta = frappe.get_meta(CANDIDATE)
		for f in FIELDS:
			self.assertEqual(meta.get_field(f).permlevel, 2, f)
		for role in READ_ONLY_ROLES:
			rule = _std_perm(role, 2)
			self.assertTrue(rule and rule.read, role)
			self.assertFalse(rule.write, role)
		# every other role that edits candidates keeps editing the allotment
		for p in meta.permissions:
			if (p.permlevel or 0) == 0 and p.write and p.role not in READ_ONLY_ROLES:
				rule = _std_perm(p.role, 2)
				self.assertTrue(rule and rule.write, p.role)

	def test_verifier_cannot_change_allotment_but_can_edit_the_rest(self):
		frappe.set_user(VERIFIER)
		doc = frappe.get_doc(CANDIDATE, self.cand.name)
		doc.clat_rank = 9999
		doc.category = "General"
		doc.candidate_name = "Renamed By Verifier"
		doc.save()
		frappe.set_user("Administrator")
		saved = frappe.db.get_value(
			CANDIDATE, self.cand.name, ["clat_rank", "category", "candidate_name"], as_dict=True
		)
		self.assertEqual((saved.clat_rank, saved.category), (40, "OBC"))  # level 2: kept as it was
		self.assertEqual(saved.candidate_name, "Renamed By Verifier")  # level 0: still editable

	def test_clat_admin_can_change_allotment(self):
		frappe.set_user(ADMIN)
		doc = frappe.get_doc(CANDIDATE, self.cand.name)
		doc.clat_rank = 41
		doc.category = "General"
		doc.save()
		frappe.set_user("Administrator")
		self.assertEqual(
			frappe.db.get_value(CANDIDATE, self.cand.name, ["clat_rank", "category"]), (41, "General")
		)

	def test_office_app_shows_allotment_read_only_to_verifiers(self):
		def read_only(user):
			frappe.set_user(user)
			fields = {
				f["fieldname"]: f for f in get_record_meta("candidates")["fields"] if f.get("fieldname")
			}
			return {f: bool(fields[f].get("read_only")) for f in FIELDS}

		for user in (VERIFIER, REVIEWER):
			self.assertTrue(all(read_only(user).values()), user)
		self.assertFalse(any(read_only(ADMIN).values()))

	def test_patch_adds_level_2_rules_on_a_site_with_custom_permissions(self):
		if frappe.db.exists("Custom DocPerm", {"parent": CANDIDATE}):
			self.skipTest("this site already customised CLAT Admission Candidate permissions")
		from frappe.permissions import setup_custom_perms

		try:
			setup_custom_perms(CANDIDATE)  # what Role Permissions Manager does on the first change
			# a site customised before this change: no level-2 rules, except one it set itself
			frappe.db.delete("Custom DocPerm", {"parent": CANDIDATE, "permlevel": 2, "role": ["!=", "AAD"]})
			frappe.db.set_value(
				"Custom DocPerm", {"parent": CANDIDATE, "permlevel": 2, "role": "AAD"}, "write", 0
			)
			clat_allotment_permlevel.execute()
			clat_allotment_permlevel.execute()  # idempotent

			rules = frappe.get_all(
				"Custom DocPerm",
				filters={"parent": CANDIDATE, "permlevel": 2},
				fields=["role", "read", "write"],
			)
			by_role = {r.role: r for r in rules}
			self.assertEqual(len(rules), len(by_role))  # one rule per role, even after two runs
			for role in READ_ONLY_ROLES:
				self.assertEqual((by_role[role].read, by_role[role].write), (1, 0), role)
			self.assertEqual((by_role["CLAT Admin"].read, by_role["CLAT Admin"].write), (1, 1))
			self.assertEqual(by_role["AAD"].write, 0)  # the site's own level-2 rule is left alone
		finally:
			frappe.db.delete("Custom DocPerm", {"parent": CANDIDATE})
			frappe.clear_cache(doctype=CANDIDATE)
