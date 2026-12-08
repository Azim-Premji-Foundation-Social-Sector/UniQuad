// Pure helpers for the Fees area pages.

/** { kind, doc } of a fee row's (or one payment's) receipt, in the old page's order of preference */
export function receiptOf(r) {
	if (r.receipt) return { kind: "fee_receipt", doc: r.receipt };
	if (r.re_exam_receipt) return { kind: "re_exam_receipt", doc: r.re_exam_receipt };
	if (r.receipt_kind === "transcript" && r.receipt_doc) return { kind: "transcript_receipt", doc: r.receipt_doc };
	if (r.receipt_kind === "improvement" && r.receipt_doc) return { kind: "improvement_receipt", doc: r.receipt_doc };
	return null;
}

/** { kind, doc } of a fee row's invoice PDF, or null */
export function invoiceOf(r) {
	if (r.kind === "demand" && r.demand_name) return { kind: "demand_invoice", doc: r.demand_name };
	if (r.invoice) return { kind: "fee_invoice", doc: r.invoice };
	return null;
}

export const DETAIL_KIND = { payment: "Payment", refund: "Refund", scholarship: "Scholarship", credit: "Credit" };

/** "₹1,234" (whole rupees, Indian grouping) */
export function inr(n) {
	return "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
}

// ── Transcript Requests ──────────────────────────────────────────────────────────

/** Badge tone of a request status (the old page's colours) */
export function requestTone(status) {
	if (["Approved", "Generated", "Delivered"].includes(status)) return "success";
	if (status === "Rejected") return "danger";
	if (status === "Cancelled") return "neutral";
	if (["Draft", "Payment Pending"].includes(status)) return "warning";
	return "info";
}

/** Badge tone of a transcript payment status */
export function paymentTone(status) {
	if (status === "Paid") return "success";
	if (["Payment Failed", "Payment Cancelled"].includes(status)) return "danger";
	return "warning";
}

/** Badge tone of the gateway's own status (captured / failed / cancelled / created …) */
export function gatewayTone(status) {
	if (status === "captured") return "success";
	if (["failed", "cancelled"].includes(status)) return "danger";
	if (status === "created") return "info";
	return "warning";
}

/** Progress steps of a request; `current` is the index of its step */
export function requestSteps(r) {
	const steps = r.payment_required
		? ["Draft", "Payment", "Submitted", "Under Review", "Approved", "Generated", "Delivered"]
		: ["Draft", "Submitted", "Under Review", "Approved", "Generated", "Delivered"];
	const cur = r.status === "Payment Pending" ? "Payment" : r.status;
	return { steps, current: Math.max(steps.indexOf(cur), 0) };
}
