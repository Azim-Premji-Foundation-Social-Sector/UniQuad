# Copyright (c) 2026, TFSS and contributors
"""CLAT mails: the candidate portal now needs a login (admit card + password). Add the
"How to log in" box under the admission form button and a login hint under the other portal
buttons in the saved Email Templates. Only the exact original button markup is matched, so office
edits are kept; safe to run again."""


def execute():
	from slcm.admission.clat.defaults import upgrade_links_to_buttons

	upgrade_links_to_buttons()
