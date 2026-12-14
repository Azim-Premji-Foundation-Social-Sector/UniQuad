"""Helpdesk for the CLAT candidate portal: team "CLAT Admission Team", ticket type "CLAT Admission"
with its Types of Issue, Raised By label "CLAT Candidate" and the HD Ticket field clat_candidate.
Idempotent; does nothing on a site without the Helpdesk app. Agents are added on the HD Team form."""

from slcm.admission.clat.helpdesk import setup


def execute():
	setup()
