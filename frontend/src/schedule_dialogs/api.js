// Server calls of the scheduling dialogs. frappeRequest resolves to the
// method's `message` and rejects with an Error carrying `messages`.

import { frappeRequest } from "frappe-ui";

export { errorText } from "@/timetable/sessionLoader.js";

export const TIME_TABLE = "slcm.slcm.doctype.time_table";
export const BULK = `${TIME_TABLE}.bulk_schedule`;
export const COMBINE = `${TIME_TABLE}.combined_class`;

export const get = (url, params = {}) => frappeRequest({ url, method: "GET", params: clean(params) });
export const post = (url, params = {}) => frappeRequest({ url, method: "POST", params });

/** Link search as desk's Link fields do it: [{ value, label, description }]. */
export async function searchLink(doctype, txt, filters = null, pageLength = 20) {
	const rows = await get("frappe.desk.search.search_link", {
		doctype,
		txt: txt || "",
		filters: filters ? JSON.stringify(filters) : undefined,
		page_length: pageLength,
	});
	return (rows || []).map((r) => {
		const label = r.label || r.value;
		const description = r.description && r.description !== label ? r.description : "";
		return { value: r.value, label, description };
	});
}

/** One page of Classes for the class picker; one extra row says there is more. */
export function listClasses({ query, filters, limit }) {
	const like = `%${query}%`;
	return get("frappe.client.get_list", {
		doctype: "Classes",
		fields: JSON.stringify(["name", "course_name", "course", "section", "group_name", "programme", "academic_term", "faculty_name"]),
		filters: JSON.stringify(filters),
		// Only send or_filters when searching: an empty list makes the server return nothing
		or_filters: query ? JSON.stringify([["name", "like", like], ["course_name", "like", like], ["course", "like", like]]) : undefined,
		order_by: "modified desc",
		limit_page_length: limit + 1,
	});
}

/** A class with its faculty, in the order of its Class Faculty table. */
export async function getClass(name) {
	const [cls, faculty] = await Promise.all([
		get("frappe.client.get_value", {
			doctype: "Classes",
			filters: name,
			fieldname: JSON.stringify(["name", "course_name", "course", "section", "group_name", "academic_term"]),
		}),
		get("frappe.client.get_list", {
			doctype: "Class Faculty",
			parent_doctype: "Classes",
			filters: JSON.stringify({ parent: name, parenttype: "Classes" }),
			fields: JSON.stringify(["faculty", "faculty_name", "idx"]),
			order_by: "idx asc",
			limit_page_length: 0,
		}),
	]);
	if (!cls?.name) return null;
	const names = {};
	const ids = [];
	for (const row of faculty || []) {
		if (!row.faculty) continue;
		const id = String(row.faculty);
		if (row.faculty_name) names[id] = row.faculty_name;
		if (!ids.includes(id)) ids.push(id);
	}
	return {
		class_name: cls.name,
		course_name: cls.course_name || cls.course || "",
		group: cls.section || cls.group_name || "",
		section: cls.section || "",
		academic_term: cls.academic_term || "",
		faculty: ids,
		faculty_names: names,
	};
}

export async function getTermEnd(term) {
	const r = await get("frappe.client.get_value", { doctype: "Academic Term", filters: term, fieldname: "term_end_date" });
	return r?.term_end_date || "";
}

export function getVenueCapacities(venues) {
	return get("frappe.client.get_list", {
		doctype: "Venue Master",
		filters: JSON.stringify({ name: ["in", venues] }),
		fields: JSON.stringify(["name", "capacity"]),
		limit_page_length: venues.length,
	});
}

/** Drop undefined params, which would be sent as the text "undefined". */
function clean(params) {
	return Object.fromEntries(Object.entries(params).filter(([, v]) => v !== undefined && v !== null));
}

/** Venue availability for one slot's schedule, cached per dialog (a failed
 * check is dropped so the next open retries). */
export function venueChecker() {
	const requests = new Map();
	return (args) => {
		const key = JSON.stringify(args);
		if (!requests.has(key)) {
			const req = post(`${TIME_TABLE}.venue_availability.get_venue_availability`, args);
			req.catch(() => requests.delete(key));
			requests.set(key, req);
		}
		return requests.get(key);
	};
}
