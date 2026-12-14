// Candidate status -> Badge theme, and the stage groups the dashboard counts.
export const STATUS_THEME = {
	Allotted: "gray", "Form Sent": "gray", "Form Submitted": "blue", "Interview Scheduled": "blue", "Correction Review": "orange",
	"Returned for Correction": "amber", "Provisionally Verified": "violet", "Provisionally Accepted": "violet",
	"Fee Pending": "amber", "Fee Paid": "green", "Admission Confirmed": "green", Enrolled: "green",
	Withdrawn: "red", Cancelled: "red", Rejected: "red",
};
export const statusTheme = (s) => STATUS_THEME[s] || "gray";

// CLAT Offline Payment status as the candidate and the Offline Payments Report show it
// (the stored values stay Pending Verification / Accepted / Rejected)
const OFFLINE_LABEL = { "Pending Verification": "Awaiting approval", Accepted: "Approved" };
export const offlineLabel = (s) => OFFLINE_LABEL[s] || s;
export const offlineTheme = (s) => ({ Accepted: "green", Rejected: "red" })[s] || "amber";

export const STAGES = [
	{ label: "Form", icon: "lucide-file-pen", statuses: ["Allotted", "Form Sent"], hint: "Form not submitted yet" },
	{ label: "Verification", icon: "lucide-file-search", statuses: ["Form Submitted", "Interview Scheduled", "Correction Review", "Returned for Correction"], hint: "Interview, document check and correction review" },
	{ label: "Acceptance", icon: "lucide-badge-check", statuses: ["Provisionally Verified", "Provisionally Accepted"], hint: "Consortium fee, then the fee link" },
	{ label: "University Fee", icon: "lucide-indian-rupee", statuses: ["Fee Pending"], hint: "Fee link sent, not paid" },
	{ label: "Admitted", icon: "lucide-graduation-cap", statuses: ["Fee Paid", "Admission Confirmed", "Enrolled"], hint: "Paid, reported or enrolled" },
	{ label: "Closed", icon: "lucide-circle-x", statuses: ["Withdrawn", "Cancelled", "Rejected"], hint: "Withdrawn, cancelled or rejected" },
];
