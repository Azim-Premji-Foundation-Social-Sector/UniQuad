# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Requests to change a locked portal field (CLAT Field Change Request).

The Consortium's values (gender, mobile numbers: CONSORTIUM_FORM_FIELDS) are greyed out on the
candidate's form. The candidate asks for a change with a reason (Change requests tab); the users in
CLAT Admission Settings → "Who approves" (and Administrator / System Managers) approve or reject it
in the office app. Approving opens that field for the candidate; rejecting keeps it locked and shows
the candidate the note.

The portal endpoints are reached through slcm.admission.clat.portal (guest calls with the session
token, as every portal call); `# nosemgrep` (guest-whitelisted-method) after this review.
"""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import now_datetime

from slcm.admission.clat import CANDIDATE, CONSORTIUM_FORM_FIELDS, SETTINGS, consortium_locked_fields

REQUEST = "CLAT Field Change Request"
DECISIONS = ("Approved", "Rejected")
REASON_LIMIT = 1000


# ---------------------------------------------------------------------- who decides


def approvers() -> list[str]:
	"""The users named in CLAT Admission Settings → Who approves."""
	settings = frappe.get_cached_doc(SETTINGS)
	return [row.user for row in settings.get("field_change_approvers") or [] if row.user]


def may_decide(user: str | None = None) -> bool:
	"""May approve / reject change requests: the approvers in Settings, plus Administrator and
	System Managers and CLAT Admins (the roles are named because the request asks that an admin can
	always decide, like may_review_own_request)."""
	from slcm.admission.clat.permissions import CLAT_ADMIN_ROLE

	user = user or frappe.session.user
	if user == "Administrator" or {"System Manager", CLAT_ADMIN_ROLE} & set(frappe.get_roles(user)):
		return True
	return user in approvers()


def _label(field: str) -> str:
	return _(frappe.get_meta(CANDIDATE).get_label(field))


def _row(r) -> dict:
	return {
		"name": r.name,
		"field": r.field_name,
		"label": r.field_label or _label(r.field_name),
		"current_value": r.current_value,
		"reason": r.reason,
		"status": r.status,
		"requested_on": r.requested_on,
		"decided_on": r.decided_on,
		"decision_note": r.decision_note,
	}


# ---------------------------------------------------------------------- mails


def _approver_emails() -> list[str]:
	"""Who hears of a new request: the approvers in Settings (enabled users), else the office
	notification emails, else the Admissions Email."""
	from frappe.utils import validate_email_address

	users = approvers()
	emails = (
		frappe.get_all("User", filters={"name": ("in", users), "enabled": 1}, pluck="email") if users else []
	)
	if not emails:
		settings = frappe.get_cached_doc(SETTINGS)
		raw = (settings.office_notification_emails or "").replace(";", ",").replace("\n", ",")
		emails = [e.strip() for e in raw.split(",") if validate_email_address(e.strip())]
		if not emails and settings.admissions_email:
			emails = [settings.admissions_email]
	return sorted({e for e in emails if e})


def _mail_approvers(c, req) -> None:
	"""Tell the approvers a request is waiting (CLAT Settings → Mail Templates → Request Received)."""
	template = frappe.get_cached_doc(SETTINGS).get("tpl_change_request_office")
	recipients = _approver_emails()
	if not template or not recipients:
		return
	from slcm.admission.clat.mailer import render_template_mail

	try:
		subject, message = render_template_mail(
			c,
			template,
			{"change_request": req, "office_link": frappe.utils.get_url("/clat-office/change-requests")},
		)
		frappe.sendmail(
			recipients=recipients,
			subject=subject,
			message=message,
			reference_doctype=REQUEST,
			reference_name=req.name,
		)
	except Exception:
		# a mail problem never stops the candidate's request
		frappe.log_error(title=f"CLAT change request mail failed: {req.name}")


def _mail_candidate(c, req) -> None:
	"""Tell the candidate the decision (CLAT Settings → Mail Templates → Request Decided)."""
	template = frappe.get_cached_doc(SETTINGS).get("tpl_change_request_decided")
	if not template or not c.email:
		return
	from slcm.admission.clat.mailer import send_template_mail

	try:
		send_template_mail(c, template, {"change_request": req})
	except Exception:
		# a mail problem never undoes the decision
		frappe.log_error(title=f"CLAT change request decision mail failed: {req.name}")


# ---------------------------------------------------------------------- portal


def portal_field_changes(c, can_edit: bool) -> dict:
	"""For get_portal_data: the locked fields the candidate may ask about, and their requests."""
	rows = frappe.get_all(
		REQUEST,
		filters={"candidate": c.name},
		fields=[
			"name",
			"field_name",
			"field_label",
			"current_value",
			"reason",
			"status",
			"requested_on",
			"decided_on",
			"decision_note",
		],
		order_by="creation desc",
		limit=50,
	)
	pending = {r.field_name for r in rows if r.status == "Pending"}
	locked = consortium_locked_fields(c)
	return {
		# a request only helps while the candidate can still change the form
		"can_request": bool(can_edit),
		"fields": [{"field": f, "label": _label(f), "pending": f in pending} for f in locked],
		"requests": [_row(r) for r in rows],
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])  # nosemgrep
@rate_limit(limit=10, seconds=60)
def request_field_change(token: str, field: str, reason: str) -> dict:
	"""The candidate asks to change a locked field. Returns the portal data."""
	from slcm.admission.clat import portal

	c = portal._candidate(token)
	if not portal._can_change_form(c):
		frappe.throw(
			_("The form is closed, so a field can't be changed now. Please write to the Admissions Office.")
		)
	if not isinstance(field, str) or field not in consortium_locked_fields(c):
		frappe.throw(_("This field can already be edited, or can't be requested."))
	reason = (reason or "").strip() if isinstance(reason, str) else ""
	if len(reason) < 10:
		frappe.throw(_("Tell the Admissions Office why the change is needed (at least 10 characters)."))
	if frappe.db.exists(REQUEST, {"candidate": c.name, "field_name": field, "status": "Pending"}):
		frappe.throw(_("You have already asked to change this field. Please wait for the decision."))

	# system action for a portal (guest) candidate, whose session token was checked above
	req = frappe.get_doc(
		{
			"doctype": REQUEST,
			"candidate": c.name,
			"field_name": field,
			"field_label": _label(field),
			"current_value": str(c.get(field) or "")[:140],
			"reason": reason[:REASON_LIMIT],
			"status": "Pending",
			"requested_on": now_datetime(),
		}
	).insert(ignore_permissions=True)
	_mail_approvers(c, req)
	return portal.get_portal_data(token)


# ---------------------------------------------------------------------- office


def _require_decider():
	frappe.has_permission(CANDIDATE, "read", throw=True)
	if not may_decide():
		frappe.throw(
			_("Only the approvers set in CLAT Settings can decide change requests."), frappe.PermissionError
		)


@frappe.whitelist(methods=["GET"])
def list_requests(status: str = "Pending") -> dict:
	"""The requests for the office's Change requests page (approvers only)."""
	_require_decider()
	if status not in ("Pending", *DECISIONS, "All"):
		frappe.throw(_("Unknown status."))
	filters = {} if status == "All" else {"status": status}
	rows = frappe.get_all(
		REQUEST,
		filters=filters,
		fields=[
			"name",
			"candidate",
			"candidate_name",
			"admit_card_number",
			"admission_round",
			"field_name",
			"field_label",
			"current_value",
			"reason",
			"status",
			"requested_on",
			"decided_by",
			"decided_on",
			"decision_note",
		],
		order_by="requested_on desc",
		limit=500,
	)
	return {
		"rows": [
			{
				**_row(r),
				"candidate": r.candidate,
				"candidate_name": r.candidate_name,
				"admit_card_number": r.admit_card_number,
				"admission_round": r.admission_round,
				"decided_by": r.decided_by,
			}
			for r in rows
		],
		"pending": frappe.db.count(REQUEST, {"status": "Pending"}),
	}


