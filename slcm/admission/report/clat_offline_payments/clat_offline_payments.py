"""CLAT Offline Payments: the bank transfer details candidates entered on the portal (Finance: date,
UTR, amount, account holder, bank, IFSC, proof), the office's decision, the fee receipt number and the
settlement (date, University bank account) the office records."""

import frappe
from frappe import _

from slcm.admission.clat import filter_values

OFFLINE = "CLAT Offline Payment"
# the status as candidates and the office see it; the stored values stay as they are
STATUS_LABEL = {"Pending Verification": "Awaiting Approval", "Accepted": "Approved", "Rejected": "Rejected"}
# by label in any case: filters saved with the earlier "Awaiting approval" still work
STATUS_VALUE = {label.lower(): value for value, label in STATUS_LABEL.items()}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	cond = {}
	if rounds := filter_values(filters.admission_round):
		cond["admission_round"] = ["in", rounds]
	if statuses := filter_values(filters.status):
		# the filter offers the labels; a stored value still works (older saved filters)
		cond["status"] = ["in", [STATUS_VALUE.get(str(s).lower(), s) for s in statuses]]
	if filters.from_date and filters.to_date:
		cond["payment_date"] = ["between", [filters.from_date, filters.to_date]]
	elif filters.from_date:
		cond["payment_date"] = [">=", filters.from_date]
	elif filters.to_date:
		cond["payment_date"] = ["<=", filters.to_date]
	# permission-aware
	rows = frappe.get_list(
		OFFLINE,
		filters=cond,
		fields=[
			"name",
			"submitted_on",
			"admit_card_number",
			"candidate",
			"candidate_name",
			"admission_round",
			"payment_date",
			"utr",
			"amount",
			"account_holder_name",
			"bank_name",
			"ifsc",
			"proof",
			"status",
			"receipt_number",
			"reviewed_by",
			"reviewed_on",
			"settlement_date",
			"university_bank_account",
			"office_remarks",
		],
		order_by="submitted_on desc",
		limit_page_length=0,
	)
	for i, r in enumerate(rows, 1):
		r.sl_no = i
		r.status = _(STATUS_LABEL.get(r.status, r.status))
	return _columns(), rows


def _columns():
	def col(fieldname, label, fieldtype="Data", width=130, **kw):
		return {"fieldname": fieldname, "label": _(label), "fieldtype": fieldtype, "width": width, **kw}

	return [
		col("sl_no", "Sl. No.", "Int", 60),
		col("name", "Offline Payment", "Link", 130, options=OFFLINE),
		# the candidate's fee receipt: approved transfers once the fee is paid (part payments share it)
		col("receipt_number", "Receipt No.", width=140),
		col("submitted_on", "Submitted On", "Datetime", 150),
		col("admit_card_number", "CLAT Admit Card Number", width=150),
		col("candidate", "Candidate", "Link", 150, options="CLAT Admission Candidate"),
		col("candidate_name", "Candidate Name", width=180),
		col("admission_round", "Round", "Link", 200, options="CLAT Admission Round"),
		col("payment_date", "Date of Payment", "Date", 110),
		col("utr", "Transaction ID / UTR Number", width=170),
		col("amount", "Amount Paid", "Currency", 120),
		col("account_holder_name", "Account Holder Name", width=170),
		col("bank_name", "Name of the Bank", width=150),
		col("ifsc", "IFSC Code", width=110),
		col("proof", "Proof of Payment", "Data", 220),
		col("status", "Status", width=150),
		col("reviewed_by", "Checked By", "Link", 160, options="User"),
		col("reviewed_on", "Checked On", "Datetime", 150),
		col("settlement_date", "Settlement Date", "Date", 110),
		col("university_bank_account", "University Bank Account", width=180),
		col("office_remarks", "Remarks", width=220),
	]
