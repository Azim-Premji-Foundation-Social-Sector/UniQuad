"""Each CLAT programme gets its own Helpdesk team ("CLAT BA LLB Team", "CLAT LLM Team"), set as its
Helpdesk Team: portal tickets go to the candidate's programme team instead of the one CLAT Admission
Team. A new team starts with the CLAT Admission Team's agents (so tickets keep being assigned) and
the CLAT Admins (out of its rotation, to see every ticket). Tickets already raised stay where they are.
Idempotent: a programme that already has a team is left alone; nothing without Helpdesk."""

import frappe

from slcm.admission.clat.helpdesk import ensure_programme_team


def execute():
	if not frappe.db.exists("DocType", "HD Team"):
		return
	for programme in frappe.get_all("CLAT Programme", pluck="name"):
		ensure_programme_team(programme)
