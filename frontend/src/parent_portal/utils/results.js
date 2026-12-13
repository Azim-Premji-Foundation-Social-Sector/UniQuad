// Display rules for a course result (same as the old Grades page and the student portal).

const absent = (c) => c.attendance_status === "Absent";

/** The grade to show: "—" when absent or not graded yet */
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
