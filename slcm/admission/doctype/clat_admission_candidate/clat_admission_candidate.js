// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const CLAT_STATUS_COLOR = {
	"Allotted": "gray", "Form Sent": "blue", "Form Submitted": "cyan", "Interview Scheduled": "purple",
	"Documents Deficient": "orange", "Provisionally Accepted": "light-blue", "Fee Pending": "yellow",
	"Fee Paid": "green", "Admission Confirmed": "green", "Enrolled": "darkgreen",
	"Withdrawn": "gray", "Cancelled": "red", "Rejected": "red",
};
const CLAT_FINAL = ["Withdrawn", "Cancelled", "Rejected", "Enrolled"];
// same as ALLOWED_FROM["request_documents"] in clat_admission_candidate.py
const CLAT_ASK_DOCS_FROM = ["Form Sent", "Form Submitted", "Interview Scheduled", "Documents Deficient"];

frappe.ui.form.on("CLAT Admission Candidate", {
	refresh(frm) {
		// look: coloured tabs with icons and NLS maroon buttons (slcm/public/js/clat_form_theme.js)
		frappe.require("/assets/slcm/js/clat_form_theme.js", () =>
			clat_form_theme(frm, "candidate", {
				allotment_tab: ["id-card", "#920C24"],
				form_tab: ["clipboard-list", "#920C24"],
				documents_tab: ["folder-open", "#920C24"],
				verification_tab: ["badge-check", "#920C24"],
				fees_tab: ["wallet", "#920C24"],
				admission_tab: ["graduation-cap", "#920C24"],
				mails_tab: ["mail", "#920C24"],
			})
		);
		frm.page.set_indicator(__(frm.doc.status), CLAT_STATUS_COLOR[frm.doc.status] || "gray");
		render_checklist(frm);
		show_deficiency_headline(frm);
		if (frm.is_new()) return;
		add_stage_buttons(frm);
		add_mail_buttons(frm);
		add_link_buttons(frm);
	},
});

function run(frm, method, args, msg) {
	return frm.call({ method, doc: frm.doc, args: args || {}, freeze: true, freeze_message: __("Working...") })
		.then((r) => {
			frm.reload_doc();
			if (msg) frappe.show_alert({ message: msg, indicator: "green" });
			return r;
		});
}

function render_checklist(frm) {
	const html = (frm.doc.__onload && frm.doc.__onload.checklist) || "";
	frm.get_field("checklist_html").$wrapper.html(
		html ? `<div class="clat-checklist" style="border:1px solid var(--border-color);border-radius:8px;padding:12px 16px;margin-bottom:8px">${html}</div>` : ""
	);
}

