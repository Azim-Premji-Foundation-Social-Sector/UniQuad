"""
Sample question papers shown on /nlsat/sample-questions.

Each Programme publishes its own paper per portal (Admissions tab):
publish_domestic_question_paper / domestic_question_paper for the Domestic portal,
publish_international_question_paper / international_question_paper for the International one.

Only applicants who have started an application (any Applicant record, Draft included) see the
page, with the papers of the programmes they applied for. Admins see the papers of the active
Admission Cycle's programmes that are open for their portal (Admission Open For blank or naming
it, as on the portal landing page), to preview them. A registered user with no application
does not see the page at all.
"""

import frappe

from slcm.admission.utils.nlsat_portal import INTERNATIONAL

ADMIN_ROLES = {"System Manager", "Administrator"}


class SampleQuestionPapers:
	def __init__(self, user, portal_type):
		self.user = user
		self.portal_type = portal_type
		prefix = "international" if portal_type == INTERNATIONAL else "domestic"
		self.publish_field = f"publish_{prefix}_question_paper"
		self.content_field = f"{prefix}_question_paper"

	def can_view(self):
		"""The page (and its sidebar entry) is for applicants with an application, and admins."""
		return self.is_admin() or bool(self.applied_programmes())

	def is_admin(self):
		return self.user == "Administrator" or bool(ADMIN_ROLES & set(frappe.get_roles(self.user)))

	def get(self):
		"""Papers to show, and whether they are the applicant's own programmes."""
		# Admins preview every paper, even if they entered Applicant records themselves
		if self.is_admin():
			return frappe._dict(papers=self.published(self.cycle_programmes()), for_applied=False, applied=[])
		applied = self.applied_programmes()
		return frappe._dict(papers=self.published(applied), for_applied=bool(applied), applied=applied)

	def cycle_programmes(self):
		"""Programmes of the active Admission Cycle open for this portal."""
		cycle = frappe.db.get_value("Admission Cycle", {"status": "Active"}, "name")
		if not cycle:
			return []
		rows = frappe.get_all(
			"Admission Cycle Program",
			filters={"parent": cycle, "parenttype": "Admission Cycle", "is_active": 1},
			fields=["program", "admission_open_for"],
		)
		return [r.program for r in rows if r.program and self._open_for_portal(r.admission_open_for)]

	def _open_for_portal(self, admission_open_for):
		open_for = (admission_open_for or "").strip()
		return not open_for or self.portal_type in open_for

	def applied_programmes(self):
		"""Programmes of the user's applications, newest first, without repeats."""
		rows = frappe.get_all(
			"Applicant",
			or_filters={"owner": self.user, "email": self.user},
			fields=["program"],
			order_by="creation desc",
		)
		return list(dict.fromkeys(r.program for r in rows if r.program))

	def published(self, programmes):
		"""Published papers of `programmes`, by programme name."""
		if not programmes:
			return []
		rows = frappe.get_all(
			"Programme",
			filters={
				"name": ["in", programmes],
				self.publish_field: 1,
				"program_status": ["!=", "Inactive"],
			},
			fields=["name", "program_name", "level_of_study", self.content_field],
			order_by="program_name asc",
		)
		return [self._paper(r) for r in rows if _has_text(r.get(self.content_field))]

	def _paper(self, row):
		return frappe._dict(
			name=row.name,
			title=row.program_name or row.name,
			level=row.level_of_study or "",
			content=row.get(self.content_field),
		)


def _has_text(html):
	"""Text Editor fields keep markup such as <p><br></p> after being cleared."""
	return bool(frappe.utils.strip_html(html or "").strip()) or "<a " in (html or "")
