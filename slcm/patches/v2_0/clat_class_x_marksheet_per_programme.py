# Copyright (c) 2026, TFSS and contributors
"""CLAT Class X Marksheet per programme (2026-12-22).

The Class X Marksheet guidance "DigiLocker copy accepted for counselling." is for BA LLB admission and
is not shown to LL.M. candidates. As for the Class XII Marksheet (clat_class_xii_marksheet_per_programme),
the one row for both programmes becomes a BA LLB row (same guidance) and an LL.M. row without guidance
right after it, and LL.M. candidates' Class X Marksheet rows lose the guidance.

Only a row still on the default guidance is split (an admin's own wording is left as it is). Safe to
run again (no "Both" row is left after the first run) and on sites with no CLAT data.
"""

from slcm.patches.v2_0.clat_class_xii_marksheet_per_programme import split

DOC = "Class X Marksheet"
OLD = "DigiLocker copy accepted for counselling."


def execute():
	split(DOC, OLD)
