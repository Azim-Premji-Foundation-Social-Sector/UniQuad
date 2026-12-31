// The ONLY file that names the CLAT portal endpoints (slcm/admission/clat/portal.py; the
// undertaking endpoints are re-exported there). Every call after login carries the token.
import { callMethod, fileUrl } from "./api";

const P = "slcm.admission.clat.portal.";

export const authApi = {
	checkAdmitCard: (admit) => callMethod(P + "check_admit_card", { admit_card_number: admit }),
	login: (admit, password) => callMethod(P + "login", { admit_card_number: admit, password }),
	// first visit: a one-hour link to set the password goes to the email registered with CLAT
	requestFirstLink: (admit) => callMethod(P + "request_first_login_link", { admit_card_number: admit }),
	requestReset: (admit) => callMethod(P + "request_password_reset", { admit_card_number: admit }),
	resetPassword: (resetToken, password) => callMethod(P + "reset_password", { reset_token: resetToken, new_password: password }),
	logout: (token) => callMethod(P + "logout", { token }),
};

/** Methods whose 403 means "wrong details", not "your session ended". */
export const AUTH_METHODS = new Set(Object.keys(authApi));

export const portalApi = {
	getData: (token) => callMethod(P + "get_portal_data", { token }, { get: true }),
	saveForm: (token, data, submit) => callMethod(P + "save_form", { token, data, submit: submit ? 1 : 0 }),
	uploadDocument: (token, documentType, filename, filedata) =>
		callMethod(P + "upload_document", { token, document_type: documentType, filename, filedata }),
	removeDocument: (token, documentType) => callMethod(P + "remove_document", { token, document_type: documentType }),
	submitUndertaking: (token, undertaking, accept, filename, filedata) =>
		callMethod(P + "submit_undertaking", { token, undertaking, accept, filename, filedata }),
	createFeeOrder: (token) => callMethod(P + "create_fee_order", { token }),
	verifyFeePayment: (token, resp) => callMethod(P + "verify_fee_payment", { token, ...resp }),
	checkFeePayment: (token) => callMethod(P + "check_fee_payment", { token }),
	submitOfflinePayment: (token, data, filename, filedata) =>
		callMethod(P + "submit_offline_payment", { token, data, filename, filedata }),
	// Change requests tab: ask to change a field given by the Consortium (field_changes.py)
	requestFieldChange: (token, field, reason) => callMethod(P + "request_field_change", { token, field, reason }),
	// Helpdesk tab: the candidate's own tickets (slcm/admission/clat/helpdesk.py)
	tickets: (token) => callMethod(P + "get_tickets", { token }, { get: true }),
	ticket: (token, ticket) => callMethod(P + "get_ticket", { token, ticket }, { get: true }),
	createTicket: (token, data, files) => callMethod(P + "create_ticket", { token, ...data, files }),
	replyTicket: (token, ticket, message, files) => callMethod(P + "reply_ticket", { token, ticket, message, files }),
	closeTicket: (token, ticket, feedback) => callMethod(P + "close_ticket", { token, ticket, ...feedback }),
};

// Public documents (FAQs, Admission Notification …): the login page and Helpdesk → Useful links.
// No token: anyone may read them (slcm/admission/clat/public_documents.py).
export const publicApi = {
	documents: (level) => callMethod(P + "list_public_documents", { level: level || undefined }, { get: true }),
};

export const fileLinks = {
	publicDocument: (id) => fileUrl(P + "download_public_document", { id }),
	document: (token, documentType, download) =>
		fileUrl(P + "view_document", { token, document_type: documentType, download: download ? 1 : 0 }),
	// payment: an approved bank transfer, for its Electronic Fee Receipt (kind e_receipt)
	receipt: (token, kind, payment) => fileUrl(P + "download_receipt", { token, kind, payment }),
	annexure: (token) => fileUrl(P + "download_annexure", { token }),
	admitCardUndertaking: (token) => fileUrl(P + "download_admit_card_undertaking", { token }),
	ticketFile: (token, ticket, file) => fileUrl(P + "download_attachment", { token, ticket, file }),
	undertakingForm: (token, undertaking) => fileUrl(P + "download_undertaking_template", { token, undertaking }),
};
