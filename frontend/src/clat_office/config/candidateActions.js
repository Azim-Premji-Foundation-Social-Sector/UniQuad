import { CORRECTION_STAGES, inCorrectionReview } from "../utils/correction";
// The office's next step for a candidate, by status (same stages as ALLOWED_FROM in
// clat_admission_candidate.py; the server refuses an action at the wrong stage anyway).
// An action is { key, label, method, params?, dialog?: { title, message, fields, confirmLabel, build(values) }, done }.

const today = () => new Date().toISOString().slice(0, 10);
const yes = (v) => (v ? 1 : 0);

const schedule = (d) => ({
	key: "schedule", label: d.interview_date ? "Reschedule interview" : "Schedule interview", icon: "lucide-calendar-plus",
	method: "action_schedule_interview", done: "Interview scheduled.",
	dialog: {
		title: "Schedule the online interview", confirmLabel: "Schedule",
		fields: [
			{ name: "interview_date", label: "Date", type: "date", required: true, default: d.interview_date || "" },
			{ name: "interview_start_time", label: "From", type: "time", required: true, default: (d.interview_start_time || "").slice(0, 5) },
			{ name: "interview_end_time", label: "To", type: "time", required: true, default: (d.interview_end_time || "").slice(0, 5) },
			{ name: "meeting_link", label: "Meeting link (https://...)", default: d.meeting_link || "" },
			{ name: "meeting_id", label: "Meeting ID", default: d.meeting_id || "" },
			{ name: "meeting_passcode", label: "Passcode", default: d.meeting_passcode || "" },
			{ name: "send_mail", label: "Send the interview mail", type: "checkbox", default: true },
		],
		build: (v) => ({ ...v, send_mail: yes(v.send_mail) }),
	},
});

const verification = () => ({
	key: "verify", label: "Record verification", icon: "lucide-clipboard-check", variant: "solid",
	method: "action_record_verification", done: "Verification recorded.",
	dialog: {
		title: "Record the verification result", confirmLabel: "Record",
		message: "Verified: the candidate becomes Provisionally Verified and gets the provisional verification mail. Returned for Correction: the documents marked Not verified go to a CLAT Correction Reviewer; the candidate is mailed only after the reviewer approves.",
		fields: [
			{
				name: "result", label: "Result", type: "select", required: true,
				options: [
					{ label: "Verified", value: "Verified" },
					{ label: "Returned for Correction (a reviewer approves first)", value: "Returned for Correction" },
					{ label: "Rejected", value: "Rejected" },
				],
			},
			{ name: "remarks", label: "Remarks (office only)", type: "textarea" },
			{ name: "deficiency_details", label: "What to correct (Returned for Correction; the candidate sees this once approved)", type: "textarea", rows: 4 },
			{ name: "correction_deadline", label: "Correct by (Returned for Correction)", type: "datetime-local" },
			{ name: "mark_documents_verified", label: "Mark every uploaded document Verified (Verified)", type: "checkbox", default: true },
			{ name: "send_mail", label: "Send the mail to the candidate (Verified / Rejected)", type: "checkbox", default: true },
		],
		build: (v) => ({ ...v, mark_documents_verified: yes(v.mark_documents_verified), send_mail: yes(v.send_mail) }),
	},
});

const requestDocs = () => ({
	key: "request_documents", label: "Ask for documents", icon: "lucide-file-warning",
	method: "action_request_documents", done: "Sent to the reviewer.",
	dialog: {
		title: "Ask for documents", confirmLabel: "Send to the reviewer",
		message: "For required documents still missing, and any document returned for correction on the Documents tab. A CLAT Correction Reviewer approves or rejects each one; the candidate gets the correction mail only after that.",
		fields: [
			{ name: "deficiency_details", label: "What is wrong (the candidate sees this once approved; empty = from the documents)", type: "textarea", rows: 5 },
			{ name: "correction_deadline", label: "Correct by", type: "datetime-local" },
		],
		build: (v) => v,
	},
});

const feePayment = (d) => ({
	key: "offline", label: "Record offline payment", icon: "lucide-banknote",
	method: "action_record_offline_payment", done: "Payment recorded.",
	dialog: {
		title: "Record an offline University Fee payment", confirmLabel: "Record payment",
		fields: [
			{ name: "amount", label: "Amount (₹)", required: true, default: String(d.net_fee_payable || "") },
			{ name: "reference", label: "Payment reference (UTR / receipt no.)", required: true },
			{ name: "paid_on", label: "Paid on", type: "date", default: today() },
			{ name: "bank", label: "Bank (shown on the receipt)" },
			{ name: "send_mail", label: "Send the fee received mail", type: "checkbox", default: true },
		],
		build: (v) => ({ ...v, send_mail: yes(v.send_mail) }),
	},
});

