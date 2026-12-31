# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT Admission Dashboard, laid out like the Uniquad Overall Dashboard.

Filters (dates, rounds, UG/PG, CLAT year, category, gender, status) → one shared `_base()` →
every card, funnel step, table, drilldown and CSV export. The card registry (CARDS) lives here:
the page only sends card keys back, so a drilldown can never ask for filters the server did
not define. Every read is a permission-aware frappe.get_list.
"""

import csv
import io
import json
from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, getdate, now_datetime, today

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"
CLOSED = ["Withdrawn", "Cancelled", "Rejected"]
PAID_OR_LATER = ["Fee Paid", "Admission Confirmed", "Enrolled"]
EXPORT_CAP = 10000

# Process order, used for "Now: <phase>"
PHASES = [
	("list_published_on", "form_deadline", "Form and document upload"),
	("verification_from", "verification_closes_on", "Online document verification"),
	("fee_opens_on", "fee_deadline", "University Fee payment"),
	("reporting_date", "reporting_date", "Reporting Day"),
]
ROUND_DATES = [
	("list_published_on", "Form released (D)"),
	("form_deadline", "Form and upload deadline"),
	("verification_from", "Online verification starts"),
	("verification_to", "Online verification ends"),
	("confirmation_fee_deadline", "Consortium Confirmation Fee deadline"),
	("fee_opens_on", "University Fee opens"),
	("fee_deadline", "University Fee deadline"),
	("fa_deadline", "Financial aid deadline"),
	("reporting_date", "Reporting Day"),
	("orientation_date", "Orientation"),
	("class_xii_deadline", "Class XII marksheet deadline"),
]

# ── card registry ────────────────────────────────────────────────────────────
# key: (label, extra filters, guide, tone, money field or None)
# tone: good / bad / action / neutral. Filters are applied on top of the page filters.
# Date-relative filters are callables so "today" is evaluated per request.
CARDS = {
	"total": (
		"Candidates allotted",
		{},
		"Every candidate imported from a Consortium allotment list.",
		"neutral",
		None,
	),
	"active": (
		"Active",
		{"status": ["not in", CLOSED]},
		"Not withdrawn, cancelled or rejected.",
		"good",
		None,
	),
	"closed": ("All closed", {"status": ["in", CLOSED]}, "Withdrawn, cancelled or rejected.", "bad", None),
	"withdrawn": ("Withdrawn", {"status": "Withdrawn"}, "Candidate withdrew.", "bad", None),
	"cancelled": (
		"Cancelled",
		{"status": "Cancelled"},
		"Cancelled by the office (e.g. fee default).",
		"bad",
		None,
	),
	"rejected": ("Rejected", {"status": "Rejected"}, "Rejected at verification.", "bad", None),
	# form
	"form_not_sent": (
		"Form not sent",
		{"status": "Allotted"},
		"Imported; the admission form mail has not gone out.",
		"action",
		None,
	),
	"form_waiting": (
		"Waiting for form",
		{"status": "Form Sent"},
		"Form link sent, not submitted yet.",
		"neutral",
		None,
	),
	"form_submitted": (
		"Form submitted",
		{"form_submitted_on": ["is", "set"]},
		"Submitted the admission form (at any time).",
		"good",
		None,
	),
	"corrections_open": (
		"Open for corrections",
		{"portal_open_for_corrections": 1},
		"Portal re-opened so the candidate can fix the form or documents.",
		"neutral",
		None,
	),
	"hostel": (
		"Hostel required",
		{"hostel_required": "Yes"},
		"Asked for hostel in the form.",
		"neutral",
		None,
	),
	"xii_appearing": (
		"Class XII appearing",
		{"class_xii_status": "Appearing (Declaration)"},
		"Submitted with the Annexure-I declaration.",
		"neutral",
		None,
	),
	# verification
	"iv_unslotted": (
		"No interview slot",
		{
			"status": ["in", ["Form Submitted", "Returned for Correction"]],
			"interview_date": ["is", "not set"],
		},
		"Submitted, but no interview slot assigned yet.",
		"action",
		None,
	),
	"iv_scheduled": (
		"Interview scheduled",
		{"status": "Interview Scheduled"},
		"Waiting for online verification.",
		"neutral",
		None,
	),
	"iv_today": (
		"Interviews today",
		lambda: {"interview_date": today()},
		"Interview date is today.",
		"neutral",
		None,
	),
	"iv_due": (
		"Result not recorded",
		lambda: {"status": "Interview Scheduled", "interview_date": ["<=", today()]},
		"Interview date reached, verification result not recorded.",
		"action",
		None,
	),
	"iv_no_show": (
		"No show",
		{"interview_status": "No Show"},
		"Did not attend the verification interview.",
		"bad",
		None,
	),
	"verified": (
		"Documents verified",
		{"document_verification_status": "Verified"},
		"Documents verified at the interview.",
		"good",
		None,
	),
	"deficient": (
		"Returned for correction",
		{"status": "Returned for Correction"},
		"Correction mail sent; waiting for corrections.",
		"action",
		None,
	),
	"escalated": (
		"Escalated to faculty",
		{"escalated_to_faculty": 1},
		"Verifier escalated the case.",
		"neutral",
		None,
	),
	# fees
	"prov_verified": (
		"Consortium fee to check",
		{"status": "Provisionally Verified"},
		"Provisionally verified; check the Consortium confirmation fee, then mark Provisionally Accepted.",
		"action",
		None,
	),
	"prov_accepted": (
		"Fee link not sent",
		{"status": "Provisionally Accepted"},
		"Provisionally accepted; fee link not sent yet.",
		"action",
		None,
	),
	"fee_pending": (
		"Fee pending",
		{"status": "Fee Pending"},
		"Fee link sent, not paid. Amount = net fee payable.",
		"neutral",
		"net_fee_payable",
	),
	"fee_overdue": (
		"Fee overdue",
		{"status": "Fee Pending", "university_fee_status": "Overdue"},
		"Past the fee deadline, not paid.",
		"action",
		"net_fee_payable",
	),
	"fee_paid": (
		"University Fee paid",
		{"university_fee_status": "Paid"},
		"University Fee received. Amount = fee paid.",
		"good",
		"fee_paid_amount",
	),
	"fee_online": (
		"Paid online",
		{"university_fee_status": "Paid", "payment_mode": "Online"},
		"Paid through the payment gateway.",
		"good",
		"fee_paid_amount",
	),
	"fee_offline": (
		"Paid offline",
		{"university_fee_status": "Paid", "payment_mode": "Offline"},
		"Recorded by the office (DD, NEFT, …).",
		"good",
		"fee_paid_amount",
	),
	"confirm_fee": (
		"Consortium fee paid",
		{"confirmation_fee_paid": 1},
		"Consortium Confirmation Fee paid (from the allotment list).",
		"good",
		"less_confirmation_fee",
	),
	"fa_applied": (
		"Financial aid applied",
		{"financial_aid_status": "Applied"},
		"Waiting for a financial aid decision.",
		"action",
		None,
	),
	"fa_approved": (
		"Financial aid approved",
		{"financial_aid_status": "Approved"},
		"Amount = financial aid approved.",
		"good",
		"financial_aid_amount",
	),
	# reporting
	"reporting_mail": (
		"Reporting mail not sent",
		{"status": ["in", ["Fee Paid", "Admission Confirmed"]], "reporting_mail_sent_on": ["is", "not set"]},
		"Fee paid, reporting day mail not sent.",
		"action",
		None,
	),
	"reported": (
		"Reported on campus",
		{"originals_verified": 1},
		"Originals verified on Reporting Day.",
		"good",
		None,
	),
	"confirmed": (
		"Admission confirmed",
		{"status": "Admission Confirmed"},
		"Reported; admission confirmed.",
		"good",
		None,
	),
	"student_created": (
		"Student created",
		{"student": ["is", "set"]},
		"Student Master record created.",
		"good",
		None,
	),
	"student_pending": (
		"No student yet",
		{"status": "Admission Confirmed", "student": ["is", "not set"]},
		"Admission confirmed, Student Master not created.",
		"action",
		None,
	),
	"xii_pending": (
		"Class XII marksheet pending",
		{"class_xii_compliance": "Pending", "status": ["in", PAID_OR_LATER]},
		"Annexure-I cases still to submit the final marksheet.",
		"action",
		None,
	),
	"xii_received": (
		"Class XII received",
		{"class_xii_compliance": "Received"},
		"Final Class XII marksheet received.",
		"good",
		None,
	),
	"xii_not_met": (
		"Class XII not met",
		{"class_xii_compliance": "Not Met"},
		"Final marksheet below eligibility.",
		"bad",
		None,
	),
}

HEADLINE = ["total", "form_submitted", "verified", "fee_paid", "reported", "student_created", "closed"]

# Board: section → tiles → card keys. A tile with 2+ keys is a split card.
BOARD = [
	{
		"key": "overview",
		"title": "Candidates",
		"tiles": [
			{"title": "Candidates", "cards": ["active", "closed"]},
			{"title": "Admission form", "cards": ["form_submitted", "form_waiting"]},
			{"title": "Verification", "cards": ["verified", "deficient"]},
			{"title": "Admission", "cards": ["confirmed", "student_created"]},
		],
	},
	{
		"key": "overview_money",
		"title": "Money received",
		"tiles": [
			{"title": "University Fee", "cards": ["fee_paid", "fee_pending", "fa_approved"], "money": True}
		],
	},
	{
		"key": "form",
		"title": "Admission form",
		"tiles": [
			{"title": "Form mail", "cards": ["form_not_sent", "form_waiting"]},
			{"title": "Submitted", "cards": ["form_submitted"]},
			{"title": "Open for corrections", "cards": ["corrections_open"]},
			{"title": "From the form", "cards": ["hostel", "xii_appearing"]},
		],
	},
	{
		"key": "verification",
		"title": "Online verification",
		"tiles": [
			{"title": "Interview slots", "cards": ["iv_unslotted", "iv_scheduled"]},
			{"title": "Today", "cards": ["iv_today", "iv_due"]},
			{"title": "Outcome", "cards": ["verified", "deficient"]},
			{"title": "Other", "cards": ["iv_no_show", "escalated"]},
			{"title": "Closed", "cards": ["rejected", "withdrawn"]},
		],
	},
	{
		"key": "fees",
		"title": "University Fee",
		"tiles": [
			{"title": "Fee collected", "cards": ["fee_paid", "fee_pending", "fee_overdue"], "money": True},
			{"title": "Fee link", "cards": ["prov_accepted", "fee_pending"]},
			{"title": "Payment mode", "cards": ["fee_online", "fee_offline"]},
			{"title": "Consortium", "cards": ["prov_verified", "confirm_fee"]},
			{"title": "Financial aid", "cards": ["fa_applied", "fa_approved"]},
			{"title": "Fee default", "cards": ["fee_overdue", "cancelled"]},
		],
	},
	{
		"key": "reporting",
		"title": "Reporting & enrolment",
		"tiles": [
			{"title": "Reporting mail", "cards": ["reporting_mail"]},
			{"title": "Reporting Day", "cards": ["reported", "confirmed"]},
			{"title": "Student Master", "cards": ["student_created", "student_pending"]},
			{"title": "Class XII marksheet", "cards": ["xii_pending", "xii_received", "xii_not_met"]},
		],
	},
]

# Needs action, in process order: (card key, round stage action run from the page or None)
ACTIONS = [
	("form_not_sent", "send_form"),
	("form_waiting", "await_form"),
	("iv_unslotted", "assign_slots"),
	("iv_due", None),
	("deficient", None),
	("prov_verified", None),
	("prov_accepted", "send_fee_link"),
	("fee_overdue", None),
	("reporting_mail", "send_reporting_mail"),
	("student_pending", "create_student"),
	("xii_pending", None),
	("fa_applied", None),
]

# Funnel tab "by …" breakdowns and the profile. Only these fields may come back from the page
# as a drilldown bucket.
GROUP_FIELDS = {
	"admission_round": "Round",
	"allotted_category": "Allotted category",
	"category": "Category",
	"gender": "Gender",
	"state": "State",
	"clat_programme": "Programme",
	"hostel_required": "Hostel",
	"status": "Status",
}

COLUMNS = [
	{"field": "name", "label": "ID", "type": "id", "sortable": True},
	{"field": "candidate_name", "label": "Candidate", "type": "person", "sortable": True},
	{"field": "admission_round", "label": "Round", "type": "data", "sortable": True},
	{"field": "clat_rank", "label": "CLAT rank", "type": "int", "sortable": True},
	{"field": "allotted_category", "label": "Allotted category", "type": "data", "sortable": True},
	{"field": "status", "label": "Status", "type": "status", "sortable": True},
	{"field": "interview_date", "label": "Interview", "type": "date", "sortable": True},
	{"field": "university_fee_status", "label": "Fee", "type": "data", "sortable": True},
	{"field": "fee_paid_amount", "label": "Fee paid", "type": "currency", "sortable": True},
	{"field": "email", "label": "Email", "type": "data", "sortable": False},
	{"field": "creation", "label": "Allotted on", "type": "date", "sortable": True},
]
SORTABLE = {c["field"] for c in COLUMNS if c["sortable"]}
SEARCH_FIELDS = ["name", "candidate_name", "email", "mobile", "admit_card_number", "application_number"]


# ── filters ──────────────────────────────────────────────────────────────────
def _options(fieldname: str) -> list[str]:
	df = frappe.get_meta(CANDIDATE).get_field(fieldname)
	return [o for o in (df.options or "").split("\n") if o] if df else []


def _parse(filters) -> dict:
	if isinstance(filters, str):
		try:
			filters = json.loads(filters or "{}")
		except ValueError:
			frappe.throw(_("Invalid filters"))
	return filters if isinstance(filters, dict) else {}


def _pick(values, allowed, label) -> list[str]:
	values = values or []
	if not isinstance(values, list):
		frappe.throw(_("Invalid {0} filter").format(label))
	bad = [v for v in values if v not in allowed]
	if bad:
		frappe.throw(_("Unknown {0}: {1}").format(label, ", ".join(str(b) for b in bad[:3])))
	return values


def _readable_rounds(extra=None) -> list[dict]:
	return frappe.get_list(
		ROUND,
		filters=extra or {},
		fields=["name", "status", "clat_programme", "clat_year", "allotment_list"],
		order_by="clat_year desc, creation desc",
		limit_page_length=500,
	)


def _base(filters) -> list:
	"""The page filters as a frappe filter list. Shared by every card, table and export."""
	f = _parse(filters)
	out = []
	from_date, to_date = f.get("from_date"), f.get("to_date")
	try:
		if from_date:
			out.append([CANDIDATE, "creation", ">=", str(getdate(from_date))])
		if to_date:
			out.append([CANDIDATE, "creation", "<", str(add_days(getdate(to_date), 1))])
	except Exception:
		frappe.throw(_("Invalid date"))

	rounds = f.get("rounds") or []
	years = f.get("years") or []
	if rounds or years:
		readable = _readable_rounds()
		names = _pick(rounds, {r.name for r in readable}, _("round"))
		years = [
			cint(y)
			for y in _pick([str(y) for y in years], {str(r.clat_year) for r in readable}, _("CLAT year"))
		]
		if years:
			in_years = [r.name for r in readable if r.clat_year in years]
			names = [n for n in names if n in in_years] if names else in_years
		out.append([CANDIDATE, "admission_round", "in", names or [""]])

	# "levels" (the page's Programme filter): CLAT Programme names
	picked = _pick(f.get("levels"), set(_programmes()), "levels")
	if picked:
		out.append([CANDIDATE, "clat_programme", "in", picked])
	for key, field in (
		("categories", "allotted_category"),
		("genders", "gender"),
		("statuses", "status"),
	):
		picked = _pick(f.get(key), _options(field), key)
		if picked:
			out.append([CANDIDATE, field, "in", picked])
	return out


def _programmes() -> list[str]:
	# programme names only (labels for the filter); access to candidates is checked by the callers
	return frappe.get_all("CLAT Programme", order_by="creation asc", pluck="name")


def _card_filters(key: str, base: list) -> list:
	if key not in CARDS:
		frappe.throw(_("Unknown card"))
	extra = CARDS[key][1]
	extra = extra() if callable(extra) else extra
	return base + [[CANDIDATE, k, *(v if isinstance(v, list) else ["=", v])] for k, v in extra.items()]


def _bucket_filters(extra) -> list:
	"""Drilldown narrowing sent back by the page: only GROUP_FIELDS, '' = not set."""
	extra = _parse(extra)
	out = []
	for field, value in (extra.get("group") or {}).items():
		if field not in GROUP_FIELDS:
			frappe.throw(_("Unknown breakdown"))
		value = "" if value is None else str(value)
		out.append([CANDIDATE, field, "is", "not set"] if value == "" else [CANDIDATE, field, "=", value])
	return out


def _count(filters) -> int:
	rows = frappe.get_list(CANDIDATE, filters=filters, fields=[{"COUNT": "name", "as": "n"}])
	return int(rows[0].n or 0) if rows else 0


def _sum(filters, field) -> float:
	rows = frappe.get_list(CANDIDATE, filters=filters, fields=[{"SUM": field, "as": "s"}])
	return flt(rows[0].s) if rows else 0.0


def _check():
	frappe.has_permission(CANDIDATE, "read", throw=True)


# ── endpoints ────────────────────────────────────────────────────────────────
@frappe.whitelist(methods=["GET"])
def get_meta():
	_check()
	rounds = _readable_rounds()
	opt = lambda vals, labels=None: [{"value": v, "label": (labels or {}).get(v, v)} for v in vals]  # noqa: E731
	return {
		"options": {
			"rounds": [
				{"value": r.name, "label": r.name + ("" if r.status == "Active" else f" ({_(r.status)})")}
				for r in rounds
			],
			"levels": opt(_programmes()),
			"years": opt(sorted({str(r.clat_year) for r in rounds if r.clat_year}, reverse=True)),
			"categories": opt(_options("allotted_category")),
			"genders": opt(_options("gender")),
			"statuses": opt(_options("status")),
		},
		"cards": {
			k: {"key": k, "label": _(v[0]), "guide": _(v[2]), "tone": v[3], "money": bool(v[4])}
			for k, v in CARDS.items()
		},
		"headline": HEADLINE,
		"board": [
			{**s, "title": _(s["title"]), "tiles": [{**t, "title": _(t["title"])} for t in s["tiles"]]}
			for s in BOARD
		],
		"actions": [{"card": c, "action": a} for c, a in ACTIONS],
		"groups": {k: _(v) for k, v in GROUP_FIELDS.items()},
	}


@frappe.whitelist(methods=["GET"])
def get_dashboard(filters: str | None = None):
	_check()
	base = _base(filters)
	keys = (
		set(HEADLINE) | {c for s in BOARD for t in s["tiles"] for c in t["cards"]} | {c for c, _a in ACTIONS}
	)
	cards = {}
	for key in keys:
		cf = _card_filters(key, base)
		money = CARDS[key][4]
		cards[key] = {"total": _count(cf), "amount": _sum(cf, money) if money else None}

	f = _parse(filters)
	one_round = f.get("rounds")[0] if len(f.get("rounds") or []) == 1 else None
	round_doc = frappe.get_cached_doc(ROUND, one_round) if one_round else None
	dates = _dates(round_doc, base)
	return {
		"cards": cards,
		"alltime": _count([]),
		"updated": now_datetime().strftime("%H:%M"),
		"round": one_round,
		"phase": _current_phase(round_doc),
		"next_date": next((d for d in dates if not d["passed"]), None),
		"dates": dates,
		"rounds": _rounds_overview(base),
	}


@frappe.whitelist(methods=["GET"])
def get_funnel(filters: str | None = None):
	"""Admission Funnel tab: every headline step split by round, allotted category and gender,
	plus the profile of the candidates in scope."""
	_check()
	base = _base(filters)
	steps = [k for k in HEADLINE if k != "closed"] + ["closed"]

	def split(field):
		out = {}
		for key in steps:
			rows = frappe.get_list(
				CANDIDATE,
				filters=_card_filters(key, base),
				fields=[field, {"COUNT": "name", "as": "n"}],
				group_by=field,
			)
			for r in rows:
				out.setdefault(r.get(field) or "", {})[key] = r.n
		return out

	def profile(field, limit=None):
		rows = frappe.get_list(
			CANDIDATE, filters=base, fields=[field, {"COUNT": "name", "as": "n"}], group_by=field
		)
		rows = sorted(({"value": r.get(field) or "", "n": r.n} for r in rows), key=lambda x: -x["n"])
		return rows[:limit] if limit else rows

	return {
		"steps": steps,
		"by_round": split("admission_round"),
		"by_category": split("allotted_category"),
		"by_gender": split("gender"),
		"profile": {
			"status": profile("status"),
			"category": profile("category"),
			"gender": profile("gender"),
			"state": profile("state", 10),
			"hostel_required": profile("hostel_required"),
		},
	}


def _table_args(filters, card, extra, search, sort, order):
	base = _base(filters)
	flt_ = _card_filters(card or "total", base) + _bucket_filters(extra)
	or_filters = None
	search = (search or "").strip()[:100]
	if search:
		or_filters = [[CANDIDATE, f, "like", f"%{search}%"] for f in SEARCH_FIELDS]
	sort = sort if sort in SORTABLE else "creation"
	order = "asc" if order == "asc" else "desc"
	return flt_, or_filters, sort, order


@frappe.whitelist(methods=["GET"])
def get_table(
	filters: str | None = None,
	card: str | None = None,
	extra: str | None = None,
	search: str | None = None,
	sort: str | None = None,
	order: str | None = None,
	page: int = 1,
	page_size: int = 50,
):
	_check()
	flt_, or_filters, sort, order = _table_args(filters, card, extra, search, sort, order)
	page = max(1, cint(page))
	page_size = cint(page_size) if cint(page_size) in (25, 50, 100, 250) else 50
	fields = [c["field"] for c in COLUMNS]
	rows = frappe.get_list(
		CANDIDATE,
		filters=flt_,
		or_filters=or_filters,
		fields=fields,
		order_by=f"{sort} {order}, name asc",
		limit_start=(page - 1) * page_size,
		limit_page_length=page_size,
	)
	total = frappe.get_list(
		CANDIDATE, filters=flt_, or_filters=or_filters, fields=[{"COUNT": "name", "as": "n"}]
	)
	return {
		"route": None if or_filters else _route(flt_),
		"columns": [{**c, "label": _(c["label"])} for c in COLUMNS],
		"rows": rows,
		"total": int(total[0].n or 0) if total else 0,
		"page": page,
		"page_size": page_size,
		"sort": sort,
		"order": order,
	}


def _route(flist: list) -> dict | None:
	"""The same filters as list-view route options, or None when the list view cannot express
	them (one field filtered twice)."""
	out = {}
	for _dt, field, op, val in flist:
		if field == "creation" and field in out and out[field][0] == ">=":
			out[field] = ["Between", [out[field][1], str(add_days(getdate(val), -1))]]
		elif field in out:
			return None
		else:
			out[field] = [op, val]
	return out


def _safe_cell(v):
	"""Block spreadsheet formula injection."""
	if v is None:
		return ""
	s = str(v)
	return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


@frappe.whitelist(methods=["GET"])
def export_table(
	filters: str | None = None,
	card: str | None = None,
	extra: str | None = None,
	search: str | None = None,
	sort: str | None = None,
	order: str | None = None,
):
	_check()
	frappe.has_permission(CANDIDATE, "export", throw=True)
	flt_, or_filters, sort, order = _table_args(filters, card, extra, search, sort, order)
	cols = [c for c in COLUMNS] + [
		{"field": "mobile", "label": "Mobile"},
		{"field": "clat_programme", "label": "Programme"},
		{"field": "gender", "label": "Gender"},
		{"field": "net_fee_payable", "label": "Net fee payable"},
		{"field": "student", "label": "Student"},
	]
	rows = frappe.get_list(
		CANDIDATE,
		filters=flt_,
		or_filters=or_filters,
		fields=[c["field"] for c in cols],
		order_by=f"{sort} {order}, name asc",
		limit_page_length=EXPORT_CAP,
	)
	buf = io.StringIO()
	w = csv.writer(buf)
	w.writerow([_(c["label"]) for c in cols])
	for r in rows:
		w.writerow([_safe_cell(r.get(c["field"])) for c in cols])
	if len(rows) >= EXPORT_CAP:
		w.writerow([_("Only the first {0} rows were exported. Narrow the filters.").format(EXPORT_CAP)])
	label = CARDS.get(card or "total", CARDS["total"])[0]
	frappe.response["type"] = "download"
	frappe.response["filename"] = f"CLAT {label} {today()}.csv"
	frappe.response["filecontent"] = buf.getvalue()


@frappe.whitelist(methods=["GET"])
def get_money_by_round(filters: str | None = None):
	"""University Fee collected / due and financial aid, per round, for the applied filters."""
	_check()
	base = _base(filters)
	out = {}
	for key in ("fee_paid", "fee_pending", "fa_approved"):
		money = CARDS[key][4]
		rows = frappe.get_list(
			CANDIDATE,
			filters=_card_filters(key, base),
			fields=["admission_round", {"COUNT": "name", "as": "n"}, {"SUM": money, "as": "amount"}],
			group_by="admission_round",
		)
		for r in rows:
			out.setdefault(r.admission_round or "", {"round": r.admission_round or ""})[key] = {
				"n": r.n,
				"amount": flt(r.amount),
			}
	return sorted(out.values(), key=lambda x: -(x.get("fee_paid") or {}).get("amount", 0))


@frappe.whitelist(methods=["GET"])
def get_timeline(name: str):
	"""One candidate, allotment to enrolment, from the dates the process records on the record."""
	_check()
	if not isinstance(name, str) or not frappe.db.exists(CANDIDATE, name):
		frappe.throw(_("Candidate not found"))
	doc = frappe.get_doc(CANDIDATE, name)
	doc.check_permission("read")

	events = []

	def add(when, kind, title, meta=None, tone=None):
		if when:
			events.append(
				{"when": str(get_datetime(when)), "kind": kind, "title": _(title), "meta": meta, "tone": tone}
			)

	add(
		doc.creation,
		"allotment",
		"Allotted by the Consortium",
		_("Rank {0} · {1}").format(doc.clat_rank or "—", doc.allotted_category or "—"),
	)
	add(doc.confirmation_fee_paid_on, "fee", "Consortium Confirmation Fee paid", tone="good")
	add(doc.form_mail_sent_on, "mail", "Admission form mail sent")
	add(doc.form_reminder_sent_on, "mail", "Form reminder sent")
	add(doc.form_submitted_on, "form", "Admission form submitted", tone="good")
	add(doc.form_received_mail_sent_on, "mail", "Form received mail sent")
	add(doc.interview_mail_sent_on, "mail", "Interview mail sent", doc.interview_time)
	if doc.interview_date:
		add(
			doc.interview_date,
			"verification",
			"Online verification interview",
			doc.interview_status or doc.interview_time,
		)
	add(doc.deficiency_mail_sent_on, "mail", "Correction mail sent", doc.deficiency_details, tone="bad")
	add(doc.corrections_received_mail_sent_on, "mail", "Corrections received mail sent")
	if doc.verified_on:
		add(
			doc.verified_on,
			"verification",
			"Verification: " + (doc.document_verification_status or ""),
			doc.verified_by,
			tone="good" if doc.document_verification_status == "Verified" else "bad",
		)
	add(doc.acceptance_mail_sent_on, "mail", "Provisional acceptance mail sent", tone="good")
	add(doc.fee_mail_sent_on, "mail", "Fee payment link sent")
	add(doc.fee_reminder_sent_on, "mail", "Fee reminder sent")
	if doc.fee_paid_on:
		add(
			doc.fee_paid_on,
			"fee",
			"University Fee paid",
			f"{frappe.format_value(doc.fee_paid_amount, {'fieldtype': 'Currency', 'options': 'INR'})} · {doc.payment_mode or ''}",
			tone="good",
		)
	add(doc.fee_received_mail_sent_on, "mail", "Fee received mail sent")
	add(doc.reporting_mail_sent_on, "mail", "Reporting day mail sent")
	if doc.reported_on:
		add(
			doc.reported_on,
			"reporting",
			"Reported on campus",
			_("Originals verified") if doc.originals_verified else _("Originals not verified"),
			tone="good" if doc.originals_verified else None,
		)
	add(doc.class_xii_received_on, "reporting", "Class XII marksheet received", tone="good")
	add(doc.xii_reminder_sent_on, "mail", "Class XII reminder sent")
	if doc.student and frappe.has_permission("Student Master", "read", doc=doc.student):
		add(
			frappe.db.get_value("Student Master", doc.student, "creation"),
			"enrolment",
			"Student Master created",
			doc.student,
			tone="good",
		)
	add(doc.cancelled_on, "closed", doc.status or "Cancelled", doc.cancellation_reason, tone="bad")
	add(doc.cancellation_mail_sent_on, "mail", "Cancellation mail sent", tone="bad")
	events.sort(key=lambda e: e["when"])

	closed = doc.status in CLOSED
	steps = [
		("Allotted", True),
		("Form submitted", bool(doc.form_submitted_on)),
		("Verified", doc.document_verification_status == "Verified"),
		("Fee paid", doc.university_fee_status == "Paid"),
		("Reported", bool(doc.originals_verified)),
		("Student created", bool(doc.student)),
	]
	journey = [{"label": _(label), "done": done} for label, done in steps]
	if closed:
		journey.append({"label": _(doc.status), "done": True, "bad": True})

	return {
		"head": {
			"name": doc.candidate_name,
			"id": doc.name,
			"round": doc.admission_round,
			"level": doc.programme_level,
			"programme": doc.clat_programme,
			"status": doc.status,
			"rank": doc.clat_rank,
			"category": doc.allotted_category,
			"email": doc.email,
			"student": doc.student,
			"fee_status": doc.university_fee_status,
			"verification": doc.document_verification_status,
			"days": (getdate(today()) - getdate(doc.creation)).days,
		},
		"journey": journey,
		"events": events,
	}


# ── helpers kept from the first version ──────────────────────────────────────
def _current_phase(round_doc):
	if not round_doc:
		return None
	now = now_datetime()
	for start, end, label in PHASES:
		s, e = round_doc.get(start), round_doc.get(end)
		if not (s and e):
			continue
		end_dt = get_datetime(e)
		if round_doc.meta.get_field(end).fieldtype == "Date":
			end_dt += timedelta(days=1)  # a date-only end lasts the whole day
		if get_datetime(s) <= now < end_dt:
			return _(label)
	return None


def _dates(round_doc, base) -> list[dict]:
	"""Key dates of the selected round; otherwise the upcoming dates of the Active rounds in scope."""
	if round_doc:
		docs = [round_doc]
	else:
		in_scope = {
			r.admission_round
			for r in frappe.get_list(
				CANDIDATE, filters=base, fields=["admission_round"], group_by="admission_round"
			)
		}
		names = [
			n
			for n in frappe.get_list(ROUND, filters={"status": "Active"}, pluck="name", limit_page_length=50)
			if n in in_scope or not base
		]
		docs = [frappe.get_cached_doc(ROUND, n) for n in names[:20]]
	now = now_datetime()
	out = []
	for doc in docs:
		for field, label in ROUND_DATES:
			v = doc.get(field)
			if not v:
				continue
			is_dt = doc.meta.get_field(field).fieldtype == "Datetime"
			passed = get_datetime(v) < now if is_dt else getdate(v) < getdate(today())
			if not round_doc and passed:
				continue
			out.append(
				{
					"label": _(label),
					"round": None if round_doc else doc.name,
					"value": str(v),
					"passed": passed,
					"days": (getdate(v) - getdate(today())).days,
				}
			)
	out.sort(key=lambda d: get_datetime(d["value"]))
	return out if round_doc else out[:8]


def _rounds_overview(base) -> list[dict]:
	"""One row per readable round with candidates in scope (or none yet): stage counts, fee collected."""
	rounds = frappe.get_list(
		ROUND,
		fields=[
			"name",
			"status",
			"clat_programme",
			"allotment_list",
			"clat_year",
			"fee_deadline",
			"reporting_date",
		],
		order_by="clat_year desc, creation desc",
		limit_page_length=100,
	)
	counts = {}
	for key in ("total", "form_submitted", "verified", "fee_paid", "student_created", "closed"):
		for r in frappe.get_list(
			CANDIDATE,
			filters=_card_filters(key, base),
			fields=["admission_round", {"COUNT": "name", "as": "n"}],
			group_by="admission_round",
		):
			counts.setdefault(r.admission_round, {})[key] = r.n
	money = {
		r.admission_round: flt(r.amount)
		for r in frappe.get_list(
			CANDIDATE,
			filters=_card_filters("fee_paid", base),
			fields=["admission_round", {"SUM": "fee_paid_amount", "as": "amount"}],
			group_by="admission_round",
		)
	}
	scoped = bool(base)  # with page filters, list only the rounds that have candidates in scope
	out = []
	for r in rounds:
		c = counts.get(r.name, {})
		if scoped and not c:
			continue
		out.append(
			{
				**r,
				**{
					k: c.get(k, 0)
					for k in ("total", "form_submitted", "verified", "fee_paid", "student_created", "closed")
				},
				"collected": money.get(r.name, 0),
			}
		)
	return out
