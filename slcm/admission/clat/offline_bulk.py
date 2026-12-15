# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Approve or reject bank transfers (CLAT Offline Payment) in bulk from an Excel sheet (Finance).

1. download_offline_review_sheet: the transfers awaiting approval that the user may read, with an
   empty Action and Reason column.
2. Finance checks them against the bank statement and fills Action (Approve / Reject) and, for a
   rejection, the Reason the candidate will see. Rows left blank are skipped.
3. review_offline_sheet(file_url, apply=0) previews what would happen, row by row; apply=1 does it.
   Each row runs the same Accept / Reject as the office's buttons (permission, part vs full fee,
   receipt and mails), in its own savepoint, so one bad row never stops the others.

A row is matched on Payment ID, or on UTR when the ID is left out. The amount in the sheet must match
the payment (₹0.50 tolerance): approving a transfer whose amount differs from the bank statement is
refused, correct the payment first."""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt

from slcm.admission.clat.importer import read_rows

OFFLINE = "CLAT Offline Payment"
OPEN = "Pending Verification"
MAX_ROWS = 500
SYNC_ROWS = 25  # more than this many decisions run in the background (each can make a PDF and a mail)
TOLERANCE = 0.5
HEADERS = [
	"Payment ID",
	"Admit Card No.",
	"Candidate Name",
	"UTR",
	"Amount",
	"Payment Date",
	"Bank",
	"Action (Approve / Reject)",
	"Reason (for Reject)",
]
ALIASES = {
	"name": ("payment id", "id", "name"),
	"utr": ("utr", "utr number", "transaction id", "transaction id utr number"),
	"amount": ("amount", "amount paid"),
	"action": ("action approve reject", "action", "decision"),
	"reason": ("reason for reject", "reason", "remarks"),
}
ACTIONS = {
	"approve": "Accept",
	"approved": "Accept",
	"accept": "Accept",
	"accepted": "Accept",
	"reject": "Reject",
	"rejected": "Reject",
}


def _check_access():
	# the same right the Accept / Reject buttons need (each row is checked again on its payment)
	frappe.has_permission(OFFLINE, "write", throw=True)


@frappe.whitelist(methods=["GET"])
def download_offline_review_sheet():
	"""Excel sheet of the bank transfers awaiting approval that the user may read."""
	_check_access()
	rows = frappe.get_list(
		OFFLINE,
		filters={"status": OPEN},
		fields=["name", "admit_card_number", "candidate_name", "utr", "amount", "payment_date", "bank_name"],
		order_by="submitted_on asc",
		limit=0,
	)
	from slcm.admission.clat.export import send_office_xlsx

	send_office_xlsx(
		[
			HEADERS,
			*(
				[
					r.name,
					r.admit_card_number,
					r.candidate_name,
					r.utr,
					flt(r.amount),
					str(r.payment_date or ""),
					r.bank_name,
					"",
					"",
				]
				for r in rows
			),
		],
		"clat_offline_payments_review",
		sheet_title="Awaiting Approval",
	)


def _key(h) -> str:
	"""A header as words only: "Action (Approve / Reject)" -> "action approve reject"."""
	return re.sub(r"[^a-z0-9]+", " ", str(h or "").lower()).strip()


def _map_header(rows: list[list]) -> tuple[int, dict]:
	for i, row in enumerate(rows[:20]):
		normed = [_key(c) for c in row]
		colmap = {}
		for field, aliases in ALIASES.items():
			for alias in aliases:
				if alias in normed:
					colmap[field] = normed.index(alias)
					break
		if "action" in colmap and ("name" in colmap or "utr" in colmap):
			return i, colmap
	frappe.throw(
		_("Could not find the header row. The sheet needs an Action column and a Payment ID or UTR column.")
	)


def _cell(row: list, colmap: dict, field: str) -> str:
	i = colmap.get(field)
	v = row[i] if i is not None and i < len(row) else None
	return "" if v is None else str(v).strip()


def _plan(file_url: str) -> list[dict]:
	"""Each filled row of the sheet with the payment it names and what would be done, or why not."""
	rows = read_rows(file_url)
	header_idx, colmap = _map_header(rows)
	data = [
		(header_idx + 2 + i, r)
		for i, r in enumerate(rows[header_idx + 1 :])
		if any(c not in (None, "") for c in r)
	]
	if len(data) > MAX_ROWS:
		frappe.throw(_("At most {0} rows per sheet.").format(MAX_ROWS))
	plan, seen = [], {}
	for row_no, r in data:
		action_raw = _cell(r, colmap, "action")
		item = {
			"row": row_no,
			"payment": _cell(r, colmap, "name"),
			"utr": _cell(r, colmap, "utr").upper(),
			"action": ACTIONS.get(action_raw.lower()),
			"reason": _cell(r, colmap, "reason")[:1000],
			"error": "",
		}
		plan.append(item)
		if not action_raw:
			item["skip"] = True
			continue
		if not item["action"]:
			item["error"] = _("Action must be Approve or Reject (found '{0}').").format(action_raw)
			continue
		filters = {"name": item["payment"]} if item["payment"] else {"utr": item["utr"]}
		if not item["payment"] and not item["utr"]:
			item["error"] = _("Give the Payment ID or the UTR.")
			continue
		# permission-aware: a payment the user may not read is "not found"
		found = frappe.get_list(
			OFFLINE,
			filters=filters,
			fields=["name", "status", "utr", "amount", "candidate", "candidate_name"],
			limit=2,
		)
		if len(found) != 1:
			item["error"] = (
				_("No bank transfer with this Payment ID / UTR.")
				if not found
				else _("Several transfers have this UTR: give the Payment ID.")
			)
			continue
		p = found[0]
		item.update(
			payment=p.name,
			utr=p.utr,
			amount=flt(p.amount),
			candidate=p.candidate,
			candidate_name=p.candidate_name,
		)
		if p.name in seen:
			item["error"] = _("Same payment as row {0}.").format(seen[p.name])
			continue
		seen[p.name] = row_no
		if p.status != OPEN:
			item["error"] = _("Already {0}.").format(_("Approved") if p.status == "Accepted" else _(p.status))
			continue
		sheet_utr = _cell(r, colmap, "utr").upper()
		if sheet_utr and item["payment"] and sheet_utr != (p.utr or "").upper():
			item["error"] = _("UTR in the sheet ({0}) is not the payment's UTR ({1}).").format(
				sheet_utr, p.utr
			)
			continue
		sheet_amount = _cell(r, colmap, "amount").replace(",", "").replace("₹", "").strip()
		if sheet_amount:
			# flt() of text that is not a number is 0: that differs too
			if abs(flt(sheet_amount) - flt(p.amount)) > TOLERANCE:
				item["error"] = _(
					"Amount in the sheet ({0}) is not the payment's amount ({1}). Correct the payment first."
				).format(sheet_amount, flt(p.amount))
				continue
		if item["action"] == "Reject" and not item["reason"]:
			item["error"] = _("Give the Reason: the candidate sees it.")
	return plan


def _summary(plan: list[dict]) -> dict:
	return {
		"approve": sum(1 for p in plan if p["action"] == "Accept" and not p["error"] and not p.get("skip")),
		"reject": sum(1 for p in plan if p["action"] == "Reject" and not p["error"] and not p.get("skip")),
		"skipped": sum(1 for p in plan if p.get("skip")),
		"errors": sum(1 for p in plan if p["error"]),
	}


@frappe.whitelist(methods=["POST"])
def review_offline_sheet(file_url: str, apply: int = 0, send_mail: int = 1) -> dict:
	"""Preview (apply=0) or carry out (apply=1) the Approve / Reject decisions of the uploaded sheet."""
	_check_access()
	if not isinstance(file_url, str) or not file_url.startswith(("/private/files/", "/files/")):
		frappe.throw(_("Upload the sheet first."))
	plan = _plan(file_url)
	todo = [p for p in plan if p["action"] and not p["error"] and not p.get("skip")]
	if not cint(apply):
		return {"rows": plan, "summary": _summary(plan)}
	if len(todo) > SYNC_ROWS:
		frappe.enqueue(
			_apply,
			queue="long",
			timeout=3600,
			todo=todo,
			send_mail=cint(send_mail),
			notify_user=frappe.session.user,
		)
		return {"queued": True, "rows": len(todo), "summary": _summary(plan)}
	result = _apply(todo, cint(send_mail))
	return {**result, "rows": plan, "summary": _summary(plan)}


def _row_label(failed: dict) -> str:
	# sheet rows have a number; rows ticked on the Bulk Approval page are named by their payment
	return _("Row {0}").format(failed["row"]) if isinstance(failed["row"], int) else failed["payment"]


def _apply(todo: list[dict], send_mail: int = 1, notify_user: str | None = None) -> dict:
	"""Accept / Reject each payment through the document's own methods (which check write permission
	on the payment and the candidate). Sheet order is kept, so a candidate's parts add up in order."""
	result = {"approved": 0, "rejected": 0, "fee_paid": 0, "failed": []}
	for item in todo:
		frappe.db.savepoint("clat_offline_bulk")
		try:
			doc = frappe.get_doc(OFFLINE, item["payment"])
			if item["action"] == "Accept":
				out = doc.accept(send_mail=send_mail) or {}
				result["approved"] += 1
				result["fee_paid"] += 1 if out.get("complete") else 0
			else:
				doc.reject(item["reason"], send_mail=send_mail)
				result["rejected"] += 1
		except Exception as e:
			frappe.db.rollback(save_point="clat_offline_bulk")
			frappe.clear_last_message()
			result["failed"].append(
				{
					"row": item["row"],
					"payment": item["payment"],
					"error": frappe.utils.strip_html(str(e))[:300],
				}
			)
		if notify_user and not frappe.flags.in_test:
			frappe.db.commit()  # nosemgrep: frappe-manual-commit -- background job keeps finished rows
	if notify_user:
		from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

		errs = "".join(
			f"<li>{frappe.utils.escape_html(_row_label(f))}: {frappe.utils.escape_html(f['error'])}</li>"
			for f in result["failed"][:100]
		)
		enqueue_create_notification(
			[notify_user],
			{
				"subject": _("CLAT bank transfers: {0} approved, {1} rejected, {2} failed").format(
					result["approved"], result["rejected"], len(result["failed"])
				),
				"email_content": f"<ul>{errs}</ul>" if errs else "",
				"document_type": OFFLINE,
				"type": "Alert",
			},
		)
	return result


