// What the dialogs need from the desk page they open on (window.frappe):
// the system date format, today in the system time zone, routes and the
// server's realtime progress.

import { dayjs } from "frappe-ui";

const desk = () => window.frappe;

/** The system date format as a dayjs format: "dd-mm-yyyy" -> "DD-MM-YYYY". */
export function dateFormat() {
	const fmt = desk()?.boot?.sysdefaults?.date_format || "dd-mm-yyyy";
	return fmt.replace(/d/g, "D").replace(/y/g, "Y").replace(/m/g, "M");
}

export function formatDate(iso) {
	return iso ? dayjs(iso).format(dateFormat()) : "";
}

/** "12-01-2027 → 30-04-2027", or one date for a one-time session. */
export function formatRange(from, to) {
	return to && to !== from ? `${formatDate(from)} → ${formatDate(to)}` : formatDate(from);
}

export function today() {
	return desk()?.datetime?.get_today?.() || dayjs().format("YYYY-MM-DD");
}

export function formLink(doctype, name) {
	const slug = doctype.toLowerCase().replace(/ /g, "-");
	return `/app/${slug}/${encodeURIComponent(name)}`;
}

export function openList(doctype, routeOptions) {
	const frappe = desk();
	if (!frappe) return;
	frappe.route_options = routeOptions;
	frappe.set_route("List", doctype);
}

/** The Time Table page (/app/timetable) showing only the sessions just
 * created. created: { academic_term, series: [first session of each series],
 * first_date, label }. The page reads it from route_options (timetable.js). */
export function openTimeTable(created) {
	const frappe = desk();
	if (!frappe) return;
	frappe.route_options = { created_sessions: created };
	if (frappe.get_route()[0] === "timetable") {
		// Already there: the route does not change, so tell the page directly
		document.dispatchEvent(new CustomEvent("slcm-timetable-show-created"));
	} else {
		frappe.set_route("timetable");
	}
}

export function openForm(doctype, name) {
	desk()?.set_route("Form", doctype, name);
}

/** Calls handler({ label, done, total }) for each time_table_bulk_progress
 * event while a create runs. Returns the function that stops listening. */
export function onBulkProgress(handler) {
	const realtime = desk()?.realtime;
	if (!realtime) return () => {};
	realtime.on("time_table_bulk_progress", handler);
	return () => realtime.off("time_table_bulk_progress", handler);
}
