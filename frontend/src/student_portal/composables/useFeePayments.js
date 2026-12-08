// Paying from the Fees page: the old page's three flows, same server calls and arguments, driven by
// the shared checkout (useCheckout: Razorpay popup / Easebuzz redirect / split by gateway).
//   payOutstanding()   "Pay Outstanding": ensure_invoice_and_create_order (reuses or mints the invoice)
//   payInvoice(name)   one programme invoice (shown when several invoices are unpaid)
//   payDemands(names)  "Pay All": every unpaid Fee Demand in one order
import { useCheckout } from "./useCheckout";
import { demandsPaymentApi, invoicePaymentApi } from "../services/fees";

/** @param {() => void} onSettled  reload the page data after a payment ends */
export function useFeePayments(onSettled) {
	const checkout = useCheckout();

	function invoiceFlow(key, create, invoiceOf) {
		return checkout.open({
			key,
			create,
			description: (order) => `Invoice: ${invoiceOf(order) || ""}`,
			confirm: (order, resp) => invoicePaymentApi.confirm(invoiceOf(order), order, resp),
			cancel: (order) => invoicePaymentApi.cancel(invoiceOf(order), order),
			// As before: record the failure; when that fails, ask Razorpay for the attempt's status
			fail: (order, err) =>
				invoicePaymentApi.fail(invoiceOf(order), order, err).catch(() => invoicePaymentApi.sync(invoiceOf(order), order, err.payment_id)),
			successMessage: () => "Your payment has been recorded successfully.",
			onSettled,
		});
	}

	function payOutstanding() {
		return invoiceFlow("outstanding", () => invoicePaymentApi.createOutstanding(), (order) => order.invoice_name);
	}

	function payInvoice(invoice) {
		return invoiceFlow(invoice, () => invoicePaymentApi.create(invoice), () => invoice);
	}

	function payDemands(names, reExams = [], gateway = "") {
		if (!names.length && !reExams.length) return;
		return checkout.open({
			key: "demands",
			create: () => demandsPaymentApi.create(names, reExams, gateway),
			description: (order) => order.components || `${(order.demand_names || names).length + (order.re_exam_registrations || reExams).length} charge(s)`,
			confirm: (order, resp) => demandsPaymentApi.confirm(order.demand_names || names, order.re_exam_registrations || reExams, order, resp),
			cancel: (order) => demandsPaymentApi.cancel(order.demand_names || names, order.re_exam_registrations || reExams, order),
			fail: (order, err) => demandsPaymentApi.fail(order.demand_names || names, order.re_exam_registrations || reExams, order, err),
			successMessage: (res) =>
				`${res?.demands_paid ? `${res.demands_paid} charge(s) cleared — ` : "Payment successful. "}${res?.formatted_total || ""}`.trim(),
			// Charges collected through different gateways: the payer pays one part at a time
			onSplit: (order) =>
				checkout.chooseSplit(order, (g) => payDemands(g.demand_names || [], g.re_exam_registrations || [], g.gateway)),
			onSettled,
		});
	}

	return { state: checkout.state, payOutstanding, payInvoice, payDemands };
}
