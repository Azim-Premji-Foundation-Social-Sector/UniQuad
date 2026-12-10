# Copyright (c) 2026, TFSS and contributors
"""Lock the Consortium's data on the CLAT candidate portal (2026-12-09).

Gender, date of birth, mobile and alternate mobile from the allotment list are now greyed out on the
portal. New imports record them in `consortium_fields`; this fills it for candidates already in.

A filled field counts as the Consortium's unless the Version log shows the candidate (portal saves
run as Guest) filled it from empty: those stay editable.

Safe to run again (only candidates with no `consortium_fields` yet) and on sites with no CLAT data.
"""

import frappe

from slcm.admission.clat import CANDIDATE, CONSORTIUM_FORM_FIELDS


def execute():
	if not frappe.db.table_exists(CANDIDATE) or not frappe.db.has_column(CANDIDATE, "consortium_fields"):
		return
	rows = frappe.get_all(
		CANDIDATE,
		filters={"consortium_fields": ["is", "not set"]},
		fields=["name", *CONSORTIUM_FORM_FIELDS],
	)
	for row in rows:
		given = {f for f in CONSORTIUM_FORM_FIELDS if row.get(f)}
		if not given:
			continue
		for data in frappe.get_all(
			"Version",
			filters={"ref_doctype": CANDIDATE, "docname": row.name, "owner": "Guest"},
			pluck="data",
		):
			try:
				changed = frappe.parse_json(data or "{}").get("changed") or []
			except Exception:
				continue
			for change in changed:
				if len(change) == 3 and change[0] in given and change[1] in (None, ""):
					given.discard(change[0])  # the candidate filled it in on the portal
		if given:
			frappe.db.set_value(
				CANDIDATE,
				row.name,
				"consortium_fields",
				"\n".join(f for f in CONSORTIUM_FORM_FIELDS if f in given),
				update_modified=False,
			)
