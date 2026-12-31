# Copyright (c) 2026, TFSS and contributors
"""CLAT: create the "form received" / "corrections received" mail templates and fill their settings
(apply_defaults only fills what is empty, so office edits are kept)."""


def execute():
	from slcm.admission.clat.defaults import apply_defaults

	apply_defaults()
