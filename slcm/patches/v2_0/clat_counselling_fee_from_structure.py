"""2026-12-29: the Less: Counselling Registration Fee now comes from the programme's Fee Structure row
(the candidate's Fee Category Group on their allotted seat) instead of the Consortium list's
Counselling Fee Paid. Recalculate unpaid candidates of open rounds whose fee changes; paid fees, fees
set by hand and closed rounds keep what they have. Safe to run twice: a second run finds nothing to change."""

import frappe
from frappe.utils import flt

CANDIDATE = "CLAT Admission Candidate"
ROUND = "CLAT Admission Round"


def execute():
	if not frappe.db.table_exists(CANDIDATE) or not frappe.db.table_exists(ROUND):
		return
	rounds = frappe.get_all(ROUND, {"status": ["!=", "Closed"]}, pluck="name")
	if not rounds:
		return
	names = frappe.get_all(
		CANDIDATE,
		{"admission_round": ["in", rounds], "university_fee_status": ["!=", "Paid"], "fee_set_by_hand": 0},
		pluck="name",
	)
	for name in names:
		frappe.db.savepoint("clat_counselling_fee")
		try:
			cand = frappe.get_doc(CANDIDATE, name)
			before = (flt(cand.less_counselling_fee), flt(cand.net_fee_payable))
			cand.compute_fee(silent=True)
			if (flt(cand.less_counselling_fee), flt(cand.net_fee_payable)) == before:
				continue
			cand.flags.ignore_permissions = True  # system recalculation, as the programme fee refresh job
			cand.save()
		except Exception:
			frappe.db.rollback(save_point="clat_counselling_fee")
			frappe.log_error(title=f"CLAT counselling fee patch: {name}")