function add_stage_buttons(frm) {
	const s = frm.doc.status;
	const stage = __("Actions");

	if (["Allotted", "Form Sent"].includes(s)) {
		frm.add_custom_button(s === "Allotted" ? __("Send Admission Form") : __("Resend Admission Form"), () =>
			confirm_mail(__("Send the admission form mail with the candidate's personal link?"), (send_mail) =>
				run(frm, "action_send_form", { send_mail }, __("Admission form sent"))), stage);
	}
	if (["Form Sent", "Form Submitted", "Interview Scheduled", "Documents Deficient"].includes(s)) {
		frm.add_custom_button(frm.doc.interview_date ? __("Reschedule Interview") : __("Schedule Interview"),
			() => schedule_interview_dialog(frm), stage);
	}
	if (["Form Submitted", "Interview Scheduled", "Documents Deficient"].includes(s)) {
		frm.add_custom_button(__("Record Verification"), () => verification_dialog(frm), stage);
	}
	if (CLAT_ASK_DOCS_FROM.includes(s)) {
		frm.add_custom_button(s === "Documents Deficient" ? __("Ask for Documents Again") : __("Ask for Documents (deficiency mail)"),
			() => request_documents_dialog(frm), stage);
	}
	// Always offered before payment: when the candidate is not at the fee stage yet it says why and
	// what to do next, instead of the action silently not being there.
	if (!CLAT_FINAL.includes(s) && !["Fee Paid", "Admission Confirmed"].includes(s)) {
		frm.add_custom_button(s === "Fee Pending" ? __("Resend Fee Payment Link") : __("Send Fee Payment Link"),
			() => fee_link_action(frm), stage);
	}
	if (["Provisionally Accepted", "Fee Pending"].includes(s)) {
		frm.add_custom_button(__("Record Offline Payment"), () => offline_payment_dialog(frm), stage);
	}
	if (["Fee Paid", "Admission Confirmed", "Enrolled"].includes(s)) {
		frm.add_custom_button(__("Send Reporting Day Mail"), () =>
			run(frm, "action_send_reporting_mail", {}, __("Reporting mail sent")), stage);
	}
	if (s === "Fee Paid") {
		frm.add_custom_button(__("Mark Reported on Campus"), () => reported_dialog(frm), stage);
	}
	if (s === "Admission Confirmed") {
		frm.add_custom_button(__("Create Student"), () =>
			frappe.confirm(__("Create the Student Master record for {0}?", [frm.doc.candidate_name.bold()]), () =>
				run(frm, "action_create_student", {}, __("Student created"))), stage);
	}
	if (frm.doc.class_xii_compliance === "Pending" && ["Fee Paid", "Admission Confirmed", "Enrolled"].includes(s)) {
		frm.add_custom_button(__("Class XII Received"), () =>
			run(frm, "action_mark_class_xii", { outcome: "Received" }, __("Updated")), __("Class XII"));
		frm.add_custom_button(__("Class XII Not Met"), () =>
			frappe.confirm(__("Mark that the candidate did not meet the Class XII condition?"), () =>
				run(frm, "action_mark_class_xii", { outcome: "Not Met" }, __("Updated"))), __("Class XII"));
	}
	if (!CLAT_FINAL.includes(s)) {
		frm.add_custom_button(__("Withdraw / Cancel"), () => close_dialog(frm), stage);
	}
	if (frm.doc.status === "Allotted") {
		frm.page.set_primary_action(__("Send Admission Form"), () =>
			run(frm, "action_send_form", { send_mail: 1 }, __("Admission form sent")));
	}
	if (frm.doc.student) {
		frm.add_custom_button(__("Student Master"), () => frappe.set_route("Form", "Student Master", frm.doc.student));
	}
}

function add_mail_buttons(frm) {
	const types = (frm.doc.__onload && frm.doc.__onload.mail_types) || {};
	frm.add_custom_button(__("Preview / Resend a Mail"), () => {
		const d = new frappe.ui.Dialog({
			title: __("Candidate Mails"),
			fields: [
				{ fieldname: "mail_type", fieldtype: "Select", label: __("Mail"), reqd: 1,
					options: Object.entries(types).map(([value, label]) => ({ value, label: __(label) })) },
				{ fieldname: "preview", fieldtype: "HTML" },
			],
			primary_action_label: __("Send"),
			primary_action(v) {
				frappe.confirm(__("Send this mail to {0}?", [frm.doc.email]), () => {
					d.hide();
					run(frm, "action_resend_mail", { mail_type: v.mail_type }, __("Mail queued"));
				});
			},
			secondary_action_label: __("Preview"),
			secondary_action() {
				const mail_type = d.get_value("mail_type");
				if (!mail_type) return;
				frm.call({ method: "action_preview_mail", doc: frm.doc, args: { mail_type } }).then((r) => {
					const m = r.message || {};
					// the body is rendered server-side from the office's own Email Template, shown in a sandboxed frame
					const frame = $(`<iframe sandbox="" style="width:100%;height:420px;border:1px solid var(--border-color);border-radius:6px"></iframe>`);
					d.fields_dict.preview.$wrapper.empty()
						.append($(`<p><b>${__("Subject")}:</b> </p>`).append(document.createTextNode(m.subject || "")))
						.append(frame);
					frame.attr("srcdoc", m.body || "");
				});
			},
		});
		d.show();
	}, __("Mails"));
}

