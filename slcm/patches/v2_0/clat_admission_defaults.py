# Copyright (c) 2026, TFSS and contributors
"""CLAT counselling admission: default mail templates, document checklist and settings (fills only what is empty)."""


def execute():
	from slcm.admission.clat.defaults import apply_defaults

	apply_defaults()
