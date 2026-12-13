// Display rules for exam results (same as the old Grades page).

const absent = (c) => c.attendance_status === "Absent";

/** The grade to show: "" (shown as "—") when absent or not graded yet */
export function gradeText(c) {
	return absent(c) || !c.display_grade ? "" : c.display_grade;
}

/** Total marks, only when the publish setting shows totals */
export function totalText(c) {
	if (!c.show_total || absent(c) || c.display_total == null) return "—";
	return c.display_total;
}

/** One marker per grade: Mfa, else RR / R (re-exam), else I (improvement) */
export function marker(c) {
	if (c.mfa === "Yes") return "Mfa";
	if (c.arrear_marker) return c.arrear_marker;
	return c.improved ? "I" : "";
}

/** Pass / Fail / Pending */
export function courseStatus(c) {
	return c.overall_status || "Pending";
}

/** ₹1,234.00 (two decimals, Indian grouping); 0 → "Free" when free=true */
export function rupees(amount, { free = false, decimals = 2 } = {}) {
	const n = Number(amount) || 0;
	if (free && n <= 0) return "Free";
	return "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

// Improvement exam button per state (slcm/student_portal/results.py improvement_state)
export const IMPROVE_BUTTON = {
	paid: { icon: "lucide-badge-check", label: "Paid" },
	registered: { icon: "lucide-user-check", label: "Registered" },
	counter: { icon: "lucide-store", label: "Pay at counter" },
	retry: { icon: "lucide-refresh-cw", label: "Retry payment" },
	full: { icon: "lucide-ban", label: "Seats full" },
	open: { icon: "lucide-trending-up", label: "Improvement exam" },
};

// Assessment status tone (slcm/student_portal/exam_schedule.py _assessment_entry)
export const ASSESSMENT_TONE = { due: "warning", upcoming: "info", open: "success", closed: "neutral", tba: "neutral" };

/** The trend line: SGPA when two or more points have it, else Term %; null when neither has two. */
export function trendSeries(points = []) {
	const sgpa = points.filter((p) => p.sgpa != null);
	if (sgpa.length > 1) return { key: "sgpa", label: "SGPA", points: sgpa };
	const pct = points.filter((p) => p.pct != null);
	if (pct.length > 1) return { key: "pct", label: "Term %", points: pct };
	return null;
}
