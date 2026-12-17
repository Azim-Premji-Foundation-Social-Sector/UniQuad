"""Sample Question Papers in the NLSAT applicant portal.

- A registered user who has not started an application: no sidebar entry; the page sends them
  to Applications.
- An applicant (any Applicant record, Draft included): the papers of the programmes they
  applied for only.
- An admin: every published paper of the active cycle, to preview them.

Run: bench --site <site> run-tests --module slcm.tests.test_sample_question_papers
"""

import unittest

import frappe
from frappe.tests import IntegrationTestCase

from slcm.admission.utils.nlsat_portal import DOMESTIC
from slcm.admission.utils.sample_question_papers import SampleQuestionPapers
from slcm.www.admission._sidebar import _can_view_sample_questions

NO_APP = "zz-sq-noapp@example.com"
APPLIED = "zz-sq-applied@example.com"
PAPER = "<p>Sample paper for the test programme</p>"


class TestSampleQuestionPapers(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		# IntegrationTestCase rolls back once, after the class: the data is made once here
		super().setUpClass()
		programmes = frappe.get_all("Programme", filters={"program_status": ["!=", "Inactive"]}, pluck="name", limit=2)
		if len(programmes) < 2:
			raise unittest.SkipTest("Needs two active Programmes")
		cls.applied_programme, cls.other_programme = programmes
		for name in programmes:
			frappe.db.set_value(
				"Programme", name, {"publish_domestic_question_paper": 1, "domestic_question_paper": PAPER}
			)
		for email in (NO_APP, APPLIED):
			if not frappe.db.exists("User", email):
				user = frappe.get_doc(
					{"doctype": "User", "email": email, "first_name": "SQ", "send_welcome_email": 0, "user_type": "Website User"}
				)
				user.append("roles", {"role": "Applicant"})
				user.insert(ignore_permissions=True)
		# A Draft application: only the link to the programme matters here
		applicant = frappe.new_doc("Applicant")
		applicant.update({"email": APPLIED, "program": cls.applied_programme, "candidate_name": "SQ Applied"})
		applicant.flags.ignore_mandatory = True
		applicant.flags.ignore_links = True
		applicant.flags.ignore_validate = True
		applicant.db_insert()

	def papers(self, user):
		return SampleQuestionPapers(user, DOMESTIC)

	def test_registered_without_application_sees_nothing(self):
		papers = self.papers(NO_APP)
		self.assertFalse(papers.can_view())
		self.assertFalse(_can_view_sample_questions(NO_APP))
		self.assertEqual(papers.get().papers, [])

	def test_applicant_sees_only_applied_programme(self):
		papers = self.papers(APPLIED)
		self.assertTrue(papers.can_view())
		result = papers.get()
		self.assertTrue(result.for_applied)
		self.assertEqual([p.name for p in result.papers], [self.applied_programme])

	def test_admin_previews_cycle_papers(self):
		papers = self.papers("Administrator")
		self.assertTrue(papers.can_view())
		self.assertFalse(papers.get().for_applied)

	def test_page_redirects_without_application(self):
		from slcm.www.nlsat import sample_questions

		config = frappe.get_single("Applicant Portal Config")
		config.db_set("enable_sample_question_paper_sidebar_menu", 1)
		frappe.clear_document_cache("Applicant Portal Config", "Applicant Portal Config")
		frappe.set_user(NO_APP)
		try:
			with self.assertRaises(frappe.Redirect):
				sample_questions.get_context(frappe._dict())
			self.assertEqual(frappe.local.flags.redirect_location, "/nlsat/dashboard?panel=applications")
		finally:
			frappe.set_user("Administrator")
