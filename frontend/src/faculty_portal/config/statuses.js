// Status word → tone for StatusBadge. Tones map to the Faculty Portal Settings status colours
// (success / warning / danger / info) or neutral grey. Add new status words here, never in a page.

const TONES = {
	success: ["Paid", "Approved", "Settled", "Completed", "Captured", "Active", "Present", "Pass", "Enrolled", "Waived", "Eligible"],
	danger: ["Overdue", "Unpaid", "Failed", "Payment Failed", "Rejected", "Absent", "Fail", "Detained", "Dropped", "Not Eligible"],
	warning: ["Partially Paid", "Pending", "Payment Initiated", "Authorized", "Queued", "Scheduled", "Low Attendance", "On Hold", "Suspended"],
	neutral: ["Cancelled", "Graduated", "Alumni", "Reversed", "Inactive"],
};

const BY_STATUS = Object.fromEntries(Object.entries(TONES).flatMap(([tone, words]) => words.map((w) => [w, tone])));

export function statusTone(status) {
	return BY_STATUS[status] || "neutral";
}

// Icon per tone (lucide)
export const TONE_ICONS = {
	success: "lucide-circle-check",
	danger: "lucide-circle-alert",
	warning: "lucide-clock",
	info: "lucide-info",
	neutral: "",
};
