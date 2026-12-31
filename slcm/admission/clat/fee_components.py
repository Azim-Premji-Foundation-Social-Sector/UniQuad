# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""What each bank transfer (CLAT Offline Payment) pays for: its amount split over the candidate's fee
components (the transfer's Fee Components table, printed on its Electronic Fee Receipt).

Filled in automatically, in the order of Finance's receipt: Admission Fee, Tuition and Facilities Fee
(less the fees paid to CLAT and its aid waiver), Housing Fee (less its waiver), Refundable Deposit, each
up to what the candidate's other transfers have not paid yet. The office can pick other components and
amounts (`components_by_hand`); a filled-in transfer then makes room for them (rebalance).

Internal helpers: callers check access."""

import frappe
from frappe.utils import flt

from slcm.admission.clat import CANDIDATE

OFFLINE = "CLAT Offline Payment"
ROW = "CLAT Offline Payment Component"
EXCESS = "Excess Amount"
# paise rounding, as CLAT Offline Payment's TOLERANCE
TOLERANCE = 0.5
FIELDS = (
	"admission_fee",
	"tuition_fee",
	"housing_fee",
	"refundable_deposit",
	"less_counselling_fee",
	"less_confirmation_fee",
	"less_aid_tuition_fee",
	"less_aid_housing_fee",
)


def net_components(candidate: str) -> dict[str, float]:
	"""Component -> what the candidate has to pay the University for it, in the order of the receipt.
	Components with nothing to pay are left out; empty when the fee is not worked out yet."""
	c = frappe.db.get_value(CANDIDATE, candidate, FIELDS, as_dict=True)
	if not c:
		return {}
	net = {
		"Admission Fee": flt(c.admission_fee),
		"Tuition and Facilities Fee": flt(c.tuition_fee)
		- flt(c.less_counselling_fee)
		- flt(c.less_confirmation_fee)
		- flt(c.less_aid_tuition_fee),
		"Housing Fee": flt(c.housing_fee) - flt(c.less_aid_housing_fee),
		"Refundable Deposit": flt(c.refundable_deposit),
	}
	return {k: flt(v, 2) for k, v in net.items() if flt(v, 2) > 0}


def other_transfers(candidate: str, exclude: str | None = None) -> list:
	"""The candidate's other transfers not rejected, oldest first, each with its split (`split`)."""
	rows = frappe.get_all(
		OFFLINE,
		filters={"candidate": candidate, "status": ["!=", "Rejected"], "name": ["!=", exclude or ""]},
		fields=["name", "status", "amount", "components_by_hand", "creation"],
		order_by="reviewed_on asc, creation asc",
	)
	split = {}
	if rows:
		for r in frappe.get_all(
			ROW,
			filters={"parenttype": OFFLINE, "parent": ["in", [r.name for r in rows]]},
			fields=["parent", "component", "amount"],
		):
			split.setdefault(r.parent, []).append((r.component, flt(r.amount)))
	for r in rows:
		r.split = split.get(r.name, [])
	return rows


def paid_by(transfers) -> dict[str, float]:
	out = {}
	for t in transfers:
		for component, amount in t.split:
			out[component] = out.get(component, 0.0) + amount
	return out


def still_due(net: dict, paid: dict) -> dict[str, float]:
	return {k: max(flt(v - paid.get(k, 0), 2), 0) for k, v in net.items()}


def allocate(amount: float, due: dict[str, float]) -> list[tuple[str, float]]:
	"""Split `amount` over what is due, in order; more than everything due is the Excess Amount."""
	left, out = flt(amount, 2), []
	for component, value in due.items():
		part = min(left, value)
		if part > 0:
			out.append((component, part))
			left = flt(left - part, 2)
	if left > TOLERANCE or (left > 0 and not out):
		out.append((EXCESS, left))
	elif left > 0:
		out[-1] = (out[-1][0], flt(out[-1][1] + left, 2))
	return out


def position(payment) -> dict:
	"""For one transfer: what each component costs (`net`), what its other transfers pay (`others`), what
	is due when it is filled in automatically (`due`) and what the office may put on it (`available`:
	only splits made by hand are fixed, the filled-in ones move)."""
	net = net_components(payment.candidate)
	transfers = other_transfers(payment.candidate, exclude=payment.name)
	accepted = [t for t in transfers if t.status == "Accepted"]
	before = list(accepted)
	if payment.status != "Accepted":
		# transfers sent earlier and still to be checked are expected to be accepted first
		before += [
			t
			for t in transfers
			if t.status != "Accepted" and (not payment.creation or str(t.creation) < str(payment.creation))
		]
	return {
		"net": net,
		"others": paid_by(before),
		"due": still_due(net, paid_by(before)),
		"available": still_due(net, paid_by(t for t in accepted if t.components_by_hand)),
	}


def rebalance(payment):
	"""The office set the split of an accepted transfer by hand: the candidate's other accepted transfers
	that were filled in automatically take what it leaves, so no component is paid twice."""
	net = net_components(payment.candidate)
	others = [t for t in other_transfers(payment.candidate, exclude=payment.name) if t.status == "Accepted"]
	paid = paid_by(t for t in others if t.components_by_hand)
	for r in payment.fee_components:
		paid[r.component] = paid.get(r.component, 0.0) + flt(r.amount)
	for t in others:
		if t.components_by_hand:
			continue
		split = allocate(t.amount, still_due(net, paid))
		for component, amount in split:
			paid[component] = paid.get(component, 0.0) + amount
		if split != t.split:
			doc = frappe.get_doc(OFFLINE, t.name)
			doc.set("fee_components", [{"component": c, "amount": a} for c, a in split])
			doc.flags.components_filled = True
			# follows from a permitted save of the transfer the office changed
			doc.save(ignore_permissions=True)
