# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""One programme offered through CLAT counselling (BA LLB, LLM, ...): its level, fee structure, its
verifier teams (used by every round of the programme unless a round lists its own), the mails that
differ per programme and their links. Every round belongs to one programme; a new
programme is a new record here, with no code change."""

import json
import re

import frappe
from frappe import _
from frappe.locale import get_number_format
from frappe.model.document import Document
from frappe.utils import cint, flt, get_fullname

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"


class CLATProgramme(Document):
	def validate(self):
		self.short_name = (self.short_name or "").strip()
		self.programme_name = (self.programme_name or "").strip()
		self._validate_fees()

	def _validate_fees(self):
		seen = set()
		for row in self.fee_structure:
			# one row per own category on each allotted seat (an empty seat: an older row, any seat)
			key = (row.fee_category, row.allotted_category or "")
			if key in seen:
				label = (
					_("{0} on a {1} seat").format(row.fee_category, row.allotted_category)
					if row.allotted_category
					else row.fee_category
				)
				frappe.throw(
					_("{0} row {1}: {2} appears twice.").format(
						_(self.meta.get_label("fee_structure")), row.idx, label
					)
				)
			seen.add(key)
			paid_to_clat = flt(row.counselling_registration_fee) + flt(row.confirmation_fee)
			row.net_tuition_fee = max(flt(row.tuition_fee) - paid_to_clat, 0)
			row.total_fee = (
				flt(row.admission_fee)
				+ flt(row.tuition_fee)
				+ flt(row.housing_fee)
				+ flt(row.refundable_deposit)
			)
			row.net_payable = max(row.total_fee - paid_to_clat, 0)

	def after_insert(self):
		# a new programme gets its own Helpdesk team ("CLAT <short name> Team"), as BA LLB and LLM have
		from slcm.admission.clat.helpdesk import ensure_programme_team

		ensure_programme_team(self.name)

	def on_update(self):
		from slcm.admission.clat.permissions import grant_reviewer_role

		grant_reviewer_role([r.user for r in self.get("correction_reviewer_team") or []])
		before = self.get_doc_before_save()
		if before and before.programme_level != self.programme_level:
			# rounds and candidates store the level (filters, document rules): keep them in step
			frappe.enqueue(sync_programme_level, programme=self.name, enqueue_after_commit=True)
		# candidate fees follow the programme's fee structure until they are paid
		# (not in tests: the job would run on the site's worker after the test, outside its rollback, and
		# re-save the site's real candidates; tests call refresh_candidate_fees themselves)
		if before and fee_fingerprint(before) != fee_fingerprint(self) and not frappe.in_test:
			frappe.enqueue(refresh_candidate_fees, programme=self.name, enqueue_after_commit=True)


def fee_fingerprint(doc) -> list:
	return sorted(
		(
			r.fee_category,
			r.allotted_category or "",
			flt(r.admission_fee),
			flt(r.tuition_fee),
			flt(r.housing_fee),
			flt(r.refundable_deposit),
			flt(r.counselling_registration_fee),
			flt(r.confirmation_fee),
		)
		for r in doc.get("fee_structure") or []
	)


def _resave_candidates(filters: dict, savepoint: str, title: str) -> tuple[int, list[str]]:
	"""Re-save the candidates; returns (how many saved, names that failed)."""
	saved, failed = 0, []
	for name in frappe.get_all(CANDIDATE, filters, pluck="name"):
		# one candidate that fails to save (bad data) must not stop the others
		frappe.db.savepoint(savepoint)
		try:
			cand = frappe.get_doc(CANDIDATE, name)
			cand.flags.ignore_permissions = True  # system recalculation triggered by a programme edit
			cand.save()
			saved += 1
		except Exception:
			frappe.db.rollback(save_point=savepoint)
			frappe.log_error(title=f"{title}: {name}")
			failed.append(name)
	return saved, failed


# the recalculation's line in the programme's Fee Structure log (a Comment on the programme)
FEE_REFRESH_NOTE = "Fee Structure change: "


def refresh_candidate_fees(programme: str):
	"""Background job: recompute the fee of unpaid candidates in the programme's open rounds after
	its fee structure changed. Closed rounds keep the fees they had. The outcome goes in the log."""
	rounds = frappe.get_all(ROUND, {"clat_programme": programme, "status": ["!=", "Closed"]}, pluck="name")
	saved, failed = 0, []
	if rounds:
		saved, failed = _resave_candidates(
			{"admission_round": ["in", rounds], "university_fee_status": ["!=", "Paid"]},
			"clat_fee_refresh",
			"CLAT fee refresh failed",
		)
	text = FEE_REFRESH_NOTE + _("fee recalculated for {0} unpaid candidate(s) in open rounds.").format(saved)
	if failed:
		text += " " + _("Not recalculated (see Error Log): {0}.").format(", ".join(failed[:20]))
	if not rounds:
		text = FEE_REFRESH_NOTE + _("no open round, so no candidate fee changed.")
	# system note written by the background job, not by a user action
	frappe.get_doc(
		{
			"doctype": "Comment",
			"comment_type": "Info",
			"reference_doctype": "CLAT Programme",
			"reference_name": programme,
			"content": text,
		}
	).insert(ignore_permissions=True)


# columns of the fee sheet, in its order; the log shows changes to these only (not row order)
FEE_FIELDS = (
	"fee_category",
	"allotted_category",
	"admission_fee",
	"tuition_fee",
	"counselling_registration_fee",
	"confirmation_fee",
	"net_tuition_fee",
	"housing_fee",
	"refundable_deposit",
	"total_fee",
	"net_payable",
)
TEXT_FIELDS = ("fee_category", "allotted_category")
# worked out on save from the others: left out of the log to keep it short
CALCULATED = ("net_tuition_fee", "total_fee", "net_payable")


def _row_key(row: dict) -> tuple:
	return (row.get("fee_category") or "", row.get("allotted_category") or "")


def _row_label(row: dict) -> str:
	cat, seat = _row_key(row)
	return _("{0} on a {1} seat").format(cat, seat) if seat else cat


def _amount(value) -> float:
	"""A Version stores a changed row's amounts as formatted text ("₹ 3,18,200.00", in the number format
	of the user who saved); rows added or removed keep numbers. Both back to a number."""
	if value in (None, ""):
		return 0.0
	if isinstance(value, int | float):
		return flt(value)
	found = re.search(r"-?\d[\d.,' ]*", str(value))
	if not found:
		return 0.0
	text = found.group().strip()
	fmt = get_number_format()  # as fmt_money formatted it
	if fmt.thousands_separator:
		text = text.replace(fmt.thousands_separator, "")
	text = text.replace(" ", "").replace("'", "")
	if fmt.decimal_separator and fmt.decimal_separator != ".":
		text = text.replace(".", "").replace(fmt.decimal_separator, ".")
	try:
		return float(text)
	except ValueError:
		return 0.0


def _fee_value(field: str, value):
	return (value or "") if field in TEXT_FIELDS else _amount(value)


def _change(field: str, old, new) -> dict:
	return {
		"field": field,
		"label": _(frappe.get_meta("CLAT Round Fee").get_label(field)),
		"text": field in TEXT_FIELDS,
		"old": old,
		"new": new,
	}


def _fee_changes(old: dict, new: dict) -> list[dict]:
	out = []
	for f in FEE_FIELDS:
		if f in CALCULATED:
			continue
		a, b = _fee_value(f, old.get(f)), _fee_value(f, new.get(f))
		if a != b:
			out.append(_change(f, a, b))
	return out


def _version_rows(data: dict, labels: dict) -> list[dict]:
	"""The fee structure part of one Version: rows changed, added and removed. A row removed and one
	added for the same category and seat in the same save count as that row changed."""
	rows = []
	for table, idx, name, changed in data.get("row_changed") or []:
		if table != "fee_structure":
			continue
		changes = [
			_change(f, _fee_value(f, a), _fee_value(f, b))
			for f, a, b in changed
			if f in FEE_FIELDS and f not in CALCULATED and _fee_value(f, a) != _fee_value(f, b)
		]
		if changes:
			rows.append(
				{
					"action": "changed",
					"label": labels.get(name) or _("Row {0}").format(idx + 1),
					"changes": changes,
				}
			)
	added = [r for t, r in data.get("added") or [] if t == "fee_structure"]
	removed = [r for t, r in data.get("removed") or [] if t == "fee_structure"]
	by_key = {_row_key(r): r for r in removed}
	for r in added:
		old = by_key.pop(_row_key(r), None)
		if old is not None:
			changes = _fee_changes(old, r)
			if changes:
				rows.append({"action": "changed", "label": _row_label(r), "changes": changes})
		else:
			rows.append({"action": "added", "label": _row_label(r)})
	for r in by_key.values():
		rows.append({"action": "removed", "label": _row_label(r)})
	return rows


@frappe.whitelist(methods=["GET"])
def get_fee_structure_log(programme: str, limit: int = 50) -> list[dict]:
	"""Who changed the programme's Fee Structure, when, and what (old -> new), newest first, with the
	candidate fee recalculations that followed. Read from the programme's Versions (track_changes)."""
	if not isinstance(programme, str) or not programme:
		frappe.throw(_("Programme is required."))
	doc = frappe.get_doc("CLAT Programme", programme)
	doc.check_permission("read")
	limit = min(max(cint(limit), 1), 200)
	# Version and Comment are read here for a programme the user may read (checked above): their own
	# DocType permissions are for admins only, so get_all is used on purpose
	versions = frappe.get_all(
		"Version",
		filters={
			"ref_doctype": "CLAT Programme",
			"docname": programme,
			"data": ["like", '%"fee_structure"%'],
		},
		fields=["owner", "creation", "data"],
		order_by="creation desc",
		limit=limit,
	)
	parsed = []
	labels = {r.name: _row_label(r.as_dict()) for r in doc.fee_structure}
	for v in versions:
		try:
			data = json.loads(v.data or "{}")
		except ValueError:
			continue
		parsed.append((v, data))
		for t, r in (data.get("added") or []) + (data.get("removed") or []):
			if t == "fee_structure" and r.get("name"):
				labels.setdefault(r["name"], _row_label(r))
	entries = []
	for v, data in parsed:
		rows = _version_rows(data, labels)
		if rows:
			entries.append(
				{"kind": "edit", "at": v.creation, "by": get_fullname(v.owner), "user": v.owner, "rows": rows}
			)
	notes = frappe.get_all(
		"Comment",
		filters={
			"reference_doctype": "CLAT Programme",
			"reference_name": programme,
			"comment_type": "Info",
			"content": ["like", FEE_REFRESH_NOTE + "%"],
		},
		fields=["owner", "creation", "content"],
		order_by="creation desc",
		limit=limit,
	)
	for n in notes:
		entries.append(
			{
				"kind": "recalc",
				"at": n.creation,
				"by": get_fullname(n.owner),
				"user": n.owner,
				"text": n.content[len(FEE_REFRESH_NOTE) :],
			}
		)
	entries.sort(key=lambda e: e["at"], reverse=True)
	return entries[:limit]


def sync_programme_level(programme: str):
	"""Background job: the programme's level changed; its rounds and their open candidates follow."""
	level = frappe.db.get_value("CLAT Programme", programme, "programme_level")
	rounds = frappe.get_all(ROUND, {"clat_programme": programme}, pluck="name")
	if not level or not rounds:
		return
	frappe.db.set_value(ROUND, {"name": ["in", rounds]}, "programme_level", level, update_modified=False)
	# a resave re-fetches the level from the round and re-applies the level's document rules
	_resave_candidates(
		{
			"admission_round": ["in", rounds],
			"status": ["not in", ["Withdrawn", "Cancelled", "Rejected", "Enrolled"]],
		},
		"clat_level_sync",
		"CLAT programme level sync failed",
	)
