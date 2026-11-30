// Attendance display helpers: the Faculty Portal Settings thresholds and labels
// (Attendance Thresholds: Good ≥ good, Low ≥ warning, otherwise Critical).
import { session } from "../../stores/session";
import { attendanceBand as band } from "../../utils/attendance";

/** One rule for the whole portal (utils/attendance.js); a missing % counts as 0 here. */
export function attendanceBand(pct) {
	return band(Number(pct) || 0, session.settings);
}

// Full class names, so Tailwind keeps them
export const TONE_TEXT = { success: "text-fp-success", warning: "text-fp-warning", danger: "text-fp-danger" };
export const TONE_BG = { success: "bg-fp-success", warning: "bg-fp-warning", danger: "bg-fp-danger" };

/** Session status → badge tone + icon (Marked, Pending, Active, Upcoming, Cancelled, Postponed) */
export const SESSION_STATUS = {
	Marked: { tone: "success", icon: "lucide-circle-check-big" },
	Pending: { tone: "danger", icon: "lucide-circle-alert" },
	Active: { tone: "info", icon: "lucide-circle-dot" },
	Upcoming: { tone: "neutral", icon: "lucide-clock" },
	Cancelled: { tone: "neutral", icon: "lucide-calendar-x" },
	Postponed: { tone: "warning", icon: "lucide-calendar-clock" },
};

/** CSV text with spreadsheet formulas neutralised (a cell starting = + - @ is not run by Excel). */
export function toCsv(columns, rows) {
	const cell = (v) => {
		let s = v === null || v === undefined ? "" : String(v);
		if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
		return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
	};
	return [columns.map((c) => cell(c.label)).join(","), ...rows.map((r) => columns.map((c) => cell(r[c.key])).join(","))].join("\n");
}

export function downloadCsv(filename, text) {
	const blob = new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" });
	const a = document.createElement("a");
	a.href = URL.createObjectURL(blob);
	a.download = filename;
	document.body.appendChild(a);
	a.click();
	a.remove();
	setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
