"""University Fee of CLAT candidates by fee component: what is due, what was adjusted (fees paid to
CLAT, University Financial Aid waivers), what was collected and what is still outstanding.

Adjustments follow Finance's receipt (as in CLAT Outstanding Fee): the fees paid to CLAT and the
tuition waiver come off the Tuition and Facilities Fee, the housing waiver off the Housing Fee.
A candidate whose University Fee is Paid counts as collected on every component. Part payments by
bank transfer are not split by component, so they are shown on a line of their own."""

import frappe
from frappe import _
from frappe.utils import flt

from slcm.admission.clat import CANDIDATE, CLOSED_STATUSES, filter_values

COMPONENTS = (
	("admission_fee", "Admission Fee"),
	("tuition_fee", "Tuition and Facilities Fee"),
	("housing_fee", "Housing Fee"),
	("refundable_deposit", "Refundable Deposit"),
)
# the fee and its adjustments, as on the candidate
FIELDS = (
	"admission_fee",
	"tuition_fee",
	"housing_fee",
	"refundable_deposit",
	"less_counselling_fee",
	"less_confirmation_fee",
	"less_aid_tuition_fee",
	"less_aid_housing_fee",
	"offline_received",
)
AMOUNTS = ("gross", "clat_fees", "waiver", "net", "collected", "outstanding")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {"status": ["not in", CLOSED_STATUSES], "total_fee": [">", 0]}
	if programmes := filter_values(filters.clat_programme):
		conditions["clat_programme"] = ["in", programmes]
	# permission-aware: a user sees only the candidates they may read
	cands = frappe.get_list(
		CANDIDATE,
		filters=conditions,
		fields=["name", "university_fee_status", *FIELDS],
		limit=0,
	)
	return columns(), build_rows(cands), None, None, summary(cands)


def _split(c) -> dict:
	"""One candidate's fee per component: (gross, fees paid to CLAT, waiver)."""
	return {
		"admission_fee": (flt(c.admission_fee), 0, 0),
		"tuition_fee": (
			flt(c.tuition_fee),
			flt(c.less_counselling_fee) + flt(c.less_confirmation_fee),
			flt(c.less_aid_tuition_fee),
		),
		"housing_fee": (flt(c.housing_fee), 0, flt(c.less_aid_housing_fee)),
		"refundable_deposit": (flt(c.refundable_deposit), 0, 0),
	}


def build_rows(cands) -> list[dict]:
	rows = {
		f: {"component": _(label), "candidates": 0, **dict.fromkeys(AMOUNTS, 0.0)} for f, label in COMPONENTS
	}
	part_paid = 0.0
	for c in cands:
		paid = c.university_fee_status == "Paid"
		for f, (gross, clat_fees, waiver) in _split(c).items():
			if not gross:
				continue
			r = rows[f]
			net = max(gross - clat_fees - waiver, 0)
			r["candidates"] += 1
			r["gross"] += gross
			r["clat_fees"] += clat_fees
			r["waiver"] += waiver
			r["net"] += net
			r["collected" if paid else "outstanding"] += net
		if not paid:
			part_paid += flt(c.offline_received)

	data = list(rows.values())
	if part_paid:
		data.append(
			{
				"component": _("Part payments by bank transfer (not split by component)"),
				"collected": part_paid,
				"outstanding": -part_paid,
			}
		)
	total = {"component": _("Total"), "bold": 1}
	for k in AMOUNTS:
		total[k] = sum(flt(r.get(k)) for r in data)
	total["candidates"] = len(cands)
	data.append(total)
	return data


def summary(cands) -> list[dict]:
	paid = sum(1 for c in cands if c.university_fee_status == "Paid")
	return [
		{"label": _("Candidates"), "value": len(cands), "datatype": "Int"},
		{"label": _("Fee paid"), "value": paid, "datatype": "Int", "indicator": "green"},
		{"label": _("Fee not paid"), "value": len(cands) - paid, "datatype": "Int", "indicator": "orange"},
	]


def columns():
	cur = {"fieldtype": "Currency", "options": "INR", "width": 160}
	return [
		{"fieldname": "component", "label": _("Fee Component"), "fieldtype": "Data", "width": 300},
		{"fieldname": "candidates", "label": _("Candidates"), "fieldtype": "Int", "width": 110},
		{"fieldname": "gross", "label": _("Fee"), **cur},
		{"fieldname": "clat_fees", "label": _("Less: Paid to CLAT"), **cur},
		{"fieldname": "waiver", "label": _("Less: Financial Aid Waiver"), **cur},
		{"fieldname": "net", "label": _("Net Due"), **cur},
		{"fieldname": "collected", "label": _("Collected"), **cur},
		{"fieldname": "outstanding", "label": _("Outstanding"), **cur},
	]
