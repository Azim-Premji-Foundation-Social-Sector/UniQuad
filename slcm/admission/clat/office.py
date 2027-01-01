# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Read endpoints of the CLAT staff app (/clat-office, frontend/src/clat_office).

The app's writes go to the existing permission-checked actions (CLAT Admission Candidate
action_* methods, bulk_action, the round's run_stage_action, interview_slots.*). These two calls
only shape what the app shows; every list goes through frappe.get_list, so a verifier still sees
only the candidates assigned to them (slcm.admission.clat.permissions).
"""

import json

import frappe
from frappe import _
from frappe.utils import flt

from slcm.admission.clat import MAIL_TYPES
from slcm.admission.clat.field_changes import may_decide as may_decide_field_changes
from slcm.admission.clat.helpdesk import can_see_tickets as helpdesk_can_see_tickets
from slcm.admission.clat.permissions import can_review_corrections, is_verifier_scoped, may_review_own_request

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"


def _check():
	frappe.has_permission(CANDIDATE, "read", throw=True)


@frappe.whitelist(methods=["GET"])
def get_boot() -> dict:
	"""Who is signed in, what they may do, and the lists the app's filters use."""
	_check()
	from slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate import (
		BULK_LABELS,
		BULK_PARAMS,
		can_set_portal_passwords,
	)

	statuses = frappe.get_meta(CANDIDATE).get_field("status").options.split("\n")
	can_round = frappe.has_permission(ROUND, "read")
	return {
		"user": {"name": frappe.session.user, "full_name": frappe.utils.get_fullname(frappe.session.user)},
		"can": {
			"write": bool(frappe.has_permission(CANDIDATE, "write")),
			"rounds": bool(can_round),
			"round_write": bool(frappe.has_permission(ROUND, "write")),
			"round_create": bool(frappe.has_permission(ROUND, "create")),
			"create_student": bool(frappe.has_permission("Student Master", "create")),
			# Set portal password (no mail); action_set_portal_password checks it again per candidate
			"set_portal_password": can_set_portal_passwords(),
			# second check of correction requests (CLAT Correction Reviewer); the server checks it again
			"review_corrections": can_review_corrections()
			and bool(frappe.has_permission(CANDIDATE, "write")),
			# Administrator / System Manager may also decide their own correction request
			"review_own_corrections": may_review_own_request(),
			# approve / reject requests to change a locked portal field (CLAT Settings → Who approves)
			"decide_field_changes": may_decide_field_changes(),
			# Bulk Approval page: approve / reject bank transfers (offline_bulk checks it again per payment)
			"approve_offline": bool(frappe.has_permission("CLAT Offline Payment", "write")),
			# Helpdesk page: CLAT tickets (helpdesk.office_tickets checks it again; Helpdesk's own rules
			# decide which tickets an agent sees)
			"helpdesk": helpdesk_can_see_tickets(),
			# per round: Round → Verifiers → Correction Reviewers (empty list = anyone with the role)
			"review_corrections_for": {
				r: can_review_corrections(round_name=r) and bool(frappe.has_permission(CANDIDATE, "write"))
				for r in ([x.name for x in _rounds()] if can_round else [])
			},
		},
		"verifier_scoped": is_verifier_scoped(),
		"appearance": _appearance(),
		"statuses": [s for s in statuses if s],
		"rounds": _rounds() if can_round else [],
		"programmes": _programmes(),
		"mail_types": [{"value": k, "label": _(v["label"])} for k, v in MAIL_TYPES.items()],
		"records": {k: bool(frappe.has_permission(v["doctype"], "read")) for k, v in RECORDS.items()},
		"reports": [r for r in REPORTS if _report_allowed(r)],
		"bulk_actions": [
			{"value": k, "label": _(v), "params": list(BULK_PARAMS.get(k, ()))}
			for k, v in BULK_LABELS.items()
		],
	}


APPEARANCE_FIELDS = ("app_name", "app_logo", "brand_color", "body_font", "heading_font")


