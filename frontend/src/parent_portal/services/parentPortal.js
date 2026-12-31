// Parent Portal endpoints (slcm/api/parent_portal.py), plus the existing parent payment and
// PDF methods (slcm/api/student_payment.py, slcm/api/student_portal.py). Every one of them
// checks on the server that the student is the signed-in parent's own ward.
import { useCall } from "frappe-ui";
import { fileUrl, getMethod, method, postMethod } from "./api";

const PP = "slcm.api.parent_portal.";
const PAY = "slcm.api.student_payment.";
const PORTAL = "slcm.api.student_portal.";

/** A read for the active ward: refetches whenever `ward()` changes. */
function wardRead(name, ward, extra = () => ({})) {
	return useCall({
		url: method(PP + name),
		params: () => ({ ward: ward() || undefined, ...extra() }),
		refetch: true,
	});
}

export const parentPortalApi = {
	// reads (call during setup)
	dashboard: (ward) => wardRead("get_dashboard", ward),
	attendance: (ward) => wardRead("get_attendance", ward),
	results: (ward) => wardRead("get_results", ward),
	fees: (ward) => wardRead("get_fees", ward),

	// imperative (store, event handlers)
	boot: (ward) => getMethod(PP + "get_boot", { ward }),
	attendanceMonth: (ward, month) => getMethod(PP + "get_attendance_month", { ward, month }),
	swipes: (ward, params) => getMethod(PP + "get_swipes", { ward, ...params }),
	logout: () => postMethod("logout"),
	// View as Parent: back to the desk (returns the Student Master URL)
	exitView: () => postMethod("slcm.parent_portal.view_as.stop"),
};

// ── Payments (same calls as the old fees page) ────────────────────────────────
export const paymentApi = {
	createInvoiceOrder: (student, invoice) =>
		postMethod(PAY + "parent_create_payment_order", { invoice_name: invoice, student_name: student }),
	confirmInvoice: (student, invoice, order, resp) =>
		postMethod(PAY + "parent_confirm_fee_payment", {
			invoice_name: invoice,
			student_name: student,
			integration_request: order.integration_request,
			razorpay_payment_id: resp.razorpay_payment_id,
			razorpay_order_id: resp.razorpay_order_id,
			razorpay_signature: resp.razorpay_signature,
		}),
	cancelInvoice: (student, invoice, order) =>
		postMethod(PAY + "parent_cancel_fee_payment", {
			invoice_name: invoice,
			student_name: student,
			integration_request: order.integration_request || "",
		}),
	failInvoice: (student, invoice, order, err) =>
		postMethod(PAY + "parent_mark_fee_payment_failed", {
			invoice_name: invoice,
			student_name: student,
			integration_request: order.integration_request || "",
			payment_id: err.payment_id,
			error_description: err.description,
			error_code: err.code,
		}),
	syncInvoice: (student, invoice, order, paymentId) =>
		postMethod(PAY + "parent_sync_payment_status", {
			invoice_name: invoice,
			student_name: student,
			integration_request: order.integration_request || "",
			payment_id: paymentId,
		}),

	createDemandsOrder: (student, names, gateway = "") =>
		postMethod(PAY + "parent_create_bulk_demand_payment_order", {
			fee_demand_names: JSON.stringify(names),
			student_name: student,
			payment_gateway: gateway,
		}),
	confirmDemands: (student, names, order, resp) =>
		postMethod(PAY + "parent_confirm_bulk_demand_payment", {
			fee_demand_names: JSON.stringify(names),
			student_name: student,
			integration_request: order.integration_request,
			razorpay_payment_id: resp.razorpay_payment_id,
			razorpay_order_id: resp.razorpay_order_id,
			razorpay_signature: resp.razorpay_signature,
		}),
	cancelDemands: (student, names, order) =>
		postMethod(PAY + "parent_cancel_bulk_demand_payment", {
			fee_demand_names: JSON.stringify(names),
			student_name: student,
			integration_request: order.integration_request || "",
		}),
	failDemands: (student, names, order, err) =>
		postMethod(PAY + "parent_mark_demand_payment_failed", {
			fee_demand_names: JSON.stringify(names),
			student_name: student,
			integration_request: order.integration_request || "",
			payment_id: err.payment_id,
			error_code: err.code,
			error_description: err.description,
		}),
};

// Outcome of an Easebuzz checkout the parent returned from (?payment_ref=)
export const gatewayApi = {
	paymentResult: (ref) => postMethod("slcm.api.easebuzz_payment.get_payment_result", { payment_ref: ref }),
};

// ── PDF downloads (opened in a new tab, as before) ────────────────────────────
const DOWNLOADS = {
	fee_invoice: ["parent_download_fee_invoice", "invoice_name"],
	demand_invoice: ["parent_download_fee_demand_invoice", "fee_demand"],
	fee_receipt: ["parent_download_fee_receipt", "receipt_name"],
	re_exam_receipt: ["parent_download_re_exam_receipt", "registration_name"],
	transcript_receipt: ["parent_download_transcript_receipt", "request_name"],
	improvement_receipt: ["parent_download_improvement_exam_receipt", "registration_name"],
};

/** URL of a parent PDF download, e.g. downloadUrl("fee_receipt", "RCPT-0001", "STUD-0001"). */
export function downloadUrl(kind, docName, student) {
	const [name, arg] = DOWNLOADS[kind] || [];
	if (!name || !docName) return "";
	return fileUrl(PORTAL + name, { [arg]: docName, student_name: student });
}