# Bulk Approval page (office app): the transfers awaiting approval on screen; tick several and approve
# or reject them together. Each one runs through _apply, i.e. the document's own Accept / Reject.
CANDIDATE = "CLAT Admission Candidate"


@frappe.whitelist(methods=["GET"])
def list_awaiting() -> dict:
	"""Bank transfers awaiting approval that the user may read, oldest first, with what approving each
	one does to its candidate's fee."""
	_check_access()
	filters = {"status": OPEN}
	rows = frappe.get_list(
		OFFLINE,
		filters=filters,
		fields=[
			"name",
			"candidate",
			"candidate_name",
			"admit_card_number",
			"admission_round",
			"submitted_on",
			"payment_date",
			"utr",
			"amount",
			"account_holder_name",
			"bank_name",
			"ifsc",
			"proof",
		],
		order_by="submitted_on asc",
		limit=MAX_ROWS,
	)
	names = list({r.candidate for r in rows})
	# permission-aware: a candidate the user may not read shows no fee position
	fees = (
		{
			c.name: c
			for c in frappe.get_list(
				CANDIDATE,
				filters={"name": ["in", names]},
				fields=["name", "net_fee_payable", "offline_received", "university_fee_status"],
				limit=0,
			)
		}
		if names
		else {}
	)
	for r in rows:
		c = fees.get(r.candidate)
		if not c:
			r.fee = None
			continue
		net, received = flt(c.net_fee_payable), flt(c.offline_received)
		r.fee = {
			"net_fee_payable": net,
			"received": received,
			"balance_after": max(net - received - flt(r.amount), 0),
			"completes": received + flt(r.amount) >= net - TOLERANCE,
			"already_paid": c.university_fee_status == "Paid",
		}
	return {"rows": rows, "more": len(rows) >= MAX_ROWS}


