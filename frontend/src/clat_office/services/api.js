// Transport helpers for the staff app (signed-in desk users). Only files in services/ import this.
// Frappe v2 API: /api/v2/method/<path>, /api/v2/document/<doctype>/<name>[/method/<method>].
import { forgetAll } from "./cache";

async function request(url, { method = "GET", params, body, form } = {}) {
	const headers = { Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" };
	if (params) url += `?${query(params)}`;
	const opts = { method, credentials: "same-origin", headers };
	if (form) opts.body = form;
	else if (body) {
		headers["Content-Type"] = "application/json";
		opts.body = JSON.stringify(body);
	}
	let res;
	try {
		res = await fetch(url, opts);
	} catch {
		throw Object.assign(new Error("We couldn't reach the server. Check your internet connection."), { network: true });
	}
	const json = await res.json().catch(() => ({}));
	// something was written: lists kept from before it are out of date (the link search is a POST that only reads)
	if (method !== "GET" && !url.endsWith("search.search_link")) forgetAll();
	if (!res.ok) throw toError(json, res.status);
	return json;
}

const enc = encodeURIComponent;

function query(params) {
	const q = new URLSearchParams();
	for (const [k, v] of Object.entries(params)) {
		if (v === undefined || v === null || v === "") continue;
		q.set(k, typeof v === "object" ? JSON.stringify(v) : v);
	}
	return q;
}

/** A whitelisted function; resolves with its return value. */
export async function callMethod(path, params = {}, { post = false } = {}) {
	const url = `/api/v2/method/${path}`;
	const json = post ? await request(url, { method: "POST", body: params }) : await request(url, { params });
	return json.data;
}

/** One document (the server checks read permission). */
export async function getDoc(doctype, name) {
	return (await request(`/api/v2/document/${enc(doctype)}/${enc(name)}`)).data;
}

/** A page of a permission-aware list: { rows, hasNext }. */
export async function getList(doctype, { fields, filters, orderBy, start = 0, limit = 20 } = {}) {
	const json = await request(`/api/v2/document/${enc(doctype)}`, {
		params: { fields, filters, order_by: orderBy, start, limit },
	});
	return { rows: json.data || [], hasNext: !!json.has_next_page };
}

export async function getCount(doctype, filters) {
	return (await request(`/api/v2/doctype/${enc(doctype)}/count`, { params: { filters } })).data;
}

/** A whitelisted document method: { result, doc } (doc = the record after the method ran). */
export async function docMethod(doctype, name, method, params = {}, { post = true } = {}) {
	const url = `/api/v2/document/${enc(doctype)}/${enc(name)}/method/${method}`;
	const json = post ? await request(url, { method: "POST", body: params }) : await request(url, { params });
	return { result: json.data, doc: (json.docs || [])[0] || null };
}

/** Create a document (the server checks create permission); resolves with the saved record. */
export async function insertDoc(doctype, data) {
	return (await request(`/api/v2/document/${enc(doctype)}`, { method: "POST", body: data })).data;
}

/** Save changed fields of a document (the server checks write permission). */
export async function updateDoc(doctype, name, data) {
	return (await request(`/api/v2/document/${enc(doctype)}/${enc(name)}`, { method: "PUT", body: data })).data;
}

/** Delete a document (the server checks delete permission). */
export async function deleteDoc(doctype, name) {
	await request(`/api/v2/document/${enc(doctype)}/${enc(name)}`, { method: "DELETE" });
}

/** Upload a private file; resolves with its file_url. */
/** Upload a file; private unless `isPrivate: false` (e.g. the app logo every user sees). */
export async function uploadFile(file, { isPrivate = true, doctype, docname, fieldname } = {}) {
	const form = new FormData();
	form.append("file", file, file.name);
	form.append("is_private", isPrivate ? "1" : "0");
	if (doctype && docname) {
		form.append("doctype", doctype);
		form.append("docname", docname);
		if (fieldname) form.append("fieldname", fieldname);
	}
	const json = await request("/api/method/upload_file", { method: "POST", form });
	return json.message.file_url;
}

/** GET URL of a method that streams a file. */
export function fileUrl(path, params = {}) {
	return `/api/method/${path}?${query(params)}`;
}

function toError(json, status) {
	const messages = [];
	for (const e of json.errors || []) if (e.message) messages.push(e.message);
	try {
		for (const m of JSON.parse(json._server_messages || "[]")) {
			try {
				messages.push(JSON.parse(m).message);
			} catch {
				messages.push(m);
			}
		}
	} catch {
		/* none */
	}
	const error = new Error(messages[0] || (status === 403 ? "You do not have permission to do this." : "Request failed."));
	error.messages = messages;
	error.status = status;
	return error;
}
