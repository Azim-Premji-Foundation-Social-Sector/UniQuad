// The ONLY file that names the CLAT backend for the staff app. Every call is checked on the
// server: candidate actions (CLAT Admission Candidate action_*), bulk_action, the round's methods,
// slcm.admission.clat.interview_slots and slcm.admission.clat.office.
import { callMethod, docMethod, fileUrl, getCount, getDoc, getList, insertDoc, updateDoc, uploadFile } from "./api";

const CANDIDATE = "CLAT Admission Candidate";
const ROUND = "CLAT Admission Round";
const OFFICE = "slcm.admission.clat.office.";
const FIELD_CHANGES = "slcm.admission.clat.field_changes.";
const SLOTS = "slcm.admission.clat.interview_slots.";
const BULK_MAIL = "slcm.admission.clat.bulk_mail.";

export const LIST_FIELDS = [
	"name", "candidate_name", "admit_card_number", "clat_rank", "allotted_category", "clat_programme", "programme_level",
	"admission_round", "status", "interview_date", "interview_time", "university_fee_status", "net_fee_payable", "modified",
];

export const officeApi = {
	boot: () => callMethod(OFFICE + "get_boot"),
	// requests to change a locked portal field (slcm/admission/clat/field_changes.py)
	fieldChangeRequests: (status) => callMethod(FIELD_CHANGES + "list_requests", { status }),
	decideFieldChange: (name, decision, note) =>
		callMethod(FIELD_CHANGES + "decide_request", { name, decision, note: note || "" }, { post: true }),
	// Helpdesk page: CLAT tickets the user may see (slcm/admission/clat/helpdesk.py office_tickets)
	// filters: Custom filter rows as [field, operator, value] (checked on the server)
	tickets: (tab, search, start, filters) =>
		callMethod("slcm.admission.clat.helpdesk.office_tickets", { tab, search: search || undefined, start: start || 0, filters: filters?.length ? JSON.stringify(filters) : undefined }),
	// ticked tickets: what the user may do, edit one field, delete (CLAT admins; checked again on the server)
	ticketActions: () => callMethod("slcm.admission.clat.helpdesk.office_ticket_actions"),
	updateTickets: (names, fieldname, value) =>
		callMethod("slcm.admission.clat.helpdesk.office_update_tickets", { names, fieldname, value: value || "" }, { post: true }),
	deleteTickets: (names) => callMethod("slcm.admission.clat.helpdesk.office_delete_tickets", { names }, { post: true }),
	ticketFilterFields: () => callMethod("slcm.admission.clat.helpdesk.office_ticket_filter_fields"),
	logout: () => callMethod("logout", {}, { post: true }),
	// rounds: names to limit the figures to; none: every round
	overview: (rounds = []) => callMethod(OFFICE + "get_overview", { admission_round: rounds.length ? rounds : undefined }),
	// who changed a programme's Fee Structure and what, with the fee recalculations that followed
	// Settings → Wording on fee documents: the standard wording, and the text for one candidate (not saved)
	documentWordingDefaults: () => callMethod(OFFICE + "get_document_wording_defaults"),
	previewDocumentWording: (fieldname, template) =>
		callMethod(OFFICE + "preview_document_wording", { fieldname, template: template || "" }, { post: true }),
	feeStructureLog: (programme) => callMethod("slcm.admission.doctype.clat_programme.clat_programme.get_fee_structure_log", { programme }),

	candidates: (opts) => getList(CANDIDATE, { fields: LIST_FIELDS, ...opts }),
	countCandidates: (filters) => getCount(CANDIDATE, filters),
	candidate: (name) => getDoc(CANDIDATE, name),
	/** Run an action_* method; resolves with { result, doc }. */
	candidateAction: (name, method, params) => docMethod(CANDIDATE, name, method, params),
	previewMail: (name, mailType) => docMethod(CANDIDATE, name, "action_preview_mail", { mail_type: mailType }, { post: false }),
	deficiencySuggestion: (name) => docMethod(CANDIDATE, name, "action_deficiency_suggestion", {}, { post: false }),
	bulk: (names, action, params) =>
		callMethod("slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate.bulk_action", { names, action, params }, { post: true }),
	verifierTeams: () => callMethod("slcm.admission.clat.get_verifier_teams"),
	// Candidates → Send mail: one mail per ticked candidate, from a CLAT template or written here
	bulkMailOptions: () => callMethod(BULK_MAIL + "get_options"),
	bulkMailTemplate: (template) => callMethod(BULK_MAIL + "get_template", { template }),
	uploadAttachment: (file) => uploadFile(file),
	sendBulkMail: (names, { subject, body, attachments, template }) =>
		callMethod(BULK_MAIL + "send_bulk_mail", { names, subject, body, attachments, template: template || undefined }, { post: true }),

	round: (name) => getDoc(ROUND, name),
	roundSummary: async (name) => (await docMethod(ROUND, name, "get_summary", {}, { post: false })).result,
	runStageAction: async (name, action) => (await docMethod(ROUND, name, "run_stage_action", { action })).result,

	/** A new round (Candidates → Import allotment list → New round): programme, academic year and the
	 *  fixed dates copied from the latest round of the same programme; the form / verification / fee
	 *  dates from D. Verifier teams are not copied: the round uses its programme's (Programmes →
	 *  Verifier teams). The server checks create permission and the round rules. */
	createRound: async (values, datesFromD) => {
		const latest = (await getList(ROUND, { fields: ["name"], filters: { clat_programme: values.clat_programme }, orderBy: "creation desc", limit: 1 })).rows[0];
		const base = latest ? await getDoc(ROUND, latest.name) : {};
		const copy = {};
		for (const f of ["programme", "academic_year", "notification", "notification_date", "reporting_date", "orientation_date", "class_xii_deadline"]) {
			if (base[f] !== undefined && base[f] !== null && base[f] !== "") copy[f] = base[f];
		}
		const doc = {
			...copy,
			...values,
			...datesFromD(values),
			status: "Active",
		};
		return insertDoc(ROUND, doc);
	},
	// Mail Templates editor: the template, saving it, and the preview with a candidate (not sent)
	mailTemplate: (name) => getDoc("Email Template", name),
	saveMailTemplate: (name, values) => updateDoc("Email Template", name, values),
	previewMail: (subject, body, candidate) =>
		callMethod(OFFICE + "preview_mail_template", { subject, body, ...(candidate ? { candidate } : {}) }, { post: true }),
	/** Add or change one interview slot of a round (slot.name: the row to change; none: a new slot).
	 *  The round's save checks it (capacity, https link, mailed slots keep their time and link). */
	saveSlot: async (round, slot) => {
		const doc = await getDoc(ROUND, round);
		const rows = doc.interview_slots || [];
		const next = slot.name ? rows.map((r) => (r.name === slot.name ? { ...r, ...slot } : r)) : [...rows, slot];
		return updateDoc(ROUND, round, { interview_slots: next });
	},
	slotOverview: (round) => callMethod(SLOTS + "get_slot_overview", { round_name: round }),
	importSlotSheet: async (round, file) =>
		callMethod(SLOTS + "import_slot_sheet", { round_name: round, file_url: await uploadFile(file) }, { post: true }),
	// candidates: ticked rows on the Candidates list (only those are placed); empty = everyone waiting
	assignSlots: (round, sendMail, candidates) =>
		callMethod(SLOTS + "assign_round_slots", { round_name: round, send_mail: sendMail ? 1 : 0, ...(candidates?.length ? { candidates } : {}) }, { post: true }),
};

export const officeLinks = {
	slotSheet: (round) => fileUrl(SLOTS + "download_slot_sheet", { round_name: round }),
	// a fee PDF, always one page; kind: e_receipt / receipt / certificate (receipt.py FORMATS)
	feePdf: (candidate, kind) => fileUrl("slcm.admission.clat.receipt.download_fee_document", { candidate, kind }),
	// an approved bank transfer's own Electronic Fee Receipt (part payments included)
	paymentReceipt: (payment) => fileUrl("slcm.admission.clat.receipt.download_payment_receipt", { payment }),
	// the filled form the candidate downloads on the portal (kind: annexure / admit_card_undertaking)
	candidateForm: (candidate, kind) => fileUrl("slcm.admission.clat.annexure.download_for_candidate", { candidate, kind }),
	file: (url) => (typeof url === "string" && url.startsWith("/") && !url.startsWith("//") ? url : ""),
};
