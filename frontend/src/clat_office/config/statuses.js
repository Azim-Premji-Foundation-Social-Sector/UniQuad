// Candidate status -> Badge theme, and the stage groups the dashboard counts.
export const STATUS_THEME = {
	Allotted: "gray", "Form Sent": "gray", "Form Submitted": "blue", "Interview Scheduled": "blue", "Correction Review": "blue",
	"Returned for Correction": "amber", "Provisionally Verified": "violet", "Provisionally Accepted": "violet",
	"Fee Pending": "amber", "Fee Paid": "green", "Admission Confirmed": "green", Enrolled: "green",
	Withdrawn: "red", Cancelled: "red", Rejected: "red",
};
export const statusTheme = (s) => STATUS_THEME[s] || "gray";

// CLAT Offline Payment status as the candidate and the Offline Payments Report show it
// (the stored values stay Pending Verification / Accepted / Rejected)
const OFFLINE_LABEL = { "Pending Verification": "Awaiting Approval", Accepted: "Approved" };
export const offlineLabel = (s) => OFFLINE_LABEL[s] || s;
export const offlineTheme = (s) => ({ Accepted: "green", Rejected: "red" })[s] || "amber";

// theme: the colour of the statuses in the stage (dashboard pipeline and bars); amber stays free for
// "the office acts next", so University Fee (waiting on the candidate) is teal
export const STAGES = [
	{ label: "Form", theme: "gray", icon: "lucide-file-pen", statuses: ["Allotted", "Form Sent"], hint: "Form not submitted yet" },
	{ label: "Verification", theme: "blue", icon: "lucide-file-search", statuses: ["Form Submitted", "Interview Scheduled", "Correction Review", "Returned for Correction"], hint: "Interview, document check and correction review" },
	{ label: "Acceptance", theme: "violet", icon: "lucide-badge-check", statuses: ["Provisionally Verified", "Provisionally Accepted"], hint: "Consortium fee, then the fee link" },
	{ label: "University Fee", theme: "teal", icon: "lucide-indian-rupee", statuses: ["Fee Pending"], hint: "Fee link sent, not paid" },
	{ label: "Admitted", theme: "green", icon: "lucide-graduation-cap", statuses: ["Fee Paid", "Admission Confirmed", "Enrolled"], hint: "Paid, reported or enrolled" },
	{ label: "Closed", theme: "red", icon: "lucide-circle-x", statuses: ["Withdrawn", "Cancelled", "Rejected"], hint: "Withdrawn, cancelled or rejected" },
];

// Bar / dot fill per Badge theme (semantic tokens, so dark mode follows)
export const THEME_FILL = {
	// mid shades: at least 3:1 on white, so a dot or bar segment never fades into the card
	gray: "bg-surface-gray-7", blue: "bg-surface-blue-6", violet: "bg-surface-violet-7", amber: "bg-surface-amber-7",
	orange: "bg-surface-amber-7", teal: "bg-surface-teal-7", green: "bg-surface-green-7", red: "bg-surface-red-6",
};

// Statuses where the office acts next (dashboard "Office to-do" tile and Needs attention)
export const OFFICE_TODO = ["Form Submitted", "Interview Scheduled", "Correction Review", "Fee Paid"];
