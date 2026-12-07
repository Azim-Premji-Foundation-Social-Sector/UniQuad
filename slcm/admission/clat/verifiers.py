# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Verifier assignment: who verifies which CLAT candidate.

A candidate's verifiers are the Interview Verifiers rows (the first is the Lead Verifier). They
must be in the verifier team of the candidate's programme (CLAT Admission Settings). Every
assignment is also a Frappe assignment (ToDo), so the verifier is notified and sees it under
"Assigned to me"; a verifier who only has AAD Staff sees just these candidates (permissions.py).
"""

import frappe
from frappe import _
from frappe.utils import cint

from slcm.admission.clat import (
	CANDIDATE,
	ROUND,
	check_verifier,
	parse_verifiers,
	verifier_options,
	verifier_team,
)

# candidates who still need their documents verified
TO_VERIFY = ("Form Submitted", "Interview Scheduled", "Returned for Correction")


def current_verifiers(doc) -> list[str]:
	users = [r.user for r in doc.get("interview_verifiers") or [] if r.user]
	if not users and doc.get("verifier"):
		users = [doc.verifier]
	return users


def sync_todos(doc, before: list[str]):
	"""Open a Frappe assignment for each new verifier, close it for each one removed."""
	from frappe.desk.form import assign_to

	after = current_verifiers(doc)
	for user in [u for u in after if u not in before]:
		try:
			assign_to._add(
				{
					"assign_to": [user],
					"doctype": CANDIDATE,
					"name": doc.name,
					"description": _("Verify the documents of {0} (CLAT Admit Card {1})").format(
						doc.candidate_name, doc.admit_card_number
					),
				},
				ignore_permissions=True,  # system action: the office assigned the verifier
			)
		except Exception:
			frappe.clear_last_message()  # e.g. already assigned
	for user in [u for u in before if u not in after]:
		try:
			assign_to._remove(CANDIDATE, doc.name, user, ignore_permissions=True)
		except Exception:
			frappe.clear_last_message()


def _office_only():
	"""Verifiers (AAD Staff only) record verification but do not (re)assign candidates."""
	from slcm.admission.clat.permissions import is_verifier_scoped

	if is_verifier_scoped():
		frappe.throw(_("Only the Admissions Office assigns verifiers."), frappe.PermissionError)


def set_verifiers(doc, users: list[str]):
	"""Replace a candidate's verifiers (first = lead) and keep the assignments (ToDos) in line."""
	users = parse_verifiers(users)
	check_verifier(doc.programme_level, users)
	before = current_verifiers(doc)
	doc.set("interview_verifiers", [{"user": u} for u in users])
	doc.verifier = users[0] if users else None
	doc.save_as_system()
	sync_todos(doc, before)


@frappe.whitelist(methods=["POST"])
def assign_verifiers(candidates: str | list, verifiers: str | list, mode: str = "replace"):
	"""Office: give one or more candidates their verifier(s). mode: replace | add."""
	_office_only()
	if mode not in ("replace", "add"):
		frappe.throw(_("Invalid mode."))
	names = parse_verifiers(candidates)  # same parsing: list / JSON / comma-separated
	users = parse_verifiers(verifiers)
	if not names or len(names) > 500:
		frappe.throw(_("Select 1 to 500 candidates."))
	if not users and mode == "add":
		frappe.throw(_("Select at least one verifier."))
	done, failed = 0, []
	for name in names:
		frappe.db.savepoint("clat_assign")
		try:
			doc = frappe.get_doc(CANDIDATE, name)
			doc.check_permission("write")
			new = (
				users
				if mode == "replace"
				else current_verifiers(doc) + [u for u in users if u not in current_verifiers(doc)]
			)
			set_verifiers(doc, new)
			done += 1
		except Exception as e:
			frappe.db.rollback(save_point="clat_assign")
			frappe.clear_last_message()
			failed.append({"name": name, "error": frappe.utils.strip_html(str(e))[:300]})
	return {"done": done, "failed": failed}