def _appearance():
	"""The office app's name, logo, colour and fonts (CLAT Admission Settings → Appearance).
	Branding only, shown to every staff user, so it is read without the settings permission."""
	settings = frappe.get_cached_doc("CLAT Admission Settings")
	return {f: settings.get(f) for f in APPEARANCE_FIELDS}


REPORTS = (
	"CLAT Interview Schedule",
	"CLAT Outstanding Fee",
	"CLAT Fee Components",
	"CLAT Fee Collection",
	"CLAT Offline Payments",
)


def _report_allowed(name):
	return frappe.db.exists("Report", name) and frappe.get_doc("Report", name).is_permitted()


def _programmes():
	"""CLAT Programmes for the app's pickers and labels (enabled first)."""
	if not frappe.has_permission("CLAT Programme", "read"):
		return []
	return frappe.get_list(
		"CLAT Programme",
		fields=["name", "programme_name", "programme_level", "enabled"],
		order_by="enabled desc, creation asc",
		limit_page_length=100,
	)


def _rounds():
	return frappe.get_list(
		ROUND,
		fields=["name", "status", "clat_programme", "programme_level", "clat_year", "allotment_list"],
		order_by="creation desc",
		limit_page_length=200,
	)


def _round_names(value) -> list[str]:
	"""One round's name, or a (JSON) list of names; every one must exist."""
	if isinstance(value, str) and value.startswith("["):
		try:
			value = json.loads(value)
		except ValueError:
			pass  # a name that starts with a bracket
	names = value if isinstance(value, list) else [value] if value else []
	for name in names:
		if not isinstance(name, str) or not frappe.db.exists(ROUND, name):
			frappe.throw(_("Round {0} not found.").format(name))
	return names


@frappe.whitelist(methods=["GET"])
def get_overview(admission_round: str | list | None = None) -> dict:
	"""Dashboard: candidates by stage, the University Fee, and one line per round; of every round, or
	of the one or more rounds given."""
	_check()
	base = {}
	if names := _round_names(admission_round):
		base["admission_round"] = ["in", names]

	by_status = frappe.get_list(
		CANDIDATE, filters=base, fields=["status", {"COUNT": "name", "as": "count"}], group_by="status"
	)

	def total(filters, field):
		rows = frappe.get_list(
			CANDIDATE,
			filters={**base, **filters},
			fields=[{"COUNT": "name", "as": "count"}, {"SUM": field, "as": "amount"}],
		)
		return {"count": (rows[0].count if rows else 0) or 0, "amount": flt(rows[0].amount if rows else 0)}

	rounds = frappe.get_list(
		CANDIDATE,
		filters=base,
		fields=["admission_round", "status", {"COUNT": "name", "as": "count"}],
		group_by="admission_round, status",
		limit_page_length=0,
	)
	per_round = {}
	for r in rounds:
		per_round.setdefault(r.admission_round, {})[r.status] = r.count
	return {
		"by_status": {r.status: r.count for r in by_status},
		"total": sum(r.count for r in by_status),
		"fee_paid": total({"university_fee_status": "Paid"}, "fee_paid_amount"),
		"fee_due": total({"status": "Fee Pending"}, "net_fee_payable"),
		"rounds": [{"name": k, "by_status": v, "total": sum(v.values())} for k, v in per_round.items()],
	}


