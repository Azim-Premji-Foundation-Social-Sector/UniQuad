// The ONLY file that names the CLAT backend for the staff app. Every call is checked on the
// server: candidate actions (CLAT Admission Candidate action_*), bulk_action, the round's methods,
// slcm.admission.clat.interview_slots and slcm.admission.clat.office.
import { callMethod, docMethod, fileUrl, getCount, getDoc, getList, uploadFile } from "./api";

const CANDIDATE = "CLAT Admission Candidate";
const ROUND = "CLAT Admission Round";
const OFFICE = "slcm.admission.clat.office.";
const SLOTS = "slcm.admission.clat.interview_slots.";

export const LIST_FIELDS = [
	"name", "candidate_name", "admit_card_number", "clat_rank", "allotted_category", "programme_level",
	"admission_round", "status", "interview_date", "interview_time", "university_fee_status", "net_fee_payable", "modified",
];

export const officeApi = {
	boot: () => callMethod(OFFICE + "get_boot"),
	logout: () => callMethod("logout", {}, { post: true }),
	overview: (round) => callMethod(OFFICE + "get_overview", { admission_round: round || undefined }),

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

	round: (name) => getDoc(ROUND, name),
	roundSummary: async (name) => (await docMethod(ROUND, name, "get_summary", {}, { post: false })).result,
	runStageAction: async (name, action) => (await docMethod(ROUND, name, "run_stage_action", { action })).result,

	slotOverview: (round) => callMethod(SLOTS + "get_slot_overview", { round_name: round }),
	importSlotSheet: async (round, file) =>
		callMethod(SLOTS + "import_slot_sheet", { round_name: round, file_url: await uploadFile(file) }, { post: true }),
	assignSlots: (round, sendMail) => callMethod(SLOTS + "assign_round_slots", { round_name: round, send_mail: sendMail ? 1 : 0 }, { post: true }),
};

export const officeLinks = {
	slotSheet: (round) => fileUrl(SLOTS + "download_slot_sheet", { round_name: round }),
	pdf: (name, format) =>
		fileUrl("frappe.utils.print_format.download_pdf", { doctype: CANDIDATE, name, format, no_letterhead: 1 }),
	file: (url) => (typeof url === "string" && url.startsWith("/") && !url.startsWith("//") ? url : ""),
};