@frappe.whitelist(methods=["POST"])
def decide_selected(payments: list | str, action: str, reason: str | None = None, send_mail: int = 1) -> dict:
	"""Approve (action="Accept") or reject the ticked transfers. Up to SYNC_ROWS run now, more in the
	background (the user gets a notification when done)."""
	_check_access()
	if isinstance(payments, str):
		payments = frappe.parse_json(payments)
	if not isinstance(payments, list) or not payments or not all(isinstance(p, str) and p for p in payments):
		frappe.throw(_("Tick the payments first."))
	payments = list(dict.fromkeys(payments))
	if len(payments) > MAX_ROWS:
		frappe.throw(_("At most {0} payments at a time.").format(MAX_ROWS))
	if action not in ("Accept", "Reject"):
		frappe.throw(_("Action must be Accept or Reject."))
	reason = (reason or "").strip()[:1000]
	if action == "Reject" and not reason:
		frappe.throw(_("Give the Reason: the candidates see it."))
	# permission-aware; oldest first, so a candidate's part payments add up in order
	open_rows = frappe.get_list(
		OFFLINE,
		filters={"name": ["in", payments], "status": OPEN},
		fields=["name"],
		order_by="submitted_on asc",
		limit=0,
	)
	todo = [{"row": r.name, "payment": r.name, "action": action, "reason": reason} for r in open_rows]
	skipped = len(payments) - len(todo)  # already decided by someone else, or not readable
	if len(todo) > SYNC_ROWS:
		frappe.enqueue(
			_apply,
			queue="long",
			timeout=3600,
			todo=todo,
			send_mail=cint(send_mail),
			notify_user=frappe.session.user,
		)
		return {"queued": True, "count": len(todo), "skipped": skipped}
	return {**_apply(todo, cint(send_mail)), "skipped": skipped}