function add_link_buttons(frm) {
	if (!frm.doc.portal_link) return;
	frm.add_custom_button(__("Copy Portal Link"), () => {
		frappe.utils.copy_to_clipboard(frm.doc.portal_link);
	}, __("Portal"));
	frm.add_custom_button(__("Open Portal"), () => window.open(frm.doc.portal_link, "_blank"), __("Portal"));
	frm.add_custom_button(__("New Portal Link"), () =>
		frappe.confirm(__("The old link stops working. Continue?"), () =>
			run(frm, "action_regenerate_link", {}, __("New link created. Resend the admission form mail if needed."))), __("Portal"));
}

function confirm_mail(question, fn) {
	const d = new frappe.ui.Dialog({
		title: __("Confirm"),
		fields: [
			{ fieldtype: "HTML", options: `<p>${question}</p>` },
			{ fieldname: "send_mail", fieldtype: "Check", label: __("Send mail to the candidate"), default: 1 },
		],
		primary_action_label: __("Continue"),
		primary_action(v) { d.hide(); fn(v.send_mail ? 1 : 0); },
	});
	d.show();
}

function schedule_interview_dialog(frm) {
	frappe.db.get_doc("CLAT Admission Round", frm.doc.admission_round).then((round) => {
		const slots = (round.interview_slots || []).map((s) => {
			const label = `${(s.from_time || "").slice(0, 5)} - ${(s.to_time || "").slice(0, 5)}`;
			return { value: s.name, label: `${frappe.datetime.str_to_user(s.slot_date)} ${label} (${s.assigned || 0}/${s.capacity})`, s, label };
		});
		const d = new frappe.ui.Dialog({
			title: __("Schedule Interview"),
			fields: [
				{ fieldname: "slot", fieldtype: "Select", label: __("Pick a slot from the round"),
					options: [{ value: "", label: "" }].concat(slots.map(({ value, label }) => ({ value, label }))),
					onchange() {
						const pick = slots.find((x) => x.value === d.get_value("slot"));
						if (!pick) return;
						d.set_values({ interview_date: pick.s.slot_date, interview_time: pick.label,
							meeting_link: pick.s.meeting_link, meeting_id: pick.s.meeting_id,
							meeting_passcode: pick.s.passcode, verifier: pick.s.verifier });
					} },
				{ fieldname: "interview_date", fieldtype: "Date", label: __("Date"), reqd: 1, default: frm.doc.interview_date },
				{ fieldname: "interview_time", fieldtype: "Data", label: __("Time Slot"), reqd: 1, default: frm.doc.interview_time,
					description: __("e.g. 14:00 - 15:00") },
				{ fieldname: "cb", fieldtype: "Column Break" },
				{ fieldname: "meeting_link", fieldtype: "Small Text", label: __("Teams Meeting Link"), default: frm.doc.meeting_link },
				{ fieldname: "meeting_id", fieldtype: "Data", label: __("Meeting ID"), default: frm.doc.meeting_id },
				{ fieldname: "meeting_passcode", fieldtype: "Data", label: __("Passcode"), default: frm.doc.meeting_passcode },
				{ fieldname: "verifier", fieldtype: "Link", options: "User", label: __("Verifier"), default: frm.doc.verifier },
				{ fieldname: "sb", fieldtype: "Section Break" },
				{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the interview mail"), default: 1 },
			],
			size: "large",
			primary_action_label: __("Schedule"),
			primary_action(v) {
				d.hide();
				delete v.slot;
				v.send_mail = v.send_mail ? 1 : 0;
				run(frm, "action_schedule_interview", v, __("Interview scheduled"));
			},
		});
		d.show();
	});
}

function verification_dialog(frm) {
	const ready = frm.is_dirty() ? frm.save() : Promise.resolve();
	ready.then(() => frm.call({ method: "action_deficiency_suggestion", doc: frm.doc }))
		.then((r) => open_verification_dialog(frm, (r && r.message) || ""));
}

function open_verification_dialog(frm, suggestion) {
	const d = new frappe.ui.Dialog({
		title: __("Record Verification"),
		fields: [
			{ fieldname: "result", fieldtype: "Select", label: __("Are the documents in order?"), reqd: 1,
				options: [
					{ value: "Verified", label: __("Yes: provisionally accept") },
					{ value: "Deficient", label: __("No: send a deficiency mail") },
					{ value: "Rejected", label: __("Reject the candidate") },
				], default: "Verified" },
			{ fieldname: "mark_documents_verified", fieldtype: "Check", default: 1,
				label: __("Mark every uploaded document that is still Pending as Verified"),
				depends_on: "eval:doc.result=='Verified'" },
			{ fieldname: "deficiency_details", fieldtype: "Small Text", label: __("Deficiency (goes to the candidate)"),
				depends_on: "eval:doc.result=='Deficient'", mandatory_depends_on: "eval:doc.result=='Deficient'",
				description: __("Filled in from documents marked Deficient in the Documents tab (save the form first)."),
				default: suggestion || frm.doc.deficiency_details },
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Verifier remarks (internal)"),
				mandatory_depends_on: "eval:doc.result=='Rejected'" },
			{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the mail for this result"), default: 1 },
		],
		primary_action_label: __("Save"),
		primary_action(v) {
			d.hide();
			v.send_mail = v.send_mail ? 1 : 0;
			v.mark_documents_verified = v.mark_documents_verified ? 1 : 0;
			run(frm, "action_record_verification", v, __("Verification recorded"));
		},
	});
	d.show();
}

function offline_payment_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Record Offline Payment"),
		fields: [
			{ fieldname: "amount", fieldtype: "Currency", options: "INR", label: __("Amount"), reqd: 1, default: frm.doc.net_fee_payable },
			{ fieldname: "reference", fieldtype: "Data", label: __("Payment Reference (UTR / receipt no.)"), reqd: 1 },
			{ fieldname: "paid_on", fieldtype: "Datetime", label: __("Paid On"), default: frappe.datetime.now_datetime() },
			{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the fee received mail"), default: 1 },
		],
		primary_action_label: __("Record"),
		primary_action(v) {
			d.hide();
			v.send_mail = v.send_mail ? 1 : 0;
			run(frm, "action_record_offline_payment", v, __("Payment recorded"));
		},
	});
	d.show();
}

