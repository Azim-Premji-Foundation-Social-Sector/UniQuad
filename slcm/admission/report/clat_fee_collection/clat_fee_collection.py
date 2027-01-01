"""CLAT Fee Collection: every CLAT University Fee payment attempt in the format Finance finalised for
NLSAT (NLSAT Fee Collection Report): online (Razorpay, SLCM Payment Request) and offline (bank
transfer details accepted by the office)."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from slcm.admission.clat import CANDIDATE, filter_values
from slcm.admission.report.nlsat_fee_collection_report.nlsat_fee_collection_report import (
	NOT_SETTLED,
	get_columns,
	get_summary,
)

FEE_COMPONENT = "University Fee"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = get_columns(include_student_id=True)
	for c in columns:
		if c["fieldname"] == "application_number":
			# CLAT candidates have no Applicant record: the CLAT Admit Card number identifies them
			c.update(label=_("CLAT Admit Card Number"), fieldtype="Data")
			c.pop("options", None)
	columns.append(
		{
			"label": _("Round"),
			"fieldname": "admission_round",
			"fieldtype": "Link",
			"options": "CLAT Admission Round",
			"width": 200,
		}
	)
	data = _online(filters) + _offline(filters)
	data.sort(key=lambda r: str(r.payment_date or r.get("created") or ""), reverse=True)
	for i, r in enumerate(data, 1):
		r["sl_no"] = i
	columns.insert(0, {"label": _("Sl. No."), "fieldname": "sl_no", "fieldtype": "Int", "width": 70})
	return columns, data, None, None, get_summary(data)


def _candidates(filters, extra=None):
	"""Permission-aware: only candidates the user may read."""
	cond = dict(extra or {})
	# programme_level: older saved filters
	for field in ("admission_round", "clat_programme", "programme_level"):
		if values := filter_values(filters.get(field)):
			cond[field] = ["in", values]
	rows = frappe.get_list(
		CANDIDATE,
		filters=cond,
		fields=[
			"name",
			"admit_card_number",
			"candidate_name",
			"mobile",
			"programme",
			"admission_round",
			"student",
			"receipt_number",
			"fee_paid_amount",
			"fee_paid_on",
			"payment_reference",
			"payment_bank",
		],
		limit_page_length=0,
	)
	return {r.name: r for r in rows}


def _student_ids(cands):
	names = [c.student for c in cands if c.student]
	if not names:
		return {}
	return {
		s.name: s.registration_id or s.name
		for s in frappe.get_list(
			"Student Master", filters={"name": ["in", names]}, fields=["name", "registration_id"]
		)
	}


def _in_range(d, filters):
	if not d:
		return not (filters.from_date or filters.to_date)
	d = getdate(d)
	return (not filters.from_date or d >= getdate(filters.from_date)) and (
		not filters.to_date or d <= getdate(filters.to_date)
	)


def _row(c, sid, **kw):
	return frappe._dict(
		student_id=sid.get(c.student, ""),
		application_number=c.admit_card_number,
		student_name=c.candidate_name,
		phone=c.mobile,
		programme=c.programme,
		admission_round=c.admission_round,
		fee_component=FEE_COMPONENT,
		department="",
		**kw,
	)


def _online(filters):
	cands = _candidates(filters)
	if not cands:
		return []
	cond = {"reference_doctype": CANDIDATE, "reference_name": ["in", list(cands)], "docstatus": ["<", 2]}
	if statuses := filter_values(filters.status):
		cond["status"] = ["in", statuses]
	# the payment attempts of the candidates this user may read (the candidate list above is
	# permission-aware); office users need not hold a role on SLCM Payment Request itself
	reqs = frappe.get_all(
		"SLCM Payment Request",
		filters=cond,
		fields=[
			"name",
			"reference_name",
			"amount",
			"status",
			"paid_on",
			"creation",
			"settlement_date",
			"settlement_status",
			"razorpay_payment_id",
			"transaction_id",
			"razorpay_order_id",
		],
		limit_page_length=0,
	)
	sid = _student_ids(cands.values())
	out = []
	settlements = filter_values(filters.settlement_status)
	date_on_settlement = filters.date_based_on == "Settlement Date"
	for pr in reqs:
		if not _in_range(pr.settlement_date if date_on_settlement else (pr.paid_on or pr.creation), filters):
			continue
		if settlements and not any(_settlement_match(pr, s) for s in settlements):
			continue
		c = cands[pr.reference_name]
		paid = pr.status == "Paid"
		settlement = (
			"Settled" if pr.settlement_status == "processed" else pr.settlement_status
		) or NOT_SETTLED
		out.append(
			_row(
				c,
				sid,
				amount_paid=flt(pr.amount) if paid else 0,
				payment_date=pr.paid_on,
				created=pr.creation,
				settlement_date=pr.settlement_date,
				reference_number=pr.razorpay_payment_id or pr.transaction_id or pr.razorpay_order_id or "",
				remarks=_("University Fee for {0}").format(c.programme or "")
				+ (f" (receipt {c.receipt_number})" if paid and c.receipt_number else ""),
				description="online",
				payment_status=pr.status,
				settlement_status=settlement if paid else "",
				payment_request=pr.name,
			)
		)
	return out


def _offline(filters):
	"""Bank transfers the office accepted: the fee is booked on the candidate as Offline."""
	if filters.status and "Paid" not in filter_values(filters.status):
		return []
	if filters.settlement_status and "Settled" not in filter_values(filters.settlement_status):
		return []
	cands = _candidates(filters, {"university_fee_status": "Paid", "payment_mode": "Offline"})
	sid = _student_ids(cands.values())
	out = []
	for c in cands.values():
		if not _in_range(c.fee_paid_on, filters):
			continue
		out.append(
			_row(
				c,
				sid,
				amount_paid=flt(c.fee_paid_amount),
				payment_date=c.fee_paid_on,
				settlement_date=c.fee_paid_on,  # credited to the University's account directly
				reference_number=c.payment_reference or "",
				remarks=_("University Fee for {0} (receipt {1}){2}").format(
					c.programme or "",
					c.receipt_number or "-",
					f", {c.payment_bank}" if c.payment_bank else "",
				),
				description="offline",
				payment_status="Paid",
				settlement_status="Settled",
				payment_request=None,
			)
		)
	return out


def _settlement_match(pr, wanted):
	state = "Settled" if pr.settlement_status in ("Settled", "processed") else (pr.settlement_status or "")
	if wanted == NOT_SETTLED:
		return state in ("", "Pending")
	return state == wanted