# --- Records the office app adds, edits and deletes ----------------------------------------------
# Only these DocTypes are served to the app's generic list / form (anything else is refused, so the
# app can't become an editor for unrelated records). "filters" scopes a shared DocType to CLAT;
# "view_only" records are kept as the system wrote them (payments, the reminder log): the app only
# lists and opens them. "edit_only" records are made elsewhere (the candidate portal): the app edits them
# one at a time (no new, delete or bulk edit). Every read and write still goes through Frappe's
# permission checks.
RECORDS = {
	"candidates": {"doctype": CANDIDATE},
	"rounds": {"doctype": ROUND},
	"programmes": {"doctype": "CLAT Programme"},
	"undertakings": {"doctype": "CLAT Undertaking"},
	"mail-templates": {"doctype": "Email Template", "filters": [["name", "like", "CLAT - %"]]},
	"payments": {
		"doctype": "SLCM Payment Request",
		"filters": [["reference_doctype", "=", CANDIDATE]],
		"view_only": True,
	},
	"reminder-log": {"doctype": "CLAT Reminder Log", "view_only": True},
	# the candidate's own entries: the office accepts or rejects them (CLATOfflinePayment.accept/reject);
	# who may correct the payment details is the DocType's permlevel 1 write
	"offline-payments": {"doctype": "CLAT Offline Payment", "edit_only": True},
	"settings": {"doctype": "CLAT Admission Settings"},
}
LAYOUT = ("Section Break", "Column Break", "Tab Break")
NO_VALUE = (*LAYOUT, "HTML", "Button", "Image", "Fold", "Heading")
FIELD_KEYS = (
	"fieldname", "label", "fieldtype", "options", "reqd", "read_only", "hidden", "depends_on",
	"mandatory_depends_on", "read_only_depends_on", "in_list_view", "in_standard_filter",
	"description", "default", "collapsible", "bold", "set_only_once", "precision", "columns",
	"fetch_from", "fetch_if_empty",
)  # fmt: skip
BULK_LIMIT = 200


def _record(key: str) -> dict:
	if not isinstance(key, str) or key not in RECORDS:
		frappe.throw(_("Unknown record type."), frappe.ValidationError)
	return RECORDS[key]


def _fields(meta, read_levels, write_levels, view_only):
	out = []
	for df in meta.fields:
		level = df.permlevel or 0
		if df.fieldtype not in LAYOUT and level not in read_levels:
			continue  # field-level permission: the user can't read this field at all
		if df.fieldtype == "Password":
			continue
		f = {k: df.get(k) for k in FIELD_KEYS if df.get(k) not in (None, "", 0)}
		if df.fieldtype not in NO_VALUE and (view_only or level not in write_levels):
			f["read_only"] = 1
		out.append(f)
	return out


@frappe.whitelist(methods=["GET"])
def get_record_meta(key: str) -> dict:
	"""Fields, layout and the user's permissions for one record type of the app."""
	cfg = _record(key)
	doctype = cfg["doctype"]
	frappe.has_permission(doctype, "read", throw=True)
	meta = frappe.get_meta(doctype)
	view_only = bool(cfg.get("view_only"))
	fixed_set = view_only or bool(cfg.get("edit_only"))  # no new or deleted records from the app
	read_levels = set(meta.get_permlevel_access("read")) | {0}
	write_levels = set(meta.get_permlevel_access("write"))

	def perm(ptype):
		return bool(frappe.has_permission(doctype, ptype))

	children = {}
	for df in meta.get_table_fields():
		if (df.permlevel or 0) in read_levels:
			cmeta = frappe.get_meta(df.options)
			children[df.options] = _fields(cmeta, {0, df.permlevel or 0}, write_levels, view_only)
	return {
		"key": key,
		"doctype": doctype,
		"issingle": bool(meta.issingle),
		"title_field": meta.title_field or "",
		"sort_field": meta.sort_field or "modified",
		"autoname_prompt": meta.autoname in (None, "", "Prompt") and not meta.issingle,
		"view_only": view_only,
		"filters": cfg.get("filters") or [],
		"fields": _fields(meta, read_levels, write_levels, view_only),
		"children": children,
		"can": {
			"read": True,
			"write": perm("write") and not view_only,
			"create": perm("create") and not fixed_set and not meta.issingle,
			"delete": perm("delete") and not fixed_set and not meta.issingle,
			"bulk_edit": perm("write") and not fixed_set,
			"export": perm("export"),
		},
	}


def _names(names) -> list[str]:
	names = frappe.parse_json(names) if isinstance(names, str) else names
	if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
		frappe.throw(_("Select at least one record."))
	if len(names) > BULK_LIMIT:
		frappe.throw(_("Select at most {0} records at a time.").format(BULK_LIMIT))
	return list(dict.fromkeys(names))