function reported_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("On-campus Reporting"),
		fields: [
			{ fieldname: "originals_verified", fieldtype: "Check", label: __("Original documents verified"), reqd: 1 },
			{ fieldname: "parent_accompanied", fieldtype: "Check", label: __("At least one parent accompanied") },
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Remarks") },
		],
		primary_action_label: __("Confirm Admission"),
		primary_action(v) {
			if (!v.originals_verified) {
				frappe.msgprint(__("Admission is confirmed only after the originals are verified."));
				return;
			}
			d.hide();
			run(frm, "action_mark_reported", { originals_verified: 1, parent_accompanied: v.parent_accompanied ? 1 : 0, remarks: v.remarks },
				__("Admission confirmed"));
		},
	});
	d.show();
}

function close_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Withdraw / Cancel"),
		fields: [
			{ fieldname: "outcome", fieldtype: "Select", label: __("Outcome"), reqd: 1,
				options: [
					{ value: "Withdrawn", label: __("Withdrawn (candidate exited / floated away)") },
					{ value: "Cancelled", label: __("Cancelled (fee default, discrepancy, ...)") },
					{ value: "Rejected", label: __("Rejected (documents not in order)") },
				] },
			{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
			{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the cancellation mail"), default: 0 },
		],
		primary_action_label: __("Confirm"),
		primary_action(v) {
			d.hide();
			v.send_mail = v.send_mail ? 1 : 0;
			run(frm, "action_close", v, __("Updated"));
		},
	});
	d.show();
}

