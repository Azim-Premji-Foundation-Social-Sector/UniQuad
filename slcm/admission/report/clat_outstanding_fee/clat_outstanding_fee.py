"""Student-wise outstanding University Fee of CLAT candidates (Finance's format, as in SLCM)."""

import frappe
from frappe import _
from frappe.utils import flt

from slcm.admission.clat import CANDIDATE, CLOSED_STATUSES

COMPONENTS = (
	("admission_fee", "Admission Fee"),
	("tuition_fee", "Tuition and Facilities Fee"),
	("housing_fee", "Housing Fee"),
	("refundable_deposit", "Refundable Deposit"),
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {
		"status": ["not in", CLOSED_STATUSES],
		"university_fee_status": ["!=", "Paid"],
		"total_fee": [">", 0],
	}
	if filters.admission_round:
		conditions["admission_round"] = filters.admission_round
	if filters.clat_programme:
		conditions["clat_programme"] = filters.clat_programme
	if filters.programme_level:  # older saved filters
		conditions["programme_level"] = filters.programme_level
	if filters.status:
		conditions["status"] = filters.status
	# permission-aware: a user sees only the candidates they may read
	rows = frappe.get_list(
		CANDIDATE,
		filters=conditions,
		fields=[
			"name",
			"admit_card_number",
			"candidate_name",
			"email",
			"status",
			"admission_round",
			"admission_fee",
			"tuition_fee",
			"housing_fee",
			"refundable_deposit",
			"less_counselling_fee",
			"less_confirmation_fee",
			"less_financial_aid",
			"less_aid_tuition_fee",
			"less_aid_housing_fee",
			"net_fee_payable",
			"offline_received",
		],
		order_by="admission_round asc, clat_rank asc",
		limit_page_length=0,
	)
	data = []
	for i, r in enumerate(rows, 1):
		# the fees paid to CLAT are adjusted against the Tuition and Facilities Fee (Finance's receipt);
		# each University Financial Aid waiver against its own component
		tuition = (
			flt(r.tuition_fee)
			- flt(r.less_counselling_fee)
			- flt(r.less_confirmation_fee)
			- flt(r.less_aid_tuition_fee)
		)
		row = {
			"sl": i,
			"student_id": r.name,
			"admit_card_number": r.admit_card_number,
			"student_name": r.candidate_name,
			"email": r.email,
			"academic_status": r.status,
			"admission_round": r.admission_round,
			"admission_fee": flt(r.admission_fee),
			"tuition_fee": tuition,
			"housing_fee": flt(r.housing_fee) - flt(r.less_aid_housing_fee),
			"refundable_deposit": flt(r.refundable_deposit),
		}
		row["total"] = sum(row[k] for k, _l in COMPONENTS)
		# paid in parts by bank transfer: what the office accepted so far and what is left
		row["received"] = flt(r.offline_received)
		row["balance"] = max(row["total"] - row["received"], 0)
		data.append(row)
	return columns(), data


def columns():
	cur = {"fieldtype": "Currency", "options": "INR", "width": 150}
	return [
		{"fieldname": "sl", "label": _("Sl. No."), "fieldtype": "Int", "width": 70},
		{
			"fieldname": "student_id",
			"label": _("Student ID"),
			"fieldtype": "Link",
			"options": CANDIDATE,
			"width": 150,
		},
		{"fieldname": "admit_card_number", "label": _("Admit Card No."), "fieldtype": "Data", "width": 120},
		{"fieldname": "student_name", "label": _("Student Name"), "fieldtype": "Data", "width": 180},
		{"fieldname": "email", "label": _("Student Email ID"), "fieldtype": "Data", "width": 200},
		{"fieldname": "academic_status", "label": _("Academic Status"), "fieldtype": "Data", "width": 150},
		{
			"fieldname": "admission_round",
			"label": _("Round"),
			"fieldtype": "Link",
			"options": "CLAT Admission Round",
			"width": 200,
		},
		*({"fieldname": f, "label": _(l), **cur} for f, l in COMPONENTS),
		{"fieldname": "total", "label": _("Total Outstanding Fee"), **cur},
		{"fieldname": "received", "label": _("Received (bank transfers)"), **cur},
		{"fieldname": "balance", "label": _("Balance Outstanding"), **cur},
	]