def _each(names, fn) -> dict:
	"""Run fn on each record in its own savepoint: one failure doesn't undo the others."""
	done, failed = [], []
	for name in names:
		frappe.db.savepoint("clat_office_bulk")
		try:
			fn(name)
			done.append(name)
		except Exception as e:
			try:
				frappe.db.rollback(save_point="clat_office_bulk")
			except frappe.db.OperationalError:
				# fn committed (e.g. a mail sent at once), so the savepoint is gone: undo what came after
				frappe.db.rollback()
			msg = frappe.utils.strip_html_tags(str(e)) or _("Not allowed.")
			failed.append({"name": name, "error": msg})
		frappe.clear_messages()
	return {"done": done, "failed": failed}


@frappe.whitelist(methods=["POST"])
def bulk_delete(key: str, names: str | list) -> dict:
	"""Delete the selected records; frappe.delete_doc checks delete permission on each."""
	cfg = _record(key)
	if cfg.get("view_only") or cfg.get("edit_only") or frappe.get_meta(cfg["doctype"]).issingle:
		frappe.throw(_("These records can't be deleted here."), frappe.PermissionError)
	frappe.has_permission(cfg["doctype"], "delete", throw=True)
	return _each(_names(names), lambda n: frappe.delete_doc(cfg["doctype"], n))


@frappe.whitelist(methods=["POST"])
def bulk_update(key: str, names: str | list, fieldname: str, value: str | int | float | None = None) -> dict:
	"""Set one field on the selected records (an editable field the user may write)."""
	cfg = _record(key)
	doctype = cfg["doctype"]
	meta = frappe.get_meta(doctype)
	if cfg.get("view_only") or cfg.get("edit_only") or meta.issingle:
		frappe.throw(_("These records can't be edited in bulk."), frappe.PermissionError)
	frappe.has_permission(doctype, "write", throw=True)
	df = meta.get_field(fieldname) if isinstance(fieldname, str) else None
	write_levels = set(meta.get_permlevel_access("write"))
	if (
		not df
		or df.fieldtype in NO_VALUE
		or df.fieldtype in frappe.model.table_fields
		or df.read_only
		or df.hidden
		or (df.permlevel or 0) not in write_levels
	):
		frappe.throw(_("This field can't be changed in bulk."))

	def apply(name):
		doc = frappe.get_doc(doctype, name)
		doc.check_permission("write")
		doc.set(fieldname, value)
		doc.save()

	return _each(_names(names), apply)


@frappe.whitelist(methods=["POST"])
def preview_mail_template(subject: str = "", body: str = "", candidate: str | None = None) -> dict:
	"""Mail Templates editor: the subject and body as a candidate would get them (not saved, not sent).
	A syntax mistake comes back as `error` instead of failing."""
	frappe.has_permission("Email Template", "read", throw=True)  # a preview changes nothing
	if candidate:
		frappe.get_doc(CANDIDATE, candidate).check_permission("read")
	else:
		# a recent candidate this user may read, preferably one far along (more details to show)
		rows = frappe.get_list(
			CANDIDATE,
			filters={
				"status": [
					"in",
					["Fee Paid", "Fee Pending", "Interview Scheduled", "Returned for Correction"],
				]
			},
			pluck="name",
			order_by="modified desc",
			limit=1,
		) or frappe.get_list(CANDIDATE, pluck="name", order_by="modified desc", limit=1)
		if not rows:
			frappe.throw(_("There is no candidate to preview the mail with."))
		candidate = rows[0]
	from slcm.admission.clat.mailer import build_context

	cand = frappe.get_doc(CANDIDATE, candidate)
	# sample values for the mails that receive extra details
	extra = {
		"days_left": 1,
		"days": 1,
		"corrected_documents": ["Government Photo ID"],
		"change_request": frappe._dict(
			field_label="Mobile",
			current_value="9000000001",
			reason="My mobile number has changed.",
			status="Approved",
			decision_note="Please update it on your form.",
		),
		"office_link": frappe.utils.get_url("/clat-office/change-requests"),
		"offline_payment": frappe._dict(
			utr="UTR123456789",
			amount=cand.net_fee_payable,
			office_remarks="The amount is not in the bank statement.",
		),
	}
	ctx = build_context(cand, extra)
	out = {
		"candidate": cand.name,
		"candidate_name": cand.candidate_name,
		"subject": "",
		"html": "",
		"error": "",
	}
	for part, text in ((_("Subject"), subject), (_("Mail text"), body)):
		problem = _template_problem(text or "")
		if problem:
			out["error"] = f"{part}: {problem}"
			return out
	try:
		# the office's own template text, in Frappe's sandboxed Jinja, as the real mails (mailer.py)
		out["subject"] = frappe.render_template(subject or "", ctx)  # nosemgrep: frappe-ssti
		out["html"] = frappe.render_template(body or "", ctx)  # nosemgrep: frappe-ssti
	except Exception as e:
		out["error"] = _("The template has a mistake near: {0}").format(str(e)[:300])
	return out


