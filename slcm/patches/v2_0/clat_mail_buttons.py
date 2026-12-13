# Copyright (c) 2026, TFSS and contributors
"""CLAT mails: the personal-link / payment / Teams links become NLS maroon buttons in the saved
Email Templates. Only the exact original link markup is replaced, so office edits are kept."""


def execute():
	from slcm.admission.clat.defaults import upgrade_links_to_buttons

	upgrade_links_to_buttons()
