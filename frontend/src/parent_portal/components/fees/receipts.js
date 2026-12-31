// Which PDF a fee row (or one of its payments) offers, in the old page's order of preference.

/** { kind, doc } of the row's receipt, or null */
export function receiptOf(r) {
	if (r.receipt) return { kind: "fee_receipt", doc: r.receipt };
	if (r.re_exam_receipt) return { kind: "re_exam_receipt", doc: r.re_exam_receipt };
	if (r.receipt_kind === "transcript" && r.receipt_doc) return { kind: "transcript_receipt", doc: r.receipt_doc };
	if (r.receipt_kind === "improvement" && r.receipt_doc) return { kind: "improvement_receipt", doc: r.receipt_doc };
	return null;
}

/** { kind, doc } of the row's invoice, or null */
export function invoiceOf(r) {
	if (r.kind === "demand" && r.demand_name) return { kind: "demand_invoice", doc: r.demand_name };
	if (r.invoice) return { kind: "fee_invoice", doc: r.invoice };
	return null;
}

export const DETAIL_KIND = { payment: "Payment", refund: "Refund", scholarship: "Scholarship", credit: "Credit" };
