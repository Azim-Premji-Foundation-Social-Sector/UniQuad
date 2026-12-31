# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT portal: the first-time login no longer asks for the date of birth (a set-password link is
mailed instead). Reword the login help in the saved CLAT mail templates; exact original text only,
so templates the office has reworded keep their wording. Safe to run twice and on empty sites."""

from slcm.admission.clat.defaults import upgrade_login_text


def execute():
	upgrade_login_text()
