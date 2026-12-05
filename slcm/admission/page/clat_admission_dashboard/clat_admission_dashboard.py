# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""CLAT Admission Dashboard.

One call returns every block for the applied filters (round, programme level): KPIs, the admission
funnel, what needs action, key dates, fees, categories and the all-rounds table. Every count is a
permission-aware frappe.get_list, and every number carries the list filters that reproduce it.
"""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, getdate, now_datetime, today

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"
LEVELS = ("", "UG", "PG")
CLOSED = ["Withdrawn", "Cancelled", "Rejected"]
PAID_OR_LATER = ["Fee Paid", "Admission Confirmed", "Enrolled"]

# Process order, used for "current phase" in the header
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
OVERVIEW_BUCKETS = {
	"form": ("Allotted", "Form Sent"),
	"verification": ("Form Submitted", "Interview Scheduled", "Documents Deficient"),
	"fee": ("Provisionally Accepted", "Fee Pending"),
	"paid": ("Fee Paid", "Admission Confirmed"),
	"enrolled": ("Enrolled",),
	"closed": tuple(CLOSED),
}


def _count(filters) -> int:
	rows = frappe.get_list(CANDIDATE, filters=filters, fields=[{"COUNT": "name", "as": "n"}])
	return int(rows[0].n or 0) if rows else 0


def _sum(filters, field) -> float:
	rows = frappe.get_list(CANDIDATE, filters=filters, fields=[{"SUM": field, "as": "s"}])
	return flt(rows[0].s) if rows else 0.0


def _money(v) -> str:
	return frappe.format_value(flt(v), {"fieldtype": "Currency", "options": "INR"})


@frappe.whitelist()
def get_filter_options():
	frappe.has_permission(CANDIDATE, "read", throw=True)
	rounds = frappe.get_list(
		ROUND,
		fields=["name", "status", "programme_level", "clat_year"],
		order_by="creation desc",
		limit_page_length=200,
	)
	# the dashboard opens on all rounds: an admin sees every list at once and narrows from there
	return {"rounds": rounds, "default_round": ""}


@frappe.whitelist()
def get_dashboard(admission_round: str | None = None, programme_level: str | None = None):
	frappe.has_permission(CANDIDATE, "read", throw=True)
	programme_level = programme_level or ""
	if programme_level not in LEVELS:
		frappe.throw(_("Invalid programme level"))

	base = {}
	round_doc = None
	if admission_round:
		if not frappe.db.exists(ROUND, admission_round):
			frappe.throw(_("Round not found"))
		frappe.has_permission(ROUND, "read", doc=admission_round, throw=True)
		base["admission_round"] = admission_round
		round_doc = frappe.get_cached_doc(ROUND, admission_round)
	if programme_level:
		base["programme_level"] = programme_level

	def f(extra=None):
		return {**base, **(extra or {})}

	total = _count(base)
	closed = _count(f({"status": ["in", CLOSED]}))
	active = total - closed
	submitted = _count(f({"form_submitted_on": ["is", "set"]}))
	verified = _count(f({"document_verification_status": "Verified"}))
	deficient = _count(f({"status": "Documents Deficient"}))
	paid = _count(f({"university_fee_status": "Paid"}))
	reported = _count(f({"originals_verified": 1}))
	enrolled = _count(f({"student": ["is", "set"]}))
	collected = _sum(f({"university_fee_status": "Paid"}), "fee_paid_amount")

	actions = _needs_action(f, round_doc)
	open_actions = [a for a in actions if a["count"]]
	pending = sum(a["count"] for a in open_actions)
	dates = _dates(round_doc, programme_level)

	return {
		"scope": {
			"round": round_doc.name if round_doc else None,
			"round_status": round_doc.status if round_doc else None,
			"level": programme_level,
			"total": total,
			"phase": _current_phase(round_doc),
			"next_date": next((d for d in dates if not d["passed"]), None),
			"updated": now_datetime(),
		},
		"kpis": [
			{
				"label": _("Candidates allotted"),
				"value": total,
				"note": _("{0} active · {1} closed").format(active, closed),
				"filters": f(),
			},
			{
				"label": _("Forms submitted"),
				"value": submitted,
				"of": active,
				"note": _("of {0} active").format(active),
				"filters": f({"form_submitted_on": ["is", "set"]}),
			},
			{
				"label": _("Documents verified"),
				"value": verified,
				"of": submitted,
				"note": _("{0} deficient").format(deficient)
				if deficient
				else _("of {0} submitted").format(submitted),
				"filters": f({"document_verification_status": "Verified"}),
			},
			{
				"label": _("University Fee paid"),
				"value": paid,
				"of": verified,
				"note": _("{0} collected").format(_money(collected)),
				"filters": f({"university_fee_status": "Paid"}),
			},
			{
				"label": _("Admission confirmed"),
				"value": reported,
				"of": paid,
				"note": _("{0} students created").format(enrolled),
				"filters": f({"originals_verified": 1}),
			},
			{
				"label": _("Needs action"),
				"value": pending,
				"attention": pending > 0,
				"note": _("across {0} steps").format(len(open_actions)) if pending else _("all caught up"),
				"filters": None,
			},
		],
		"funnel": [
			{"label": _("Allotted"), "value": total, "filters": f()},
			{
				"label": _("Form submitted"),
				"value": submitted,
				"filters": f({"form_submitted_on": ["is", "set"]}),
			},
			{
				"label": _("Documents verified"),
				"value": verified,
				"filters": f({"document_verification_status": "Verified"}),
			},
			{
				"label": _("University Fee paid"),
				"value": paid,
				"filters": f({"university_fee_status": "Paid"}),
			},
			{"label": _("Reported on campus"), "value": reported, "filters": f({"originals_verified": 1})},
			{"label": _("Student created"), "value": enrolled, "filters": f({"student": ["is", "set"]})},
		],
		"closed": [
			{"label": _(s), "value": _count(f({"status": s})), "filters": f({"status": s})} for s in CLOSED
		],
		"actions": open_actions,
		"dates": dates,
		"fees": {
			"collected": collected,
			"due": _sum(f({"status": "Fee Pending"}), "net_fee_payable"),
			"paid_count": paid,
			"due_count": _count(f({"status": "Fee Pending"})),
			"overdue_count": _count(f({"status": "Fee Pending", "university_fee_status": "Overdue"})),
			"online": _count(f({"university_fee_status": "Paid", "payment_mode": "Online"})),
			"offline": _count(f({"university_fee_status": "Paid", "payment_mode": "Offline"})),
			"confirmation_paid": _count(f({"confirmation_fee_paid": 1})),
			"filters_due": f({"status": "Fee Pending"}),
			"filters_paid": f({"university_fee_status": "Paid"}),
			"filters_overdue": f({"status": "Fee Pending", "university_fee_status": "Overdue"}),
		},
		"categories": _categories(base),
		"rounds_overview": _rounds_overview(programme_level) if not admission_round else [],
	}


def _needs_action(f, round_doc) -> list[dict]:
	"""What the office has to do next, in process order. `action` is a round stage action when one
	round is selected (the page runs it on that round); otherwise the item only opens the list."""
	form_late = bool(
		round_doc and round_doc.form_deadline and now_datetime() > get_datetime(round_doc.form_deadline)
	)
	items = [
		(
			"send_form",
			_("Send the admission form"),
			_("Imported, form mail not sent"),
			{"status": "Allotted"},
			False,
		),
		(
			None,
			_("Forms not submitted after the deadline") if form_late else _("Forms not yet submitted"),
			_("Follow up, or tick 'Open for corrections' to allow a late form")
			if form_late
			else _("Waiting for candidates, within the deadline"),
			{"status": "Form Sent"},
			form_late,
		),
		(
			"assign_slots",
			_("Assign interview slots"),
			_("Submitted, no interview yet"),
			{
				"status": ["in", ["Form Submitted", "Documents Deficient"]],
				"interview_date": ["is", "not set"],
			},
			False,
		),
		(
			None,
			_("Record verification"),
			_("Interview date reached, result not recorded"),
			{"status": "Interview Scheduled", "interview_date": ["<=", today()]},
			False,
		),
		(
			None,
			_("Waiting for corrections"),
			_("Deficiency mail sent"),
			{"status": "Documents Deficient"},
			False,
		),
		(
			"send_fee_link",
			_("Send the fee payment link"),
			_("Provisionally accepted"),
			{"status": "Provisionally Accepted"},
			False,
		),
		(
			None,
			_("Fee overdue"),
			_("Past the fee deadline: follow up or cancel"),
			{"status": "Fee Pending", "university_fee_status": "Overdue"},
			True,
		),
		(
			"send_reporting_mail",
			_("Send the reporting day mail"),
			_("Fee paid, mail not sent"),
			{
				"status": ["in", ["Fee Paid", "Admission Confirmed"]],
				"reporting_mail_sent_on": ["is", "not set"],
			},
			False,
		),
		(
			"create_student",
			_("Create Student Master"),
			_("Admission confirmed, no student yet"),
			{"status": "Admission Confirmed", "student": ["is", "not set"]},
			False,
		),
		(
			None,
			_("Class XII marksheet pending"),
			_("Annexure-I declaration cases"),
			{"class_xii_compliance": "Pending", "status": ["in", PAID_OR_LATER]},
			False,
		),
	]
	out = []
	for action, title, hint, extra, urgent in items:
		filters = f(extra)
		out.append(
			{
				"title": title,
				"hint": hint,
				"count": _count(filters),
				"filters": filters,
				"action": action if round_doc else None,
				"urgent": urgent,
			}
		)
	return out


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


def _dates(round_doc, programme_level) -> list[dict]:
	"""Key dates of the selected round; with all rounds, the upcoming dates of every Active round."""
	if round_doc:
		docs = [round_doc]
	else:
		filters = {"status": "Active"}
		if programme_level:
			filters["programme_level"] = programme_level
		names = frappe.get_list(ROUND, filters=filters, pluck="name", limit_page_length=20)
		docs = [frappe.get_cached_doc(ROUND, n) for n in names]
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
					"value": v,
					"is_datetime": is_dt,
					"passed": passed,
					"days": (getdate(v) - getdate(today())).days,
				}
			)
	out.sort(key=lambda d: get_datetime(d["value"]))
	return out if round_doc else out[:8]


def _categories(base) -> list[dict]:
	rows = frappe.get_list(
		CANDIDATE,
		filters=base,
		fields=["allotted_category", "status", {"COUNT": "name", "as": "n"}],
		group_by="allotted_category, status",
	)
	accepted = {"Provisionally Accepted", "Fee Pending", *PAID_OR_LATER}
	cats = {}
	for r in rows:
		key = r.allotted_category or ""
		row = cats.setdefault(key, {"category": key, "total": 0, "accepted": 0, "paid": 0, "closed": 0})
		row["total"] += r.n
		row["accepted"] += r.n if r.status in accepted else 0
		row["paid"] += r.n if r.status in PAID_OR_LATER else 0
		row["closed"] += r.n if r.status in CLOSED else 0
	return sorted(cats.values(), key=lambda x: -x["total"])


def _rounds_overview(programme_level: str) -> list[dict]:
	"""One row per round the user can read: where its candidates stand and the fee collected."""
	round_filters = {"programme_level": programme_level} if programme_level else {}
	rounds = frappe.get_list(
		ROUND,
		filters=round_filters,
		fields=[
			"name",
			"status",
			"programme_level",
			"allotment_list",
			"clat_year",
			"form_deadline",
			"fee_deadline",
			"reporting_date",
		],
		order_by="clat_year desc, creation desc",
		limit_page_length=100,
	)
	if not rounds:
		return []
	names = [r.name for r in rounds]
	counts = frappe.get_list(
		CANDIDATE,
		filters={"admission_round": ["in", names]},
		fields=["admission_round", "status", {"COUNT": "name", "as": "n"}],
		group_by="admission_round, status",
	)
	money = frappe.get_list(
		CANDIDATE,
		filters={"admission_round": ["in", names], "university_fee_status": "Paid"},
		fields=["admission_round", {"SUM": "fee_paid_amount", "as": "amount"}],
		group_by="admission_round",
	)
	paid_amount = {m.admission_round: flt(m.amount) for m in money}
	out = []
	for r in rounds:
		row = {**r, "total": 0, "collected": paid_amount.get(r.name, 0), **{k: 0 for k in OVERVIEW_BUCKETS}}
		for c in counts:
			if c.admission_round != r.name:
				continue
			row["total"] += c.n
			for bucket, statuses in OVERVIEW_BUCKETS.items():
				if c.status in statuses:
					row[bucket] += c.n
		out.append(row)
	return out