@frappe.whitelist(methods=["POST"])
def decide_request(name: str, decision: str, note: str | None = None) -> dict:
	"""Approve (the field opens for the candidate) or reject (it stays locked; the note is shown)."""
	_require_decider()
	if decision not in DECISIONS:
		frappe.throw(_("Choose Approve or Reject."))
	note = (note or "").strip()[:REASON_LIMIT] if isinstance(note, str) else ""
	req = frappe.get_doc(REQUEST, name)
	if req.status != "Pending":
		frappe.throw(_("This request was already {0}.").format(_(req.status).lower()))
	if decision == "Rejected" and not note:
		frappe.throw(_("Give the candidate a reason for rejecting the request."))

	req.update(
		{
			"status": decision,
			"decision_note": note,
			"decided_by": frappe.session.user,
			"decided_on": now_datetime(),
		}
	)
	# the approver right comes from CLAT Settings (checked above), not from the DocType's permissions
	req.save(ignore_permissions=True)

	if decision == "Approved" and req.field_name in CONSORTIUM_FORM_FIELDS:
		given = (frappe.db.get_value(CANDIDATE, req.candidate, "consortium_fields") or "").split()
		frappe.db.set_value(
			CANDIDATE,
			req.candidate,
			"consortium_fields",
			"\n".join(f for f in given if f != req.field_name),
		)
	cand = frappe.get_doc(CANDIDATE, req.candidate)
	_mail_candidate(cand, req)
	cand.add_comment(
		"Info",
		_("Request to change {0}: {1}{2}").format(
			req.field_label or _label(req.field_name), _(decision).lower(), f" ({note})" if note else ""
		),
	)
	return {"name": req.name, "status": req.status}
