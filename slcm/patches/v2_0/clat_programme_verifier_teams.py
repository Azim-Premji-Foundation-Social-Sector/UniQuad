"""Verifier teams move up to the CLAT Programme (Programmes → Verifier teams); a round keeps a list only
when that allotment list needs other people.

For each programme and each kind (Interview Verifiers, Document Verifiers, Correction Reviewers):
1. A programme with no list of that kind gets the list of its latest round that has one.
2. Every round of the programme whose list is exactly the programme's (same people, same order) is
   emptied, so it follows the programme from now on: its team in force stays the same. A round with
   its own, different list keeps it. A round that had no list of that kind (any user) now uses the
   programme's list, like every new round.

Rows are written directly (no round save: that re-runs the slot checks on old data). Idempotent, and
does nothing on a site without CLAT data.
"""

import frappe

from slcm.admission.clat import PROGRAMME, ROUND, TEAM_FIELDS, team_list


def execute():
	if not (frappe.db.table_exists(PROGRAMME) and frappe.db.table_exists(ROUND)):
		return
	frappe.reload_doc("admission", "doctype", "clat_programme")
	for programme in frappe.get_all(PROGRAMME, pluck="name"):
		rounds = frappe.get_all(
			ROUND, filters={"clat_programme": programme}, pluck="name", order_by="creation desc"
		)
		for kind, field in TEAM_FIELDS.items():
			team = team_list(PROGRAMME, programme, kind)
			if not team:
				team = next((t for t in (team_list(ROUND, r, kind) for r in rounds) if t), [])
				if not team:
					continue
				_set_rows(PROGRAMME, programme, field, team)
			for r in rounds:
				if team_list(ROUND, r, kind) == team:
					frappe.db.delete(
						"CLAT Verifier", {"parenttype": ROUND, "parent": r, "parentfield": field}
					)


def _set_rows(parenttype: str, parent: str, field: str, users: list[str]):
	for idx, user in enumerate(users, start=1):
		row = frappe.get_doc(
			{
				"doctype": "CLAT Verifier",
				"parenttype": parenttype,
				"parent": parent,
				"parentfield": field,
				"idx": idx,
				"user": user,
			}
		)
		row.db_insert()
