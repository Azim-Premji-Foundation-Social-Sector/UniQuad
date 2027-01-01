// Add / edit / delete for the CLAT records the office manages (slcm.admission.clat.office.RECORDS).
// Meta and bulk calls go to office.py; single records use Frappe's /api/v2/document, so every
// read and write runs Frappe's own permission checks. Link search and reports are Frappe's.
import { callMethod, deleteDoc, docMethod, getCount, getDoc, getList, insertDoc, updateDoc, uploadFile } from "./api";

const OFFICE = "slcm.admission.clat.office.";
const searching = new Map(); // link searches on their way

export const recordsApi = {
	offlinePaymentAction: (name, method, params) => docMethod("CLAT Offline Payment", name, method, params),
	// Bulk Approval page (slcm.admission.clat.offline_bulk): transfers awaiting approval, tick and decide
	offlineAwaiting: () => callMethod("slcm.admission.clat.offline_bulk.list_awaiting"),
	offlineDecideSelected: (payments, action, reason, sendMail) =>
		callMethod("slcm.admission.clat.offline_bulk.decide_selected", { payments, action, reason: reason || "", send_mail: sendMail ? 1 : 0 }, { post: true }),
	// what accepting this transfer does to the candidate's fee (CLATOfflinePayment.fee_position)
	offlineFeePosition: (name) => docMethod("CLAT Offline Payment", name, "fee_position", {}, { post: false }),
	candidateOfflinePayments: (candidate) =>
		getList("CLAT Offline Payment", {
			fields: ["name", "payment_date", "utr", "amount", "bank_name", "status", "submitted_on", "receipt_number"],
			filters: { candidate },
			orderBy: "creation desc",
			limit: 50,
		}),
	meta: (key) => callMethod(OFFICE + "get_record_meta", { key }),
	list: (doctype, opts) => getList(doctype, opts),
	count: (doctype, filters) => getCount(doctype, filters),
	get: (doctype, name) => getDoc(doctype, name),
	insert: (doctype, data) => insertDoc(doctype, data),
	update: (doctype, name, data) => updateDoc(doctype, name, data),
	remove: (doctype, name) => deleteDoc(doctype, name),
	bulkDelete: (key, names) => callMethod(OFFICE + "bulk_delete", { key, names }, { post: true }),
	bulkUpdate: (key, names, fieldname, value) =>
		callMethod(OFFICE + "bulk_update", { key, names, fieldname, value }, { post: true }),
	/** [{ value, description }] for a Link field (permission-aware on the server). */
	// POST: an empty search (opening the dropdown) must still send txt="" (a GET query string drops it,
	// and search_link needs txt)
	searchLink: (doctype, txt) => {
		// the same search from several boxes at once (Settings has many on one page) is one request
		const key = `${doctype}\n${txt || ""}`;
		if (!searching.has(key)) {
			const call = callMethod("frappe.desk.search.search_link", { doctype, txt: txt || "", page_length: 20 }, { post: true });
			searching.set(key, call.finally(() => searching.delete(key)));
		}
		return searching.get(key);
	},
	/** { columns, result } of a query report (the server checks report permission). */
	runReport: (name, filters) => callMethod("frappe.desk.query_report.run", { report_name: name, filters }),
	importAllotment: async (round, file, updateExisting) =>
		(await docMethod("CLAT Admission Round", round, "import_allotment", {
			file_url: await uploadFile(file),
			update_existing: updateExisting ? 1 : 0,
		})).result,
	uploadFile,
	/** Bulk Approve / Reject of bank transfers from Finance's sheet: preview (apply false) or do it. */
	reviewOfflineSheet: (fileUrl, apply, sendMail = true) =>
		callMethod("slcm.admission.clat.offline_bulk.review_offline_sheet", { file_url: fileUrl, apply: apply ? 1 : 0, send_mail: sendMail ? 1 : 0 }, { post: true }),
	autoAssignVerifiers: (round, kind = "interview") => callMethod("slcm.admission.clat.verifiers.auto_assign", { round_name: round, kind }, { post: true }),
	verifierBoard: (round) => callMethod("slcm.admission.clat.verifiers.get_verifier_board", { round_name: round }),
};

export const recordLinks = {
	masterSheet: (round) =>
		`/api/method/run_doc_method?${new URLSearchParams({ dt: "CLAT Admission Round", dn: round, method: "download_master_sheet" })}`,
	allotmentTemplate: "/api/method/slcm.admission.clat.importer.download_allotment_template",
	offlineReviewSheet: "/api/method/slcm.admission.clat.offline_bulk.download_offline_review_sheet",
};
