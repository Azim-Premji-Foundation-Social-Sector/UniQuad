import frappe
from frappe.model.document import Document
from frappe.utils import flt


def _fetch_demands_meta(demand_ids):
	"""Return {fee_demand_name: {fee_component, description}} in one query."""
	ids = [d for d in dict.fromkeys(demand_ids or []) if d]
	if not ids:
		return {}
	rows = frappe.get_all(
		"Fee Demand",
		filters={"name": ["in", ids]},
		fields=["name", "fee_component", "description"],
		ignore_permissions=True,
	)
	return {r.name: r for r in rows}


def resolve_receipt_description(demand_ids, fallback_descriptions=None, demands_meta=None):
	"""Join unique non-empty Fee Demand descriptions (falling back to row descriptions)."""
	meta = demands_meta if demands_meta is not None else _fetch_demands_meta(demand_ids)
	seen = []
	for d_id in demand_ids or []:
		desc = ((meta.get(d_id) or {}).get("description") or "").strip()
		if desc and desc not in seen:
			seen.append(desc)
	if not seen:
		for fb in fallback_descriptions or []:
			desc = (fb or "").strip()
			if desc and desc not in seen:
				seen.append(desc)
	return ", ".join(seen)


def get_fee_receipt_print_context(doc, receipt_doc=None):
	"""Build Particulars rows and Description text for Fee Receipt and Fee Payment print formats.

	Particulars priority per row:
	1. Fee Demand's Fee Component (when linked Fee Demand exists)
	2. Row / demand description
	3. "-"
	"""
	is_receipt = getattr(doc, "doctype", None) == "Fee Receipt"
	rows = (doc.get("demands_paid") if is_receipt else doc.get("payment_demands")) or []

	demand_ids = [r.get("fee_demand") for r in rows if r.get("fee_demand")]
	if not is_receipt and not rows and doc.get("fee_demand"):
		demand_ids.append(doc.get("fee_demand"))

	demands_meta = _fetch_demands_meta(demand_ids)

	items = []
	row_descriptions = []
	for row in rows:
		d_id = row.get("fee_demand")
		d_meta = demands_meta.get(d_id) or {}
		row_desc = (row.get("description") if is_receipt else row.get("demand_description")) or ""
		row_descriptions.append(row_desc)

		particulars = (
			(d_meta.get("fee_component") or "").strip()
			or row_desc.strip()
			or (d_meta.get("description") or "").strip()
			or "-"
		)
		amt = row.get("amount") if is_receipt else row.get("amount_allocated")
		items.append({"particulars": particulars, "amount": flt(amt or 0)})

	stored_desc = (
		(doc.get("description") if is_receipt else (receipt_doc.get("description") if receipt_doc else None))
		or ""
	).strip()
	description = stored_desc or resolve_receipt_description(
		demand_ids,
		fallback_descriptions=row_descriptions,
		demands_meta=demands_meta,
	)

	return {"rows": items, "description": description}


class FeeReceipt(Document):
	def validate(self):
		if not (self.description or "").strip() and self.demands_paid:
			self.description = resolve_receipt_description(
				[r.fee_demand for r in self.demands_paid if r.fee_demand],
				[r.description for r in self.demands_paid if r.description],
			)
