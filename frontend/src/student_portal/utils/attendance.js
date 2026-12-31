// Attendance % bands from Student Portal Settings > Attendance Thresholds (Good ≥ good threshold,
// Low ≥ warning threshold, else Critical), with the admin's labels.
export function attendanceBand(pct, s = {}) {
	if (pct === null || pct === undefined || pct === "") return null;
	const good = Number(s.att_good_threshold ?? 75);
	const warn = Number(s.att_warn_threshold ?? 60);
	const n = Number(pct);
	if (n >= good) return { tone: "success", label: s.att_label_good || "Good" };
	if (n >= warn) return { tone: "warning", label: s.att_label_warn || "Low" };
	return { tone: "danger", label: s.att_label_danger || "Critical" };
}

// Full class names, so Tailwind keeps them
export const TONE_TEXT = { success: "text-sp-success", warning: "text-sp-warning", danger: "text-sp-danger" };
export const TONE_BAR = { success: "bg-sp-success", warning: "bg-sp-warning", danger: "bg-sp-danger" };
