"""/nlsat/sample-questions — sample question papers published on each Programme for the
applicant's portal (Domestic / International). See sample_question_papers.py."""

import frappe

from slcm.admission.utils.portal import get_config_portal_type
from slcm.admission.utils.portal_pages import prepare_sidebar_page
from slcm.admission.utils.sample_question_papers import SampleQuestionPapers

no_cache = 1


def get_context(context):
	prepare_sidebar_page(context, "sample_questions", "/nlsat/sample-questions")
	papers = SampleQuestionPapers(frappe.session.user, get_config_portal_type())
	if not papers.can_view():
		# No application yet: the sidebar hides the page; an old link goes to Applications
		frappe.local.flags.redirect_location = "/nlsat/dashboard?panel=applications"
		raise frappe.Redirect
	result = papers.get()
	context.title = "Sample Questions"
	context.page_subtitle = (
		"Sample question papers for the programmes you have applied for."
		if result.for_applied
		else "Sample question papers of every programme open in the current admission cycle."
	)
	context.papers = result.papers
	context.for_applied = result.for_applied
	return context
