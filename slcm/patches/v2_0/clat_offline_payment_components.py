"""CLAT Offline Payment: the single Fee Component (2026-12-29) became the Fee Components table
(2026-12-31). Fill the table of every transfer that is not rejected:

- a transfer the office had set to one component keeps it, for its whole amount (set by hand);
- the others ("University Fee") are split over the candidate's fee components, oldest first.

Transfers that already have rows are left as they are, so it is safe to run again."""

import frappe

from slcm.admission.clat import fee_components as fc


def execute():
	if not frappe.db.table_exists(fc.OFFLINE) or not frappe.db.table_exists(fc.ROW):
		return
	# the old column stays in the table after its field is removed
	old = {}
	if frappe.db.has_column(fc.OFFLINE, "fee_component"):
		table = frappe.qb.DocType(fc.OFFLINE)
		old = dict(
			frappe.qb.from_(table)
			.select(table.name, table.fee_component)
			.where(table.fee_component.notin(["", "University Fee"]))
			.run()
		)
	for candidate in frappe.get_all(
		fc.OFFLINE, filters={"status": ["!=", "Rejected"]}, distinct=True, pluck="candidate"
	):
		transfers = fc.other_transfers(candidate)
		for t in transfers:
			if not t.split and old.get(t.name):
				t.split = [(old[t.name], t.amount)]
				_insert(t, by_hand=1)
		net = fc.net_components(candidate)
		if not net:
			continue
		# accepted ones first, then those still to be checked
		for t in sorted(transfers, key=lambda t: t.status != "Accepted"):
			if not t.split:
				t.split = fc.allocate(t.amount, fc.still_due(net, fc.paid_by(transfers)))
				_insert(t)


def _insert(transfer, by_hand=0):
	# internal data fix: rows written directly, the transfer's modified kept as it is
	for idx, (component, amount) in enumerate(transfer.split, 1):
		frappe.get_doc(
			{
				"doctype": fc.ROW,
				"parent": transfer.name,
				"parenttype": fc.OFFLINE,
				"parentfield": "fee_components",
				"idx": idx,
				"component": component,
				"amount": amount,
			}
		).db_insert()
	if by_hand:
		frappe.db.set_value(fc.OFFLINE, transfer.name, "components_by_hand", 1, update_modified=False)