SETTINGS = "CLAT Admission Settings"


def _wording_kinds() -> dict:
	"""Settings field → (REMARKS kind, Finance's standard wording) of the wording on the fee documents."""
	from slcm.admission.clat.receipt import REMARKS

	return {field: (kind, default) for kind, (field, default) in REMARKS.items()}


@frappe.whitelist(methods=["GET"])
def get_document_wording_defaults() -> dict:
	"""Settings → Wording on fee documents: the standard wording each empty box prints."""
	frappe.has_permission(SETTINGS, "read", throw=True)
	return {field: default for field, (_kind, default) in _wording_kinds().items()}


@frappe.whitelist(methods=["POST"])
def preview_document_wording(fieldname: str, template: str = "", candidate: str | None = None) -> dict:
	"""Settings → Wording on fee documents: the text as one candidate's fee document would print it (not
	saved). An empty template previews the standard wording; a mistake comes back as `error`."""
	frappe.has_permission(SETTINGS, "read", throw=True)  # a preview changes nothing
	kinds = _wording_kinds()
	if fieldname not in kinds:
		frappe.throw(_("Unknown wording field."))
	template = (template or "").strip()[:5000] or kinds[fieldname][1]
	if candidate:
		frappe.get_doc(CANDIDATE, candidate).check_permission("read")
	else:
		# a recent candidate this user may read whose fee is worked out (CLAT fees, aid: more to show)
		rows = frappe.get_list(
			CANDIDATE,
			filters={"status": ["in", ["Fee Paid", "Fee Pending"]], "admission_round": ["is", "set"]},
			pluck="name",
			order_by="modified desc",
			limit=1,
		) or frappe.get_list(
			CANDIDATE,
			filters={"admission_round": ["is", "set"]},
			pluck="name",
			order_by="modified desc",
			limit=1,
		)
		if not rows:
			frappe.throw(_("There is no candidate to preview the wording with."))
		candidate = rows[0]
	from slcm.admission.clat.receipt import render_remarks

	cand = frappe.get_doc(CANDIDATE, candidate)
	out = {"candidate": cand.name, "candidate_name": cand.candidate_name, "text": "", "error": ""}
	problem = _template_problem(template)
	if problem:
		out["error"] = problem
		return out
	try:
		out["text"] = render_remarks(template, cand)
	except Exception as e:
		out["error"] = _("The wording has a mistake near: {0}").format(str(e)[:300])
	return out


def _template_problem(text: str) -> str:
	"""A template syntax mistake in plain words with its line, or "" (the office edits the mails)."""
	from jinja2 import TemplateSyntaxError

	try:
		frappe.get_jenv().parse(text)
	except TemplateSyntaxError as e:
		msg = str(e.message or e)
		if "print statement" in msg:
			hint = _("a {{ is not closed: add }}")
		elif "end of template" in msg:
			hint = _("a {% if %} or {% for %} is not closed: add {% endif %} or {% endfor %}")
		elif "Encountered unknown tag" in msg:
			hint = _("an unknown {% %} instruction")
		elif "unexpected" in msg or "expected token" in msg:
			hint = _("a {{ }} or {% %} part is broken or incomplete")
		else:
			hint = msg
		return _("line {0}: {1}").format(e.lineno, hint)
	return ""