@frappe.whitelist(methods=["POST"])
def auto_assign(round_name: str):
	"""Give every candidate of the round who is waiting for verification and has no verifier one
	verifier: rank order, each to the team member with the fewest candidates still to verify."""
	_office_only()
	round_doc = frappe.get_doc(ROUND, round_name)
	round_doc.check_permission("write")
	frappe.has_permission(CANDIDATE, "write", throw=True)
	team = verifier_team(round_doc.programme_level)
	if not team:
		frappe.throw(
			_("No verifier team for {0}. Add it in CLAT Admission Settings → Verifier teams.").format(
				"LLM" if round_doc.programme_level == "PG" else "BA LLB"
			)
		)
	board = _rows(round_name)
	load = {u: 0 for u in team}
	waiting = []
	for c in board:
		if c.status not in TO_VERIFY:
			continue
		if c.users:
			for u in c.users:
				if u in load:
					load[u] += 1
		else:
			waiting.append(c.name)
	assigned = {}
	for name in waiting:
		user = min(team, key=lambda u: (load[u], team.index(u)))
		doc = frappe.get_doc(CANDIDATE, name)
		set_verifiers(doc, [user])
		load[user] += 1
		assigned[user] = assigned.get(user, 0) + 1
	return {"assigned": len(waiting), "by_verifier": assigned}


def _rows(round_name) -> list:
	"""The round's candidates (as the user may see them) with their verifiers."""
	rows = frappe.get_list(
		CANDIDATE,
		filters={"admission_round": round_name, "status": ["not in", ["Withdrawn", "Cancelled", "Rejected"]]},
		fields=["name", "candidate_name", "clat_rank", "status", "document_verification_status", "verifier"],
		order_by="clat_rank asc, creation asc",
		limit_page_length=0,
	)
	users = {}
	for r in frappe.get_all(
		"CLAT Verifier",
		filters={
			"parenttype": CANDIDATE,
			"parentfield": "interview_verifiers",
			"parent": ["in", [r.name for r in rows] or [""]],
		},
		fields=["parent", "user"],
		order_by="idx asc",
	):
		users.setdefault(r.parent, []).append(r.user)
	for r in rows:
		r.users = users.get(r.name) or ([r.verifier] if r.verifier else [])
	return rows


@frappe.whitelist(methods=["GET"])
def get_verifier_board(round_name: str):
	"""Round → Verifiers tab: the team with their workload, and who still needs a verifier."""
	from slcm.admission.clat.permissions import is_verifier_scoped

	frappe.get_doc(ROUND, round_name).check_permission("read")
	level = frappe.db.get_value(ROUND, round_name, "programme_level")
	rows = _rows(round_name)
	team = verifier_options(level)
	stats = {
		o["value"]: {"user": o["value"], "label": o["label"], "assigned": 0, "to_verify": 0, "verified": 0}
		for o in team
	}
	for c in rows:
		for u in c.users:
			s = stats.setdefault(
				u,
				{"user": u, "label": f"{u} (not in the team)", "assigned": 0, "to_verify": 0, "verified": 0},
			)
			s["assigned"] += 1
			if c.status in TO_VERIFY:
				s["to_verify"] += 1
			elif c.document_verification_status == "Verified":
				s["verified"] += 1
	waiting = [c for c in rows if c.status in TO_VERIFY and not c.users]
	return {
		"programme": "LLM" if level == "PG" else "BA LLB",
		"verifiers": list(stats.values()),
		"waiting": [
			{"name": c.name, "candidate_name": c.candidate_name, "clat_rank": c.clat_rank, "status": c.status}
			for c in waiting
		],
		"can_assign": cint(
			frappe.has_permission(CANDIDATE, "write")
			and frappe.has_permission(ROUND, "write")
			and not is_verifier_scoped()
		),
	}