/** The step buttons for a record (most important first). */
export function nextActions(d, can) {
	if (!can.write) return [];
	const s = d.status;
	const out = [];
	if (s === "Allotted") out.push({ key: "form", label: "Send admission form", icon: "lucide-send", variant: "solid", method: "action_send_form", params: { send_mail: 1 }, done: "Admission form sent." });
	if (s === "Form Sent") out.push({ key: "reminder", label: "Send form reminder", icon: "lucide-bell", variant: "solid", method: "action_send_form_reminder", done: "Reminder sent." });
	if (["Form Submitted", "Interview Scheduled", "Returned for Correction"].includes(s)) out.push(verification());
	if (["Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction"].includes(s)) out.push(schedule(d));
	if (CORRECTION_STAGES.includes(s) && !inCorrectionReview(d)) out.push(requestDocs());
	// the second check: opens the Documents tab, where the reviewer decides per document
	if (inCorrectionReview(d) && can.review_corrections_for?.[d.admission_round] && (d.correction_requested_by !== can.me || can.review_own_corrections)) out.push({ key: "review", label: "Review corrections", icon: "lucide-shield-check", variant: "solid", tab: "documents" });
	if (s === "Interview Scheduled") out.push({
		key: "cancel_interview", label: "Cancel interview", icon: "lucide-calendar-x", method: "action_cancel_interview", done: "Interview cancelled.",
		dialog: { title: "Cancel the interview", confirmLabel: "Cancel interview", fields: [{ name: "reason", label: "Reason", type: "textarea" }], build: (v) => v },
	});
	if (s === "Provisionally Verified") out.push({
		key: "accept", label: "Mark Provisionally Accepted", icon: "lucide-badge-check", variant: "solid", theme: "green", method: "action_mark_provisionally_accepted", done: "Provisionally accepted.",
		dialog: {
			title: "Mark Provisionally Accepted", confirmLabel: "Mark accepted", theme: "green",
			message: "Check on the Consortium portal that the candidate has paid the Confirmation Fee. This records the fee as paid; no mail is sent.",
			fields: [{ name: "paid_on", label: "Consortium fee paid on", type: "date", default: today() }],
			build: (v) => v,
		},
	});
	if (["Provisionally Accepted", "Fee Pending"].includes(s)) {
		out.push({ key: "fee_link", label: s === "Fee Pending" ? "Resend fee link" : "Send fee payment link", icon: "lucide-link", variant: s === "Fee Pending" ? "subtle" : "solid", method: "action_send_fee_link", params: { send_mail: 1 }, done: "Fee link sent." });
		out.push(feePayment(d));
	}
	if (["Fee Paid", "Admission Confirmed", "Enrolled"].includes(s)) out.push({ key: "reporting_mail", label: "Send reporting day mail", icon: "lucide-mail", method: "action_send_reporting_mail", done: "Reporting day mail sent." });
	if (s === "Admission Confirmed" && !d.student && can.create_student) out.push({ key: "student", label: "Create student", icon: "lucide-user-plus", variant: "solid", method: "action_create_student", done: "Student created." });
	if (d.class_xii_compliance === "Pending") {
		for (const outcome of ["Received", "Not Met"]) {
			out.push({ key: `xii_${outcome}`, label: `Class XII ${outcome}`, icon: "lucide-graduation-cap", method: "action_mark_class_xii", params: { outcome }, done: `Class XII marked ${outcome}.` });
		}
	}
	return out;
}

/** Less frequent actions, in the "More" menu. */
export function moreActions(d, can, mailTypes) {
	if (!can.write) return [];
	const closed = ["Withdrawn", "Cancelled", "Rejected", "Enrolled"].includes(d.status);
	return [
		{
			key: "resend", label: "Resend a mail", icon: "lucide-mail", method: "action_resend_mail", done: "Mail sent.",
			dialog: { title: "Resend a mail", confirmLabel: "Send", fields: [{ name: "mail_type", label: "Mail", type: "select", required: true, options: mailTypes }], build: (v) => v },
		},
		{
			key: "reset_password", label: "Reset portal password", icon: "lucide-key-round", method: "action_reset_portal_password", done: "Password reset: at the next visit the candidate gets a link by email to set a new one.",
			dialog: { title: "Reset the portal password?", confirmLabel: "Reset", message: "The candidate is logged out. At the next visit they get a link at the email registered with CLAT to set a new password.", fields: [], build: () => ({}) },
		},
		// a known password, no mail (permlevel-1 write; the server checks it again)
		...(can.set_portal_password ? [{
			key: "set_password", label: "Set portal password", icon: "lucide-key-square", method: "action_set_portal_password", done: "Portal password set. No mail was sent.",
			dialog: {
				title: "Set the portal password", confirmLabel: "Set password",
				message: "The candidate logs in at /clat-admission with the Admit Card Number and this password. No mail is sent: share it yourself. Older portal sessions end.",
				fields: [
					{ name: "new_password", label: "New password", type: "password", required: true, description: "8 to 128 characters, with letters and numbers, without the admit card number." },
					{ name: "confirm_password", label: "Confirm password", type: "password", required: true },
				],
				build: (v) => {
					if (v.new_password !== v.confirm_password) throw new Error("The passwords do not match.");
					return { new_password: v.new_password };
				},
			},
		}] : []),
		...(closed ? [] : [{
			key: "close", label: "Withdraw / cancel", icon: "lucide-circle-x", theme: "red", method: "action_close", done: "Candidate closed.",
			dialog: {
				title: "Withdraw or cancel this candidate", confirmLabel: "Close candidate", theme: "red",
				fields: [
					{ name: "outcome", label: "Outcome", type: "select", required: true, options: ["Withdrawn", "Cancelled", "Rejected"] },
					{ name: "reason", label: "Reason", type: "textarea", required: true },
					{ name: "send_mail", label: "Send the cancellation mail", type: "checkbox", default: false },
				],
				build: (v) => ({ ...v, send_mail: yes(v.send_mail) }),
			},
		}]),
	];
}
