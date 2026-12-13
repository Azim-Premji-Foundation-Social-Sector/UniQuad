"""Verifier lists moved from CLAT Admission Settings (per programme) to each round: copy the settings
lists into every round of that programme whose own list is still empty. Safe to run twice."""

import frappe

ROUND = "CLAT Admission Round"
# settings field (BA LLB, LLM) -> round field
MOVES = {
	("verifiers_ug", "verifiers_pg"): "interview_verifier_team",
	("document_verifiers_ug", "document_verifiers_pg"): "document_verifier_team",
	("correction_reviewers_ug", "correction_reviewers_pg"): "correction_reviewer_team",
}


def execute():
	if not frappe.db.table_exists(ROUND) or not frappe.db.has_column(ROUND, "programme_level"):
		return
	frappe.reload_doc("admission", "doctype", "clat_admission_round")
	frappe.reload_doc("admission", "doctype", "clat_admission_settings")
	lists = {}
	for (ug, pg), target in MOVES.items():
		for level, field in (("UG", ug), ("PG", pg)):
			lists[(target, level)] = frappe.get_all(
				"CLAT Verifier",
				filters={"parenttype": "CLAT Admission Settings", "parentfield": field},
				pluck="user",
				order_by="idx asc",
			)
	for r in frappe.get_all(ROUND, fields=["name", "programme_level"]):
		level = "PG" if r.programme_level == "PG" else "UG"
		for target in MOVES.values():
			users = [u for u in lists[(target, level)] if u]
			if not users or frappe.db.exists(
				"CLAT Verifier", {"parenttype": ROUND, "parent": r.name, "parentfield": target}
			):
				continue
			for i, user in enumerate(dict.fromkeys(users), start=1):
				frappe.get_doc(
					{
						"doctype": "CLAT Verifier",
						"parenttype": ROUND,
						"parent": r.name,
						"parentfield": target,
						"user": user,
						"idx": i,
					}
				).db_insert()
