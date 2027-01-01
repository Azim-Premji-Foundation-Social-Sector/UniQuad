// The sidebar: every CLAT area of the office app. `key` matches slcm.admission.clat.office.RECORDS
// (the server serves nothing else); `route` overrides the generic list for areas with their own pages.
export const SECTIONS = [
	{ group: "Admissions", key: "dashboard", label: "Dashboard", icon: "lucide-layout-dashboard", route: { name: "dashboard" }, always: true },
	{ group: "Admissions", key: "candidates", label: "Candidates", singular: "Candidate", icon: "lucide-users", route: { name: "candidates" }, detail: "candidate", match: ["candidates", "candidate"] },
	{ group: "Admissions", key: "rounds", label: "Master", singular: "Round", icon: "lucide-calendar-range", route: { name: "rounds" }, detail: "round", match: ["rounds", "round"], description: "Allotment-list rounds" },
	// approvers only (CLAT Settings → Rules → Who approves): boot.can.decide_field_changes
	{ group: "Admissions", key: "change-requests", label: "Change Requests", icon: "lucide-file-pen-line", route: { name: "change-requests" }, can: "decide_field_changes" },
	// readers of HD Tickets (boot.can.helpdesk); Helpdesk shows an agent their teams' tickets
	{ group: "Admissions", key: "offline-payments", label: "Offline Payments", singular: "Offline Payment", icon: "lucide-landmark", leadColumns: ["receipt_number", "candidate"], description: "Bank transfer details candidates sent with their proof: check them and accept or reject" },
	// write access to offline payments: boot.can.approve_offline (the server checks each payment again)
	{ group: "Admissions", key: "offline-approval", label: "Payment Approval", icon: "lucide-list-checks", route: { name: "offline-approval" }, can: "approve_offline", description: "Tick bank transfers awaiting approval and approve or reject them together" },
	{ group: "Admissions", key: "payments", label: "Payments", singular: "Payment", icon: "lucide-indian-rupee", description: "Online and recorded fee payments of CLAT candidates (view only)" },
	{ group: "Setup", key: "programmes", label: "Programmes", singular: "Programme", icon: "lucide-graduation-cap", description: "Each programme admitted through CLAT: level, fee structure, its own mails and links" },
	{ group: "Setup", key: "undertakings", label: "Undertakings", singular: "Undertaking", icon: "lucide-file-signature", description: "Forms candidates sign and upload once you switch them on" },
	{ group: "Setup", key: "mail-templates", label: "Mail Templates", singular: "Mail Template", icon: "lucide-mail", description: "The wording of every CLAT mail (names start with “CLAT - ”)", namePrefix: "CLAT - " },
	{ group: "Setup", key: "reminder-log", label: "Reminder Log", singular: "Reminder", icon: "lucide-bell-ring", description: "Reminder mails sent by the daily job (view only)" },
	{ group: "Setup", key: "helpdesk", label: "Helpdesk", icon: "lucide-life-buoy", route: { name: "helpdesk" }, can: "helpdesk", description: "Candidates' questions from the portal; reply in the Helpdesk app" },
	{ group: "Setup", key: "settings", label: "Settings", icon: "lucide-settings", route: { name: "settings" }, match: ["settings"] },
];

const ROUND_FILTER = { fieldname: "admission_round", label: "Round", fieldtype: "Link", options: "CLAT Admission Round" };
// Filters as in the reports' desk scripts (slcm/admission/report/*/*.js). Select and Link filters take
// several values here; single: true where the report works on one.
// Office → Reports (pages/ReportsPage.vue groups them by `group`, in this order)
export const REPORTS = [
	{
		group: "Fee reports",
		name: "CLAT Outstanding Fee", slug: "outstanding-fee", label: "Outstanding Fee", icon: "lucide-receipt-indian-rupee",
		description: "Candidates who still owe the University Fee",
		filters: [
			{ fieldname: "clat_programme", label: "Programme", fieldtype: "Link", options: "CLAT Programme" },
			{ fieldname: "status", label: "Status", fieldtype: "Select", options: "\nProvisionally Verified\nProvisionally Accepted\nFee Pending\nForm Sent\nForm Submitted\nInterview Scheduled\nReturned for Correction\nAllotted" },
		],
	},
	{
		group: "Fee reports",
		name: "CLAT Fee Components", slug: "fee-components", label: "Component-wise Fee", icon: "lucide-chart-column-stacked",
		description: "The University Fee by component: due, paid to CLAT, waived, collected and outstanding",
		filters: [{ fieldname: "clat_programme", label: "Programme", fieldtype: "Link", options: "CLAT Programme" }],
	},
	{
		group: "Fee reports",
		name: "CLAT Offline Payments", slug: "offline-payments", label: "Offline Payments Report", icon: "lucide-landmark",
		description: "Bank transfer details candidates sent (date, UTR, amount, payer, bank, IFSC, proof) and the office's decision",
		filters: [
			{ fieldname: "from_date", label: "Payment From", fieldtype: "Date" },
			{ fieldname: "to_date", label: "Payment To", fieldtype: "Date" },
			{ fieldname: "status", label: "Status", fieldtype: "Select", options: "\nAwaiting Approval\nApproved\nRejected" },
		],
	},
	{
		group: "Other reports",
		name: "CLAT Fee Collection", slug: "fee-collection", label: "Fee Collection", icon: "lucide-wallet",
		description: "Every University Fee payment, online and offline, in the format Finance uses for NLSAT",
		filters: [
			{ fieldname: "from_date", label: "From Date", fieldtype: "Date" },
			{ fieldname: "to_date", label: "To Date", fieldtype: "Date" },
			{ fieldname: "date_based_on", label: "Date Based On", fieldtype: "Select", options: "Payment Date\nSettlement Date", default: "Payment Date", single: true },
			{ fieldname: "clat_programme", label: "Programme", fieldtype: "Link", options: "CLAT Programme" },
			{ fieldname: "status", label: "Payment Status", fieldtype: "Select", options: "\nPaid\nRequested\nFailed\nDraft\nCancelled" },
			{ fieldname: "settlement_status", label: "Settlement Status", fieldtype: "Select", options: "\nSettled\nProcessing\nNot settled yet\nFailed" },
		],
	},
	{
		group: "Other reports",
		name: "CLAT Interview Schedule", slug: "interview-schedule", label: "Interview Schedule", icon: "lucide-calendar-clock",
		description: "Each interview slot with its candidates, mails sent and whether their details match the slot",
		filters: [{ ...ROUND_FILTER, reqd: 1, single: true }, { fieldname: "slot_date", label: "Date", fieldtype: "Date" }],
	},
];

export const sectionFor = (key) => SECTIONS.find((s) => s.key === key) || { key, label: key, singular: "record", description: "" };
export const reportFor = (slug) => REPORTS.find((r) => r.slug === slug);
