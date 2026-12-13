# Copyright (c) 2026, TFSS and contributors
"""CLAT interviews (2026-12-08): meetings are created in Zoom by the office and only the link is
pasted; the platform is a setting (CLAT Admission Settings -> Interview Meeting Platform).

- Saved CLAT mail templates: the fixed "Microsoft Teams" / "Teams meeting" wording becomes the
  configured platform (only the exact original phrases are replaced, so office edits are kept).
- Candidates already scheduled get their start / end time from the "HH:MM - HH:MM" time slot.

Safe to run again and on sites with no CLAT data.
"""

import re

import frappe

PLAT = "{{ settings.meeting_platform or 'Zoom' }}"
REPLACE = (
	("along with a Microsoft Teams meeting link", f"along with a {PLAT} meeting link"),
	("your interview on Microsoft Teams is scheduled for", f"your interview on {PLAT} is scheduled for"),
	("Please find below the Teams meeting details:", f"Please find below the {PLAT} meeting details:"),
	(">Join the Teams Meeting<", ">Join the Meeting<"),
	(
		"You are required to join the Teams meeting room at the notified slot",
		"You are required to join the meeting room at the notified slot",
	),
	("the Microsoft Teams meeting details", f"the {PLAT} meeting details"),
)
CANDIDATE = "CLAT Admission Candidate"


def execute():
	if not frappe.db.has_column(CANDIDATE, "interview_start_time"):
		return
	if not frappe.db.get_single_value("CLAT Admission Settings", "meeting_platform"):
		frappe.db.set_single_value("CLAT Admission Settings", "meeting_platform", "Zoom")

	for name in frappe.get_all("Email Template", filters={"name": ["like", "CLAT - %"]}, pluck="name"):
		html = frappe.db.get_value("Email Template", name, "response_html") or ""
		new = html
		for old, repl in REPLACE:
			new = new.replace(old, repl)
		if new != html:
			frappe.db.set_value("Email Template", name, "response_html", new)

	for row in frappe.get_all(
		CANDIDATE,
		filters={"interview_time": ["is", "set"], "interview_start_time": ["is", "not set"]},
		fields=["name", "interview_time"],
	):
		m = re.match(
			r"^\s*(\d{1,2}[:.]\d{2})\s*(?:-|\u2013|to)\s*(\d{1,2}[:.]\d{2})\s*$", row.interview_time or ""
		)
		if m:
			frappe.db.set_value(
				CANDIDATE,
				row.name,
				{
					"interview_start_time": m.group(1).replace(".", ":"),
					"interview_end_time": m.group(2).replace(".", ":"),
				},
				update_modified=False,
			)
