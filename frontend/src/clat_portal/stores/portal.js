// Cross-page state of the CLAT portal: the candidate's session token, the record from
// get_portal_data, the form draft every tab shares (Form, Submit), and the login screen.
// A plain reactive store, as the Student Portal: one piece of shared state, so no Pinia.
import { dialog } from "frappe-ui";
import { reactive } from "vue";
import { AUTH_METHODS, authApi, portalApi } from "../services/clat";
import { allFields, DECLARATIONS } from "../config/schema";
import { errorMessage } from "../../shared/clat/notify";
import { readAsDataUrl } from "../../shared/clat/format";

const SESSION_KEY = "clat_portal_session"; // same key as the old portal: a signed-in tab stays signed in
const DRAFT_KEY = "clat_portal_draft";

function readBoot() {
	try {
		return JSON.parse(document.getElementById("clat-boot")?.textContent || "{}");
	} catch {
		return {};
	}
}
const stored = (key) => {
	try {
		return sessionStorage.getItem(key) || "";
	} catch {
		return ""; // storage blocked
	}
};

// A mailed password-reset link: /clat-admission?reset=<token>. Old mails carried ?token=...,
// which no longer opens the record. Drop any query from the address bar either way.
const params = new URLSearchParams(window.location.search);
const resetToken = params.get("reset") || "";
// back from Easebuzz's payment page (/clat-admission/fee?payment_ref=…): the Fee step checks the payment once
const returnedFromPayment = params.has("payment_ref");
if (window.location.search) history.replaceState(null, "", window.location.pathname + window.location.hash);

export const boot = readBoot(); // { university_name, short_name, admissions_email }

export const portal = reactive({
	token: resetToken ? "" : stored(SESSION_KEY),
	state: null, // get_portal_data
	paymentReturn: returnedFromPayment,
	loading: false,
	loadError: "",
	draft: {}, // the form as typed (fields, declarations, schooling rows)
	errors: {}, // field -> message, after a submit check
	payNotice: null, // { theme, text }: the outcome of the last checkout
	auth: { mode: resetToken ? "reset" : "admit", message: "", ok: false, admit: "" },
	resetToken,
});

export function showAuth(mode, message = "", ok = false) {
	Object.assign(portal.auth, { mode, message, ok });
}

function setToken(token) {
	portal.token = token || "";
	try {
		if (portal.token) sessionStorage.setItem(SESSION_KEY, portal.token);
		else sessionStorage.removeItem(SESSION_KEY);
	} catch {
		/* storage blocked */
	}
}

/** A 403 outside login means the session ended: keep what was typed, show the login. */
async function guarded(name, fn) {
	try {
		return await fn();
	} catch (err) {
		if (err.status === 403 && !AUTH_METHODS.has(name)) sessionEnded(errorMessage(err));
		throw err;
	}
}

function buildDraft(state) {
	const c = state.candidate || {};
	const draft = {};
	for (const f of allFields(state.profile)) draft[f] = c[f] ?? "";
	// unset Int / Float fields come back as 0: shown empty
	for (const f of ["class_x_year", "class_x_percentage", "class_xii_year", "class_xii_percentage", "llb_year", "llb_percentage"]) {
		if (!draft[f]) draft[f] = "";
	}
	if (!draft.parents_unavailable) draft.parents_unavailable = "No";
	// LL.M. only (the questions are not on the BA LLB form): blank counts as No on the server too
	if (state.profile?.programme_level === "PG") for (const f of ["father_deceased", "mother_deceased"]) if (!draft[f]) draft[f] = "No";
	if (!draft.class_xii_status) draft.class_xii_status = "Passed";
	for (const [f] of DECLARATIONS) draft[f] = !!c[f];
	draft.schooling = (state.schooling?.length ? state.schooling : [{}]).map((r) => ({
		institution_name: r.institution_name || "", city: r.city || "",
		year_of_joining: r.year_of_joining || "", year_of_leaving: r.year_of_leaving || "",
	}));
	return draft;
}

function setState(state) {
	portal.state = state;
	portal.draft = buildDraft(state);
	portal.errors = {};
}

export const lockedFields = () => new Set(portal.state?.locked_fields || []);

/** What save_form receives: locked (CLAT) fields and the guardian, while not asked for, are left out. */
function formData() {
	const d = portal.draft;
	const locked = lockedFields();
	const data = {};
	for (const f of allFields(portal.state.profile)) {
		if (locked.has(f)) continue;
		if (f.startsWith("guardian_") && d.parents_unavailable !== "Yes") continue;
		data[f] = d[f] ?? "";
	}
	for (const [f] of DECLARATIONS) data[f] = d[f] ? 1 : 0;
	if (portal.state.profile.is_karnataka_student) data.schooling = d.schooling;
	return data;
}

export async function load() {
	portal.loading = true;
	portal.loadError = "";
	try {
		setState(await guarded("getData", () => portalApi.getData(portal.token)));
		return restoreDraft();
	} catch (err) {
		if (portal.token) portal.loadError = errorMessage(err);
		return 0;
	} finally {
		portal.loading = false;
	}
}

/** Save the form (submit = false: draft). Throws on a server refusal. */
export async function saveForm(submit) {
	const state = await guarded("saveForm", () => portalApi.saveForm(portal.token, formData(), submit));
	setState(state);
}

export async function uploadDocument(documentType, file) {
	const filedata = await readAsDataUrl(file);
	// keep what was typed: the record is reloaded from the server after the upload
	const s = portal.state;
	if (s.editable && !s.corrections_only && documentType !== "__class_xii_final__") await saveForm(false);
	await guarded("uploadDocument", () => portalApi.uploadDocument(portal.token, documentType, file.name, filedata));
	await load();
}