// A document marked Deficient in the grid: point to the step that tells the candidate.
function show_deficiency_headline(frm) {
	const bad = (frm.doc.documents || []).filter((d) => d.verification_status === "Deficient");
	if (!bad.length || frm.is_new() || !CLAT_ASK_DOCS_FROM.includes(frm.doc.status)) return;
	const names = bad.map((d) => frappe.utils.escape_html(d.document_type)).join(", ");
	const waiting = frm.doc.status === "Documents Deficient" && frm.doc.deficiency_mail_sent_on;
	frm.dashboard.set_headline_alert(
		waiting
			? `${__("Waiting for the candidate to correct")}: ${names}. ${__("Deficiency mail sent on {0}.", [frappe.datetime.str_to_user(frm.doc.deficiency_mail_sent_on)])}`
			: `${__("Marked Deficient")}: ${names}. <a class="clat-ask-docs">${__("Send the deficiency mail")}</a>`,
		waiting ? "blue" : "yellow"
	);
	frm.dashboard.wrapper.find(".clat-ask-docs").off("click").on("click", () => request_documents_dialog(frm));
}

function request_documents_dialog(frm) {
	// grid changes (Deficient + remarks) must be saved first: the mail text is built from them
	const ready = frm.is_dirty() ? frm.save() : Promise.resolve();
	ready.then(() => frm.call({ method: "action_deficiency_suggestion", doc: frm.doc })).then((r) => {
		const d = new frappe.ui.Dialog({
			title: __("Ask for Documents"),
			fields: [
				{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
					"The candidate gets the deficiency mail with this text, and their portal reopens so they can upload again. Tip: mark each document as Deficient in the Documents tab and write what is wrong in Remarks; it is filled in here and shown next to that document on the portal.")}</p>` },
				{ fieldname: "deficiency_details", fieldtype: "Small Text", label: __("What the candidate must fix (goes in the mail)"), reqd: 1,
					default: (r && r.message) || frm.doc.deficiency_details || "" },
				{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the deficiency mail now"), default: 1 },
			],
			primary_action_label: __("Send"),
			primary_action(v) {
				d.hide();
				run(frm, "action_request_documents", { deficiency_details: v.deficiency_details, send_mail: v.send_mail ? 1 : 0 },
					__("Candidate asked for documents"));
			},
		});
		d.show();
	});
}

// Fee link: only after provisional acceptance (process flow, Stage 4 → 6). Otherwise explain the gap.
function fee_link_action(frm) {
	const s = frm.doc.status;
	if (s === "Fee Pending") {
		return run(frm, "action_send_fee_link", { send_mail: 1 }, __("Fee link sent"));
	}
	if (s === "Provisionally Accepted") {
		return confirm_mail(__("Calculate the University Fee and send the payment link?"), (send_mail) =>
			run(frm, "action_send_fee_link", { send_mail }, __("Fee link sent")));
	}
	const next = {
		"Allotted": [__("Send the admission form first."), __("Send Admission Form"), () =>
			run(frm, "action_send_form", { send_mail: 1 }, __("Admission form sent"))],
		"Form Sent": [__("The candidate has not submitted the form yet. After they submit, schedule the interview and record the verification."), null, null],
		"Form Submitted": [__("Verify the documents first (interview, then Record Verification → Yes)."), __("Record Verification"), () => verification_dialog(frm)],
		"Interview Scheduled": [__("Record the verification result first. Choose Yes to accept the documents."), __("Record Verification"), () => verification_dialog(frm)],
		"Documents Deficient": [__("Waiting for corrected documents. Record Verification → Yes once they are in order."), __("Record Verification"), () => verification_dialog(frm)],
	}[s] || [__("Not possible at this stage."), null, null];
	const d = new frappe.ui.Dialog({
		title: __("Fee link not available yet"),
		fields: [{ fieldtype: "HTML", options: `
			<p>${__("The University Fee link is sent after the documents are verified and the candidate is <b>Provisionally Accepted</b>.")}</p>
			<p>${__("Current status")}: <b>${frappe.utils.escape_html(__(s))}</b></p>
			<p>${frappe.utils.escape_html(next[0])}</p>` }],
		primary_action_label: next[1] || __("Close"),
		primary_action() { d.hide(); next[2] && next[2](); },
	});
	d.show();
}
