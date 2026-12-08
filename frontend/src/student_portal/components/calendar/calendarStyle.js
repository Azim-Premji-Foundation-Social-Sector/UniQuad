// Display helpers for calendar items (layer colour, times, dates).
import { LAYERS } from "../../composables/useStudentCalendar";

const BY_KEY = Object.fromEntries(LAYERS.map((l) => [l.key, l]));

export function layerOf(item) {
	return BY_KEY[item?.layer] || { label: "", item: "", color: "var(--ink-gray-5)", icon: "lucide-calendar" };
}
export function itemColor(item) {
	return layerOf(item).color;
}
/** "13:05" → "1:05 PM" */
export function fmt(hhmm) {
	const [h, m] = String(hhmm || "").split(":").map(Number);
	if (Number.isNaN(h)) return "";
	return `${h % 12 || 12}:${String(m || 0).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
export function timeLabel(item) {
	if (item.all_day || !item.start_time) return "All day";
	return item.end_time ? `${fmt(item.start_time)} – ${fmt(item.end_time)}` : fmt(item.start_time);
}
function long(s) {
	const [y, m, d] = String(s).split("-").map(Number);
	return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: "short", day: "2-digit", month: "short", year: "numeric" });
}
export function dateLabel(item) {
	if (!item?.start_date) return "";
	return item.end_date && item.end_date !== item.start_date ? `${long(item.start_date)} – ${long(item.end_date)}` : long(item.start_date);
}