/** Take an upload back. What was typed on the form is saved first (the record comes back fresh). */
export async function removeDocument(documentType) {
	const s = portal.state;
	if (s.editable && !s.corrections_only) await saveForm(false);
	setState(await guarded("removeDocument", () => portalApi.removeDocument(portal.token, documentType)));
}

export async function submitUndertaking(name, accept, file) {
	const filedata = file ? await readAsDataUrl(file) : null;
	await guarded("submitUndertaking", () =>
		portalApi.submitUndertaking(portal.token, name, accept ? 1 : 0, file ? file.name : null, filedata));
	await load();
}

export async function submitOfflinePayment(data, file) {
	const filedata = await readAsDataUrl(file);
	setState(await guarded("submitOfflinePayment", () => portalApi.submitOfflinePayment(portal.token, data, file.name, filedata)));
}

/** Ask to change a locked field. Keeps what was typed in the form but not saved yet. */
export async function requestFieldChange(field, reason) {
	const typed = { ...portal.draft };
	const state = await guarded("requestFieldChange", () => portalApi.requestFieldChange(portal.token, field, reason));
	setState(state);
	const locked = lockedFields();
	for (const [f, v] of Object.entries(typed)) if (!locked.has(f)) portal.draft[f] = v;
}

// Helpdesk tab: files go as { filename, filedata } (base64), checked again on the server
const asUploads = (files) => Promise.all(files.map(async (f) => ({ filename: f.name, filedata: await readAsDataUrl(f) })));
export const loadTickets = () => guarded("tickets", () => portalApi.tickets(portal.token));
export const loadTicket = (ticket) => guarded("ticket", () => portalApi.ticket(portal.token, ticket));
export async function createTicket(data, files) {
	const uploads = await asUploads(files);
	return guarded("createTicket", () => portalApi.createTicket(portal.token, data, uploads));
}
export async function replyTicket(ticket, message, files) {
	const uploads = await asUploads(files);
	return guarded("replyTicket", () => portalApi.replyTicket(portal.token, ticket, message, uploads));
}
// feedback: { feedback, feedback_extra } when Helpdesk asks for a rating
export const closeTicket = (ticket, feedback = {}) => guarded("closeTicket", () => portalApi.closeTicket(portal.token, ticket, feedback));

export const createFeeOrder = () => guarded("createFeeOrder", () => portalApi.createFeeOrder(portal.token));
export const verifyFeePayment = (resp) => guarded("verifyFeePayment", () => portalApi.verifyFeePayment(portal.token, resp));
export async function checkFeePayment() {
	setState(await guarded("checkFeePayment", () => portalApi.checkFeePayment(portal.token)));
}

// ---------------------------------------------------------------- login / logout

export async function signedIn(token) {
	setToken(token);
	showAuth("admit");
	return load();
}

export function sessionEnded(message) {
	stashDraft();
	setToken("");
	portal.state = null;
	showAuth("admit", message || "Your session has ended. Please log in again.");
}

export async function logout() {
	const token = portal.token;
	setToken("");
	portal.state = null;
	if (!token) return; // the session already ended (sessionEnded showed the login)
	try {
		await authApi.logout(token);
	} catch {
		/* already gone */
	}
	showAuth("admit", "You have logged out.", true);
}

/** Typed on the form but not saved yet (only while the form can still be changed). */
export function hasUnsavedChanges() {
	const s = portal.state;
	if (!s?.editable || s.corrections_only) return false;
	return JSON.stringify(portal.draft) !== JSON.stringify(buildDraft(s));
}

let logoutAsked = false; // one popup at a time, however often Log out is clicked

/** Log out after the candidate confirms; warns when the form has unsaved changes. */
export function confirmLogout() {
	if (logoutAsked || !portal.token) return;
	logoutAsked = true;
	const unsaved = hasUnsavedChanges();
	dialog.confirm({
		title: "Log out?",
		message: unsaved
			? "You have changes on the application form that are not saved. They will be lost if you log out now. Click Cancel and then Save draft to keep them."
			: "You will need your CLAT Admit Card number and password to log in again.",
		theme: unsaved ? "amber" : undefined,
		icon: "lucide-log-out",
		confirmLabel: "Log out",
		onConfirm: async () => {
			try {
				await logout();
			} finally {
				logoutAsked = false;
			}
		},
		onCancel: () => {
			logoutAsked = false;
		},
	});
}

// What the candidate typed survives a session that ends mid-form (kept only in this browser tab).
function stashDraft() {
	try {
		const s = portal.state;
		if (!s || !s.editable || s.corrections_only) return;
		sessionStorage.setItem(DRAFT_KEY, JSON.stringify({ admit: s.profile.admit_card_number, data: portal.draft }));
	} catch {
		/* storage blocked */
	}
}

/** Put back a stashed draft after logging in again; returns how many fields changed. */
function restoreDraft() {
	let draft = null;
	try {
		draft = JSON.parse(sessionStorage.getItem(DRAFT_KEY) || "null");
		sessionStorage.removeItem(DRAFT_KEY);
	} catch {
		return 0;
	}
	const s = portal.state;
	if (!draft || !s?.editable || draft.admit !== s.profile.admit_card_number) return 0;
	const locked = lockedFields();
	let n = 0;
	for (const [f, v] of Object.entries(draft.data || {})) {
		if (locked.has(f) || !(f in portal.draft)) continue;
		if (JSON.stringify(portal.draft[f]) !== JSON.stringify(v)) {
			portal.draft[f] = v;
			n++;
		}
	}
	return n;
}

export { authApi };
