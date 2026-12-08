// Fees area endpoints: the page reads (slcm/api/student_portal_fees.py) and the payment, certificate
// and transcript methods the old pages called, unchanged (slcm/api/student_payment.py,
// slcm/api/fee_certificate.py, slcm/api/transcript_request.py, slcm/api/student_portal.py PDFs).
// Every one of them works only on the signed-in student's own records.
import { useCall } from "frappe-ui";
import { fileUrl, method, postMethod } from "./api";

const READ = "slcm.api.student_portal_fees.";
const PAY = "slcm.api.student_payment.";
const PDF = "slcm.api.student_portal.";
const CERT = "slcm.api.fee_certificate.";
const TR = "slcm.api.transcript_request.";

const json = (list) => JSON.stringify(list || []);

export const feesApi = {
	// reads (call during setup)
	page: () => useCall({ url: method(READ + "get_fees"), immediate: true }),
	certificatePage: () => useCall({ url: method(READ + "get_fee_certificate"), immediate: true }),
	transcriptPage: () => useCall({ url: method(READ + "get_transcript_requests"), immediate: true }),
};

// ── Programme fee invoice ("Pay Outstanding" mints / reuses the invoice) ──────────
export const invoicePaymentApi = {
	createOutstanding: () => postMethod(PAY + "ensure_invoice_and_create_order"),
	create: (invoice) => postMethod(PAY + "create_payment_order", { invoice_name: invoice }),
	confirm: (invoice, order, resp) =>
		postMethod(PAY + "confirm_fee_payment", {
			invoice_name: invoice,
			integration_request: order.integration_request,
			razorpay_payment_id: resp.razorpay_payment_id,
			razorpay_order_id: resp.razorpay_order_id,
			razorpay_signature: resp.razorpay_signature,
		}),
	cancel: (invoice, order) =>
		postMethod(PAY + "cancel_fee_payment", { invoice_name: invoice, integration_request: order.integration_request || "" }),
	fail: (invoice, order, err) =>
		postMethod(PAY + "mark_payment_failed", {
			invoice_name: invoice,
			integration_request: order.integration_request || "",
			payment_id: err.payment_id,
			error_code: err.code,
			error_description: err.description,
		}),
	sync: (invoice, order, paymentId) =>
		postMethod(PAY + "sync_payment_status", {
			invoice_name: invoice,
			integration_request: order.integration_request || "",
			payment_id: paymentId,
		}),
};

// ── Pay All: unpaid Fee Demands in one order (split by gateway when needed) ──────
export const demandsPaymentApi = {
	create: (names, reExams, gateway) =>
		postMethod(PAY + "create_bulk_demand_payment_order", {
			fee_demand_names: json(names),
			re_exam_registrations: json(reExams),
			payment_gateway: gateway || "",
		}),
	confirm: (names, reExams, order, resp) =>
		postMethod(PAY + "confirm_bulk_demand_payment", {
			fee_demand_names: json(names),
			re_exam_registrations: json(reExams),
			integration_request: order.integration_request,
			razorpay_payment_id: resp.razorpay_payment_id,
			razorpay_order_id: resp.razorpay_order_id,
			razorpay_signature: resp.razorpay_signature,
		}),
	cancel: (names, reExams, order) =>
		postMethod(PAY + "cancel_bulk_demand_payment", {
			fee_demand_names: json(names),
			re_exam_registrations: json(reExams),
			integration_request: order.integration_request || "",
		}),
	fail: (names, reExams, order, err) =>
		postMethod(PAY + "mark_demand_payment_failed", {
			fee_demand_names: json(names),
			re_exam_registrations: json(reExams),
			integration_request: order.integration_request || "",
			payment_id: err.payment_id,
			error_code: err.code,
			error_description: err.description,
		}),
};

// ── Fee Certificate ────────────────────────────────────────────────────────────
export const certificateApi = {
	generate: (purpose, academicYear) => postMethod(CERT + "generate_certificate", { purpose, academic_year: academicYear }),
	downloadUrl: (name) => fileUrl(CERT + "download_certificate", { name }),
};

// ── Transcript Requests ────────────────────────────────────────────────────────
export const transcriptApi = {
	create: (form) =>
		postMethod(TR + "create_request", {
			transcript_type: form.type,
			num_copies: 1,
			purpose: form.purpose,
			delivery_mode: form.delivery,
			urgency: "Normal",
		}),
	initiate: (name) => postMethod(TR + "initiate_payment", { request_name: name, gateway_aware: 1 }),
	confirm: (name, resp) =>
		postMethod(TR + "confirm_payment", {
			request_name: name,
			razorpay_payment_id: resp.razorpay_payment_id,
			razorpay_order_id: resp.razorpay_order_id,
			razorpay_signature: resp.razorpay_signature,
		}),
	cancelAttempt: (name) => postMethod(TR + "cancel_payment_attempt", { request_name: name }),
	fail: (name, err) =>
		postMethod(TR + "record_payment_failure", {
			request_name: name,
			error_description: err.description || "Payment failed at gateway",
			error_code: err.code || "",
			error_reason: err.reason || "",
			error_source: err.source || "",
			error_step: err.step || "",
			payment_id: err.payment_id || "",
		}),
	cancel: (name) => postMethod(TR + "cancel_request", { request_name: name }),
	downloadUrl: (name) => fileUrl(TR + "download_my_transcript", { request_name: name }),
};

// ── PDFs (opened in a new tab, as before) ─────────────────────────────────────
const DOWNLOADS = {
	fee_invoice: ["download_fee_invoice", "invoice_name"],
	demand_invoice: ["download_fee_demand_invoice", "fee_demand"],
	fee_receipt: ["download_fee_receipt", "receipt_name"],
	re_exam_receipt: ["download_re_exam_receipt", "registration_name"],
	improvement_receipt: ["download_improvement_exam_receipt", "registration_name"],
	transcript_receipt: ["download_transcript_receipt", "request_name"],
};

export function feeDocumentUrl(kind, doc) {
	const d = DOWNLOADS[kind];
	return d && doc ? fileUrl(PDF + d[0], { [d[1]]: doc }) : "";
}
