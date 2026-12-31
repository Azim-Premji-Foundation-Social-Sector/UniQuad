// Colours of calendar items: the layer colour, and for Time Table classes their attendance state
// (same legend as the old portal: Active, Pending, Marked, Upcoming; Cancelled struck through).
import { LAYERS } from "../../composables/useCalendar";

const LAYER_COLOR = Object.fromEntries(LAYERS.map((l) => [l.key, l.color]));

export const STATUS = [
	{ key: "Active", label: "Active", color: "var(--fp-success)" },
	{ key: "Pending", label: "Pending", color: "#d97706" },
	{ key: "Marked", label: "Marked", color: "var(--fp-accent)" },
	{ key: "Upcoming", label: "Upcoming", color: "color-mix(in srgb, var(--fp-accent) 35%, white)" },
];
const STATUS_COLOR = Object.fromEntries(STATUS.map((s) => [s.key, s.color]));

export function itemColor(item) {
	return LAYER_COLOR[item.layer] || "var(--ink-gray-5)";
}
export function statusColor(item) {
	return STATUS_COLOR[item.status] || "";
}
/** Opens the attendance tool (a Time Table class with its session, not cancelled). */
export function opensSession(item) {
	return item.layer === "timetable" && !!item.session && item.status !== "Cancelled";
}
export function timeLabel(item) {
	if (item.all_day || !item.start_time) return "All day";
	return item.end_time ? `${fmt(item.start_time)} – ${fmt(item.end_time)}` : fmt(item.start_time);
}
/** "13:05" → "1:05 PM" */
export function fmt(hhmm) {
	const [h, m] = String(hhmm || "").split(":").map(Number);
	if (Number.isNaN(h)) return "";
	return `${h % 12 || 12}:${String(m || 0).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
export function hint(item) {
	if (!opensSession(item)) return "Click to view";
	const oh = item.kind === "oh" ? " (Office Hours)" : "";
	if (item.status === "Marked") return `Click to view / edit attendance${oh}`;
	if (item.status === "Pending" || item.status === "Active") return `Click to mark attendance${oh}`;
	return `Click to view${oh}`;
}
