// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const CLAT_STATUS_COLOR = {
	"Allotted": "gray", "Form Sent": "blue", "Form Submitted": "cyan", "Interview Scheduled": "purple", "Correction Review": "yellow",
	"Returned for Correction": "orange", "Provisionally Verified": "cyan", "Provisionally Accepted": "light-blue", "Fee Pending": "yellow",
	"Fee Paid": "green", "Admission Confirmed": "green", "Enrolled": "darkgreen",
	"Withdrawn": "gray", "Cancelled": "red", "Rejected": "red",
};
const CLAT_FINAL = ["Withdrawn", "Cancelled", "Rejected", "Enrolled"];
// statuses in which the candidate may still fill the form / upload (portal.py _is_open)
const CLAT_PORTAL_EDIT_STATUSES = ["Allotted", "Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction"];
// same as ALLOWED_FROM["request_documents"] in clat_admission_candidate.py
const CLAT_ASK_DOCS_FROM = ["Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction"];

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
		render_document_links(frm);
		bind_banner_links(frm);
		show_deadline_headline(frm);
		show_deficiency_headline(frm);
		show_corrections_headline(frm);
		if (frm.is_new()) return;
		add_stage_buttons(frm);
		add_mail_buttons(frm);
		add_link_buttons(frm);
		add_fee_buttons(frm);
		if (frm.doc.__onload && frm.doc.__onload.can_assign_verifiers && !["Withdrawn", "Cancelled", "Rejected"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Assign Verifiers"), () => assign_verifiers_dialog(frm), __("Verification"));
		}
		let want = null;
		try { want = sessionStorage.getItem("clat_report_candidate"); } catch (e) { /* storage blocked */ }
		if (want === frm.doc.name && frm.doc.status === "Fee Paid") {
			try { sessionStorage.removeItem("clat_report_candidate"); } catch (e) { /* storage blocked */ }
			setTimeout(() => reported_dialog(frm), 300);
		}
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
	if (s === "Form Sent") {
		frm.add_custom_button(__("Send Form Reminder"), () =>
			frappe.confirm(__("Send the reminder to fill the admission form?"), () =>
				run(frm, "action_send_form_reminder", {}, __("Form reminder sent"))), stage);
	}
	if (["Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction"].includes(s)) {
		frm.add_custom_button(frm.doc.interview_date ? __("Reschedule Interview") : __("Schedule Interview"),
			() => schedule_interview_dialog(frm), stage);
	}
	if (s === "Interview Scheduled") {
		frm.add_custom_button(__("Cancel Interview"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Cancel Interview"),
				fields: [
					{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
						"Clears the date, time and meeting details. The candidate goes back to the 'Waiting for a slot' list, and Assign Interview Slots can place them again.")}</p>` },
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason (kept on the timeline)") },
				],
				primary_action_label: __("Cancel Interview"),
				primary_action(v) {
					d.hide();
					run(frm, "action_cancel_interview", { reason: v.reason }, __("Interview cancelled"));
				},
			});
			d.show();
		}, stage);
	}
	if (["Form Submitted", "Interview Scheduled", "Returned for Correction"].includes(s)) {
		frm.add_custom_button(__("Record Verification"), () => verification_dialog(frm), stage);
	}
	// a verifier's correction request waits for the second check, done in the CLAT Office app
	if (s === "Correction Review") {
		frm.add_custom_button(__("Review Corrections"), () => {
			window.location.href = `/clat-office/candidates/${encodeURIComponent(frm.doc.name)}?tab=documents`;
		}, stage);
	}
	if (CLAT_ASK_DOCS_FROM.includes(s)) {
		frm.add_custom_button(__("Return for Correction (to review)"),
			() => request_documents_dialog(frm), stage);
	}
	// Always offered before payment: when the candidate is not at the fee stage yet it says why and
	// what to do next, instead of the action silently not being there.
	if (!CLAT_FINAL.includes(s) && !["Fee Paid", "Admission Confirmed"].includes(s)) {
		frm.add_custom_button(s === "Fee Pending" ? __("Resend Fee Payment Link") : __("Send Fee Payment Link"),
			() => fee_link_action(frm), stage);
	}
	if (s === "Provisionally Verified") {
		frm.add_custom_button(__("Mark Provisionally Accepted"), () => accept_dialog(frm), stage);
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

// University Fee: the receipts and fee certificate (Finance's formats) and every online payment attempt
function add_fee_buttons(frm) {
	// always one page (receipt.py), unlike Frappe's own PDF of the print format
	const pdf = (kind) => {
		const q = new URLSearchParams({ candidate: frm.doc.name, kind });
		window.open(`/api/method/slcm.admission.clat.receipt.download_fee_document?${q}`, "_blank");
	};
	if (frm.doc.university_fee_status === "Paid") {
		frm.add_custom_button(__("Electronic Fee Receipt (PDF)"), () => pdf("e_receipt"), __("Fee"));
		frm.add_custom_button(__("Fee Receipt (PDF)"), () => pdf("receipt"), __("Fee"));
	}
	if (frm.doc.total_fee) {
		frm.add_custom_button(__("Fee Structure (PDF)"), () => pdf("certificate"), __("Fee"));
	}
	if (frm.doc.university_fee_status && frm.doc.university_fee_status !== "Not Due") {
		frm.add_custom_button(__("Payment Attempts"), () =>
			frappe.set_route("List", "SLCM Payment Request", { reference_doctype: frm.doctype, reference_name: frm.doc.name }), __("Fee"));
	}
}

// The saved link is built on the server; when that ran outside a browser request (scripts,
// background jobs) it carries the internal site name (e.g. slcm.local), which the office's
// browser may not resolve. Then use the address the office is on instead.
function clat_portal_link(frm) {
	const link = frm.doc.portal_link;
	try {
		const url = new URL(link, window.location.origin);
		if (url.hostname === frappe.boot.sitename && url.hostname !== window.location.hostname) {
			return window.location.origin + url.pathname;
		}
		return url.href;
	} catch (e) {
		return window.location.origin + "/clat-admission";
	}
}

function add_link_buttons(frm) {
	if (!frm.doc.portal_link) return;
	frm.add_custom_button(__("Copy Portal Link"), () => {
		frappe.utils.copy_to_clipboard(clat_portal_link(frm));
	}, __("Portal"));
	frm.add_custom_button(__("Open Portal"), () => window.open(clat_portal_link(frm), "_blank", "noopener"), __("Portal"));
	// a late form / re-upload for this candidate only (the portal locks at the round's form deadline)
	if (CLAT_PORTAL_EDIT_STATUSES.includes(frm.doc.status)) {
		frm.add_custom_button(frm.doc.portal_open_for_corrections ? __("Close Form Again") : __("Allow Late Submission"), () => {
			const open = frm.doc.portal_open_for_corrections ? 0 : 1;
			frm.set_value("portal_open_for_corrections", open)
				.then(() => frm.save())
				.then(() => frappe.show_alert({ indicator: "green", message: open
					? __("The portal is open for this candidate until you close it or verification is recorded.")
					: __("The portal follows the round's form deadline again.") }));
		}, __("Portal"));
	}
	if (frm.doc.portal_password_set_on) {
		frm.add_custom_button(__("Reset Portal Password"), () =>
			frappe.confirm(__("The candidate is logged out. At the next visit they enter the Admit Card Number and get a link at the email registered with CLAT to set a new password. Continue?"), () =>
				run(frm, "action_reset_portal_password", {}, __("Portal password reset. The candidate sets a new password at the next visit."))), __("Portal"));
	}
	// a known password, no mail (needs write on permlevel 1; the server checks it again)
	if (frm.perm && frm.perm[1] && frm.perm[1].write) {
		frm.add_custom_button(__("Set Portal Password"), () => clat_set_password_dialog((pwd) =>
			run(frm, "action_set_portal_password", { new_password: pwd }, __("Portal password set. No mail was sent."))), __("Portal"));
	}
}

// Ask for a new portal password twice, then `apply(pwd)` (the list view has its own copy).
function clat_set_password_dialog(apply) {
	const d = new frappe.ui.Dialog({
		title: __("Set Portal Password"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted">${__("The candidate logs in at /clat-admission with the Admit Card Number and this password. No mail is sent: share it yourself. Older portal sessions end.")}</p>` },
			{ fieldname: "new_password", fieldtype: "Password", label: __("New password"), reqd: 1,
				description: __("8 to 128 characters, with letters and numbers, without the admit card number.") },
			{ fieldname: "confirm_password", fieldtype: "Password", label: __("Confirm password"), reqd: 1 },
		],
		primary_action_label: __("Set Password"),
		primary_action(v) {
			if (v.new_password !== v.confirm_password) {
				frappe.msgprint({ title: __("Passwords do not match"), indicator: "orange", message: __("Enter the same password in both boxes.") });
				return;
			}
			d.hide();
			apply(v.new_password);
		},
	});
	d.show();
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

// Interview time choices: 15-minute steps, 7 am to 9 pm (shown as "2:30 pm", stored as "14:30").
function clat_time_options() {
	const out = [{ value: "", label: "" }];
	for (let m = 7 * 60; m <= 21 * 60; m += 15) {
		const hh = Math.floor(m / 60), mm = m % 60;
		const value = `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
		out.push({ value, label: `${hh % 12 || 12}:${String(mm).padStart(2, "0")} ${hh < 12 ? "am" : "pm"}` });
	}
	return out;
}
// Interview dates: the round's online-verification window, else today + 3 weeks (and the current date).
function clat_date_options(round, current) {
	const today = frappe.datetime.get_today();
	let from = round.verification_from && round.verification_from > today ? round.verification_from : today;
	let to = round.verification_to && round.verification_to >= from ? round.verification_to : frappe.datetime.add_days(from, 21);
	const dates = [];
	for (let d = from; d <= to && dates.length < 60; d = frappe.datetime.add_days(d, 1)) dates.push(d);
	if (current && current >= today && !dates.includes(current)) dates.unshift(current);
	return [{ value: "", label: "" }].concat(dates.map((d) => ({ value: d,
		label: frappe.datetime.str_to_obj(d).toLocaleDateString("en-IN", { weekday: "short", day: "2-digit", month: "short", year: "numeric" }) })));
}
const clat_hhmm = (t) => (t || "").slice(0, 5);

function schedule_interview_dialog(frm) {
	frappe.db.get_doc("CLAT Admission Round", frm.doc.admission_round).then((round) => {
		const platform = (frm.doc.__onload && frm.doc.__onload.meeting_platform) || "Zoom";
		const programme = frm.doc.clat_programme || __("this programme");
		// Verifier: the Interview Verifiers team of the candidate's round
		function verifier_field() {
			const team = (frm.doc.__onload && frm.doc.__onload.verifier_team) || [];
			const current = (frm.doc.interview_verifiers || []).map((r) => r.user);
			if (!current.length && frm.doc.verifier) current.push(frm.doc.verifier);
			// the control renders labels as HTML: escape names and emails
			const esc = frappe.utils.escape_html;
			const options = team.map((o) => ({ value: o.value, label: esc(o.label), description: "", text: o.label }));
			current.filter((u) => !team.some((o) => o.value === u))
				.forEach((u) => options.push({ value: u, label: esc(__("{0} (not in the team)", [u])), description: "", text: u }));
			return { fieldname: "verifier", fieldtype: "MultiSelectList", label: team.length ? __("Verifiers ({0} team)", [programme]) : __("Verifiers"),
				default: current, reqd: team.length ? 1 : 0,
				get_data: (txt) => {
					if (!team.length) {
						return frappe.xcall("frappe.desk.search.search_link", { doctype: "User", txt: txt || "",
							filters: { enabled: 1, user_type: "System User" } })
							.then((rows) => (rows || []).map((r) => ({ value: r.value, label: esc(r.value), description: esc(r.description || "") })));
					}
					const q = (txt || "").toLowerCase();
					return options.filter((o) => !q || o.text.toLowerCase().includes(q));
				},
				description: team.length ? __("Pick one or more. The first one is the lead verifier.")
					: __("No verifier team for {0} yet: add it on the programme (Verifier teams) or the round's Verifiers tab.", [programme]) };
		}
		const d = new frappe.ui.Dialog({
			title: frm.doc.interview_date ? __("Reschedule Interview") : __("Schedule Interview"),
			fields: [
				{ fieldname: "interview_date", fieldtype: "Select", label: __("Date"), reqd: 1,
					options: clat_date_options(round, frm.doc.interview_date), default: frm.doc.interview_date || "",
					onchange: () => fill_from_slot() },
				{ fieldname: "interview_start_time", fieldtype: "Select", label: __("Start time"), reqd: 1,
					options: clat_time_options(), default: clat_hhmm(frm.doc.interview_start_time), onchange: () => fill_from_slot() },
				{ fieldname: "interview_end_time", fieldtype: "Select", label: __("End time"), reqd: 1,
					options: clat_time_options(), default: clat_hhmm(frm.doc.interview_end_time) },
				verifier_field(),
				{ fieldname: "cb", fieldtype: "Column Break" },
				{ fieldname: "meeting_link", fieldtype: "Small Text", label: __("Meeting link (paste from {0})", [platform]), reqd: 1,
					default: frm.doc.meeting_link,
					description: __("Create the meeting in {0} first, then paste its link here (https://…).", [platform]) },
				{ fieldname: "meeting_id", fieldtype: "Data", label: __("Meeting ID"), default: frm.doc.meeting_id },
				{ fieldname: "meeting_passcode", fieldtype: "Data", label: __("Passcode"), default: frm.doc.meeting_passcode },
				{ fieldname: "sb", fieldtype: "Section Break" },
				{ fieldtype: "HTML", options: `<p class="text-muted small">${frm.doc.interview_date
					? __("The candidate gets the interview mail again with the new date, time and meeting details, and sees them on the portal's Interview tab.")
					: __("The candidate gets the interview mail with the date, time and meeting details, and sees them on the portal's Interview tab.")}</p>` },
			],
			size: "large",
			primary_action_label: frm.doc.interview_date ? __("Reschedule and send mail") : __("Schedule and send mail"),
			primary_action(v) {
				if (v.interview_end_time <= v.interview_start_time) {
					frappe.msgprint(__("The end time must be after the start time."));
					return;
				}
				if (!/^https:\/\/\S+$/.test((v.meeting_link || "").trim())) {
					frappe.msgprint(__("Paste the full meeting link from {0}, starting with https://", [platform]));
					return;
				}
				d.hide();
				run(frm, "action_schedule_interview", Object.assign({}, v, { send_mail: 1, verifier: JSON.stringify(v.verifier || []) }),
					__("Interview scheduled; mail sent"));
			},
		});
		// a date + start time that matches one of the round's slots brings in that slot's meeting details
		function fill_from_slot() {
			const date = d.get_value("interview_date"), start = d.get_value("interview_start_time");
			const slot = (round.interview_slots || []).find((s) => s.slot_date === date && clat_hhmm(s.from_time) === start);
			if (!slot) return;
			const vals = { interview_end_time: clat_hhmm(slot.to_time) };
			if (slot.meeting_link) Object.assign(vals, { meeting_link: slot.meeting_link, meeting_id: slot.meeting_id, meeting_passcode: slot.passcode });
			if (slot.verifier) {
				const picked = d.get_value("verifier") || [];
				vals.verifier = picked.includes(slot.verifier) ? picked : [slot.verifier, ...picked];
			}
			d.set_values(vals);
			frappe.show_alert({ indicator: "blue", message: __("Filled in from the round's slot {0}", [`${clat_hhmm(slot.from_time)} - ${clat_hhmm(slot.to_time)}`]) });
		}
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
					{ value: "Returned for Correction", label: __("No: Returned for Correction (a reviewer approves before the candidate is mailed)") },
					{ value: "Rejected", label: __("Reject the candidate") },
				], default: "Verified" },
			{ fieldname: "mark_documents_verified", fieldtype: "Check", default: 1,
				label: __("Mark every uploaded document that is still Pending as Verified"),
				depends_on: "eval:doc.result=='Verified'" },
			{ fieldname: "deficiency_details", fieldtype: "Small Text", label: __("Correction needed (to the candidate once a reviewer approves)"),
				depends_on: "eval:doc.result=='Returned for Correction'", mandatory_depends_on: "eval:doc.result=='Returned for Correction'",
				description: __("Filled in from documents marked Not Verified in the Documents tab (save the form first)."),
				default: suggestion || frm.doc.deficiency_details },
			{ fieldname: "correction_deadline", fieldtype: "Datetime", label: __("Correction deadline"),
				depends_on: "eval:doc.result=='Returned for Correction'",
				description: __("In the mail and on the portal. Empty = the round's online verification closing time.") },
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
			{ fieldname: "bank", fieldtype: "Data", label: __("Bank (shown on the receipt)") },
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

// Reporting Day: originals of every uploaded document, the parent / guardian who came, then
// Confirm Admission (the round's Reporting Day tab opens this through "Report").
// Assign Verifiers: who verifies this candidate (first = lead). Each gets a Frappe assignment
// (notification + "Assigned to me"); a verifier with only CLAT Document Verifier sees just their candidates.
function assign_verifiers_dialog(frm) {
	const esc = frappe.utils.escape_html;
	const team = (frm.doc.__onload && frm.doc.__onload.verifier_team) || [];
	const programme = frm.doc.clat_programme || __("this programme");
	if (!team.length) {
		frappe.msgprint(__("No verifier team for {0}. Add it on the programme (Verifier teams) or the round's Verifiers tab.", [programme]));
		return;
	}
	const current = (frm.doc.interview_verifiers || []).map((r) => r.user);
	if (!current.length && frm.doc.verifier) current.push(frm.doc.verifier);
	const options = team.map((o) => ({ value: o.value, label: esc(o.label), description: "", text: o.label }));
	const d = new frappe.ui.Dialog({
		title: __("Assign Verifiers: {0}", [frm.doc.candidate_name]),
		fields: [
			{ fieldname: "verifiers", fieldtype: "MultiSelectList", label: __("Verifiers ({0} team)", [programme]), default: current,
				get_data: (txt) => { const q = (txt || "").toLowerCase(); return options.filter((o) => !q || o.text.toLowerCase().includes(q)); },
				description: __("The first one is the lead. Each verifier is notified and sees this candidate; untick everyone to unassign.") },
		],
		primary_action_label: __("Save"),
		primary_action(v) {
			d.hide();
			frappe.call({ method: "slcm.admission.clat.verifiers.assign_verifiers",
				args: { candidates: JSON.stringify([frm.doc.name]), verifiers: JSON.stringify(v.verifiers || []), mode: "replace" },
				freeze: true }).then((r) => {
				const m = r.message || {};
				if ((m.failed || []).length) frappe.msgprint(esc(m.failed[0].error));
				else frappe.show_alert({ indicator: "green", message: __("Verifiers saved") });
				frm.reload_doc();
			});
		},
	});
	d.show();
}

function reported_dialog(frm) {
	const esc = frappe.utils.escape_html;
	const docs = (frm.doc.documents || []).filter((d) => d.file);
	const names = { Father: frm.doc.father_name, Mother: frm.doc.mother_name, Guardian: frm.doc.guardian_name };
	const first = ["Father", "Mother", "Guardian"].find((r) => names[r]) || "";
	const stay = frm.doc.programme_level === "PG"
		? (frm.doc.hostel_required === "Yes" ? __("{0}: off-campus accommodation, only if available", [frm.doc.clat_programme || __("PG")]) : __("Not opted"))
		: (frm.doc.is_bengaluru_resident === "Yes" || !frm.doc.accommodation_eligible ? __("Not provided (Bengaluru address)")
			: frm.doc.hostel_required === "Yes" ? __("Residential accommodation on campus") : __("Not opted"));
	const list = docs.length ? docs.map((d) => `<label class="clat-orig">
			<input type="checkbox" data-row="${esc(d.name)}" ${d.original_verified ? "checked" : ""}>
			<span><b>${esc(d.document_type)}</b>${d.is_mandatory ? ` <span class="clat-orig-req">${__("Mandatory")}</span>` : ""}
			${/^\/(private\/)?files\//.test(d.file) ? `<a href="${esc(d.file)}" target="_blank" rel="noopener">${__("View upload")}</a>` : ""}</span></label>`).join("")
		: `<p class="text-muted">${__("No uploaded documents on this record.")}</p>`;
	const d = new frappe.ui.Dialog({
		title: __("On-campus Reporting: {0}", [frm.doc.candidate_name]),
		size: "large",
		fields: [
			{ fieldtype: "HTML", options: `<style>.clat-orig{display:flex;gap:10px;align-items:flex-start;padding:7px 0;border-bottom:1px solid var(--border-color);margin:0;font-weight:400}
				.clat-orig input{margin-top:3px}.clat-orig a{margin-left:8px;font-size:12px}.clat-orig-req{font-size:11px;color:#920C24;border:1px solid #e8c3ca;border-radius:4px;padding:0 5px}</style>
				<p class="text-muted small">${__("Compare each original with the upload, then tick it. Every mandatory document must be ticked.")}</p>
				<div class="clat-orig-list">${list}</div>
				<p class="small" style="margin-top:10px"><b>${__("Accommodation")}:</b> ${esc(stay)}</p>` },
			{ fieldtype: "Section Break", label: __("Parent / guardian present") },
			{ fieldname: "parent_relation", fieldtype: "Select", label: __("Relation"), options: ["", "Father", "Mother", "Guardian"], default: first,
				onchange() { const r = d.get_value("parent_relation"); if (names[r]) d.set_value("parent_name", names[r]); } },
			{ fieldtype: "Column Break" },
			{ fieldname: "parent_name", fieldtype: "Data", label: __("Name"), default: names[first] || "" },
			{ fieldtype: "Section Break" },
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Remarks"), default: frm.doc.reporting_remarks },
		],
		primary_action_label: __("Confirm Admission"),
		primary_action(v) {
			const seen = [...d.$wrapper.find(".clat-orig input:checked")].map((i) => i.dataset.row);
			const missing = docs.filter((x) => x.is_mandatory && !seen.includes(x.name)).map((x) => x.document_type);
			if (missing.length) {
				frappe.msgprint({ title: __("Originals not verified"), indicator: "orange",
					message: __("Tick the original of every mandatory document:") + "<ul>" + missing.map((m) => `<li>${esc(m)}</li>`).join("") + "</ul>" });
				return;
			}
			if (!v.parent_relation || !(v.parent_name || "").trim()) {
				frappe.msgprint(__("Enter the parent or guardian who came with the candidate."));
				return;
			}
			d.hide();
			run(frm, "action_mark_reported", { originals_verified: 1, parent_accompanied: 1, remarks: v.remarks,
				documents: JSON.stringify(seen), parent_name: v.parent_name, parent_relation: v.parent_relation },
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

// A document returned for correction in the grid: point to the step that tells the candidate.
function show_deficiency_headline(frm) {
	const bad = (frm.doc.documents || []).filter((d) => ["Not Verified", "Returned for Correction"].includes(d.verification_status));
	if (!bad.length || frm.is_new() || !CLAT_ASK_DOCS_FROM.includes(frm.doc.status)) return;
	const names = bad.map((d) => frappe.utils.escape_html(d.document_type)).join(", ");
	const waiting = frm.doc.status === "Returned for Correction" && frm.doc.deficiency_mail_sent_on;
	frm.dashboard.set_headline_alert(
		waiting
			? `${__("Waiting for the candidate to correct")}: ${names}. ${__("Correction mail sent on {0}.", [frappe.datetime.str_to_user(frm.doc.deficiency_mail_sent_on)])}`
			: `${__("Not verified")}: ${names}. <a href="#" class="clat-ask-docs">${__("Send the correction request for review")}</a>`,
		waiting ? "blue" : "yellow"
	);
}

function request_documents_dialog(frm) {
	// grid changes (Not Verified + remarks) must be saved first: the request text is built from them
	const ready = frm.is_dirty() ? frm.save() : Promise.resolve();
	ready.then(() => frm.call({ method: "action_deficiency_suggestion", doc: frm.doc })).then((r) => {
		const d = new frappe.ui.Dialog({
			title: __("Return for Correction"),
			fields: [
				{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
					"The request goes to a CLAT Correction Reviewer first. Only after they approve does the candidate get the correction mail with this text and can upload again. Mark each document Not Verified in the Documents tab and write what is wrong in Remarks; it is filled in here.")}</p>` },
				{ fieldname: "deficiency_details", fieldtype: "Small Text", label: __("What the candidate must fix (goes in the mail)"), reqd: 1,
					default: (r && r.message) || frm.doc.deficiency_details || "" },
				{ fieldname: "correction_deadline", fieldtype: "Datetime", label: __("Correction deadline"),
					description: __("In the mail and on the portal. Empty = the round's online verification closing time.") },
			],
			primary_action_label: __("Send for Review"),
			primary_action(v) {
				d.hide();
				run(frm, "action_request_documents", { deficiency_details: v.deficiency_details,
					correction_deadline: v.correction_deadline || "" },
					__("Sent to the reviewer"));
			},
		});
		d.show();
	});
}

// Provisionally Verified → Provisionally Accepted: the team has checked the Consortium confirmation fee.
function accept_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Mark Provisionally Accepted"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted small">${__("Check on the CLAT Consortium portal that {0} has paid the Confirmation Fee. The fee is recorded as paid and the candidate becomes <b>Provisionally Accepted</b>; the University Fee link can then be sent.", [frappe.utils.escape_html(frm.doc.candidate_name)])}</p>` },
			{ fieldname: "confirmed", fieldtype: "Check", reqd: 1, label: __("I have checked: the Consortium Confirmation Fee is paid") },
			{ fieldname: "paid_on", fieldtype: "Date", label: __("Paid on"), reqd: 1,
				default: frm.doc.confirmation_fee_paid_on || frappe.datetime.get_today() },
		],
		primary_action_label: __("Mark Provisionally Accepted"),
		primary_action(v) {
			if (!v.confirmed) return frappe.msgprint(__("Tick the check box to confirm the Consortium fee is paid."));
			d.hide();
			run(frm, "action_mark_provisionally_accepted", { paid_on: v.paid_on }, __("Provisionally Accepted"));
		},
	});
	d.show();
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
		"Correction Review": [__("A correction request is waiting for the second check by a CLAT Correction Reviewer."), null, null],
		"Returned for Correction": [__("Waiting for corrected documents. Record Verification → Yes once they are in order."), __("Record Verification"), () => verification_dialog(frm)],
		"Provisionally Verified": [__("Documents are verified. Check on the CLAT Consortium portal that the candidate paid the Confirmation Fee, then mark them Provisionally Accepted."), __("Mark Provisionally Accepted"), () => accept_dialog(frm)],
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

// Form deadline passed and the candidate has not submitted: say so, and offer the late-submission switch.
function show_deadline_headline(frm) {
	if (frm.is_new() || frm.doc.form_submitted_on || frm.doc.portal_open_for_corrections) return;
	if (!["Allotted", "Form Sent"].includes(frm.doc.status) || !frm.doc.admission_round) return;
	frappe.db.get_value("CLAT Admission Round", frm.doc.admission_round, "form_deadline").then((r) => {
		const deadline = r && r.message && r.message.form_deadline;
		if (!deadline || deadline > frappe.datetime.now_datetime()) return;
		frm.dashboard.set_headline_alert(
			`${__("The form deadline ({0}) has passed, so the candidate's portal is read-only.", [frappe.datetime.str_to_user(deadline)])}
			<a href="#" class="clat-allow-late">${__("Allow late submission for this candidate")}</a>`,
			"yellow"
		);
	});
}

// Links inside the headline banners. The banner is drawn by frm.layout.show_message, so the click is
// handled on the form wrapper (bound once per form) rather than on the banner element itself.
function bind_banner_links(frm) {
	$(frm.wrapper)
		.off("click.clat_banner")
		.on("click.clat_banner", ".clat-ask-docs", (e) => {
			e.preventDefault();
			request_documents_dialog(frm);
		})
		.on("click.clat_banner", ".clat-record-verification", (e) => {
			e.preventDefault();
			verification_dialog(frm);
		})
		.on("click.clat_banner", ".clat-allow-late", (e) => {
			e.preventDefault();
			frm.set_value("portal_open_for_corrections", 1).then(() => frm.save());
		});
}

// Documents tab: a verifier's worklist. Summary + progress, filter chips (All / To verify / Returned /
// Verified / Missing), one row per document with its Original and Re-uploaded file, Preview (or
// Compare: original and re-upload side by side) and Verify / Return. Status colours keep one meaning:
// green verified, amber to verify, red returned / missing, grey not needed. Frappe's raw grid stays
// behind "Show table (advanced)". Every value is escaped; links only to this site's /files paths.
function render_document_links(frm) {
	const field = frm.fields_dict.documents;
	if (!field || !field.$wrapper) return;
	field.$wrapper.find(".clat-board").remove();
	const rows = frm.doc.documents || [];
	if (!rows.length) return;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const canEdit = frm.perm && frm.perm[0] && frm.perm[0].write && !["Withdrawn", "Cancelled", "Rejected"].includes(frm.doc.status);
	const safe = (u) => (u && /^\/(private\/)?files\//.test(u) ? u : null);
	const ext = (u) => (u ? u.split("?")[0].split(".").pop().toLowerCase() : "");
	const isImg = (u) => ["png", "jpg", "jpeg"].includes(ext(u));
	const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
	const day = (v, withYear = true) => {
		const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v || ""));
		return m ? `${m[3]} ${MONTHS[+m[2] - 1]}${withYear ? ` ${m[1]}` : ""}` : "";
	};
	const history = frm.doc.document_history || [];
	const versions = (d) => history.filter((h) => h.document_type === d.document_type)
		.sort((a, b) => (a.version || 0) - (b.version || 0));

	// one state per row; drives the pill, the filter chips and the row accent
	const stateOf = (d) => {
		if (!safe(d.file)) return d.is_mandatory ? "missing" : "optional";
		if (d.verification_status === "Verified") return "verified";
		if (d.verification_status === "Returned for Correction") return "returned";
		if (d.verification_status === "Not Verified") return "notver";
		if (d.verification_status === "Not Applicable") return "na";
		return versions(d).length || d.correction_requested ? "reup" : "pending";
	};
	const PILL = {
		missing: ["red", __("Missing")], optional: ["grey", __("Not uploaded")], verified: ["green", __("Verified")],
		returned: ["red", __("Returned")], na: ["grey", __("Not applicable")], notver: ["red", __("Not verified · to review")],
		reup: ["amber", __("Re-uploaded")], pending: ["amber", __("To verify")],
	};
	const FILTERS = [
		["all", __("All"), () => true],
		["todo", __("To verify"), (s) => s === "pending" || s === "reup"],
		["returned", __("Returned"), (s) => s === "returned" || s === "notver"],
		["verified", __("Verified"), (s) => s === "verified"],
		["missing", __("Missing"), (s) => s === "missing"],
	];
	const states = rows.map(stateOf);
	const count = (fn) => states.filter(fn).length;
	const uploaded = rows.filter((d) => safe(d.file)).length;
	const n = {
		verified: count((s) => s === "verified"), todo: count((s) => s === "pending" || s === "reup"),
		returned: count((s) => s === "returned"), missing: count((s) => s === "missing"),
	};
	const filter = FILTERS.some((f) => f[0] === frm.__clat_doc_filter) ? frm.__clat_doc_filter : "all";
	const seg = (k, color) => (n[k] ? `<i class="${color}" style="flex:${n[k]}" title="${esc(n[k])}"></i>` : "");

	// a file chip: click to preview (or compare), the icon downloads that exact version
	const fileChip = (rowName, u, version, date, kind) => {
		const url = safe(u);
		if (!url) return `<span class="clat-none">—</span>`;
		return `<div class="clat-chip ${kind || ""}">
			<button type="button" class="clat-chip-open" data-preview="${esc(rowName)}"
				title="${esc(__("Version {0}, uploaded {1}. Click to preview.", [version, day(date) || "—"]))}">
				<span class="clat-chip-type">${esc(isImg(url) ? "IMG" : ext(url).toUpperCase() || "FILE")}</span>
				<span class="clat-chip-label">v${esc(version)} · ${esc(day(date, false)) || "—"}</span>
			</button>
			<a class="clat-chip-dl" href="${esc(url)}" download="${esc(url.split("/").pop())}" title="${__("Download")}">${frappe.utils.icon("download", "xs")}</a>
		</div>`;
	};

	// "Required · guidance" (the guidance may already say Optional: not twice)
	const guideLine = (d) => {
		const g = (d.guidance || "").trim();
		const tag = d.is_mandatory ? `<span class="clat-req">${__("Required")}</span>`
			: /^optional\b/i.test(g) ? "" : __("Optional");
		return [tag, esc(g)].filter(Boolean).join(" · ");
	};

	const row = (d, i) => {
		const state = states[i];
		const vs = versions(d);
		const cur = safe(d.file);
		const [color, label] = PILL[state];
		// Original: every earlier version (v1, v2, …); Re-uploaded: the file in use now
		const original = vs.length
			? vs.map((h, k) => fileChip(d.name, h.file, h.version || k + 1, h.uploaded_on, k ? "older" : "")).join("")
			: fileChip(d.name, cur, 1, d.uploaded_on);
		const reup = vs.length
			? fileChip(d.name, cur, vs.length + 1, d.uploaded_on, "new")
				+ `<button type="button" class="clat-compare" data-preview="${esc(d.name)}">${__("Compare")}</button>`
			: `<span class="clat-none">—</span>`;
		const view = cur && !canEdit
			? `<button class="btn btn-xs btn-default" data-preview="${esc(d.name)}">${__("Preview")}</button>`
			: "";
		const verifyBtns = canEdit && cur
			? `<button class="btn btn-xs ${state === "verified" ? "clat-on-green" : "btn-default"}" data-verify="${esc(d.name)}" title="${__("Mark as verified")}">✓ ${__("Verify")}</button>
				<button class="btn btn-xs ${state === "returned" || state === "notver" ? "clat-on-red" : "btn-default"}" data-deficient="${esc(d.name)}" title="${__("Not verified: a reviewer checks it before the candidate is asked")}">✗ ${__("Not verified")}</button>`
			: "";
		return `<tr class="st-${state}">
			<td class="clat-doc-cell">
				<div class="clat-doc-name">${esc(d.document_type)}</div>
				<div class="clat-guide" title="${esc(d.guidance || "")}">${guideLine(d)}</div>
				${d.remarks && (state === "returned" || state === "reup") ? `<div class="clat-note"><b>${__("Verifier")}:</b> ${esc(d.remarks)}</div>` : ""}
			</td>
			<td><span class="clat-pill ${color}">${esc(label)}</span></td>
			<td>${original}</td>
			<td>${reup}</td>
			<td class="clat-actions">${view}${verifyBtns ? `<div class="clat-vbtns">${verifyBtns}</div>` : ""}</td>
		</tr>`;
	};
	const visible = rows.map((d, i) => [d, i]).filter(([, i]) => FILTERS.find((f) => f[0] === filter)[2](states[i]));

	const $board = $(`<div class="clat-board">
		<style>
			.clat-board{margin-bottom:16px;--ok:#1a7f45;--ok-bg:#e7f6ec;--todo:#9a5b00;--todo-bg:#fff3dc;--bad:#b42318;--bad-bg:#fdecea}
			.clat-sum{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;margin-bottom:10px}
			.clat-sum-title{font-size:15px;font-weight:600;color:var(--heading-color,var(--text-color))}
			.clat-sum-sub{font-size:12.5px;color:var(--text-muted);margin-top:2px}
			.clat-sum-grid{font-size:12px;color:var(--text-muted);cursor:pointer;text-decoration:underline}
			.clat-bar{display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--gray-200,#ececec);margin-bottom:12px;gap:2px}
			.clat-bar i{display:block;height:100%}
			.clat-bar .green{background:var(--ok)} .clat-bar .amber{background:#e8a33d} .clat-bar .red{background:var(--bad)}
			.clat-filters{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
			.clat-filter{border:1px solid var(--border-color);background:var(--card-bg);border-radius:99px;padding:3px 12px;
				font-size:12px;color:var(--text-color);cursor:pointer;line-height:1.6}
			.clat-filter b{font-variant-numeric:tabular-nums;margin-left:4px;color:var(--text-muted);font-weight:600}
			.clat-filter.on{background:#920C24;border-color:#920C24;color:#fff}
			.clat-filter.on b{color:#fff}
			.clat-filter:focus-visible{outline:2px solid #920C24;outline-offset:2px}
			.clat-wrap{border:1px solid var(--border-color);border-radius:12px;overflow:auto}
			.clat-t{width:100%;border-collapse:collapse;font-size:12.5px}
			.clat-t th{text-align:left;font-size:11px;font-weight:600;letter-spacing:.02em;text-transform:uppercase;color:var(--text-muted);
				padding:9px 10px;background:var(--subtle-fg,#f7f7f7);border-bottom:1px solid var(--border-color);white-space:nowrap}
			.clat-t td{padding:10px 10px;border-bottom:1px solid var(--border-color);vertical-align:middle}
			.clat-t tr:last-child td{border-bottom:0}
			.clat-t tr:hover td{background:var(--fg-hover-color,#fafafa)}
			.clat-t tr.st-reup td:first-child,.clat-t tr.st-returned td:first-child,.clat-t tr.st-missing td:first-child{box-shadow:inset 3px 0 0 var(--bad)}
			.clat-t tr.st-reup td:first-child{box-shadow:inset 3px 0 0 #e8a33d}
			.clat-doc-cell{min-width:190px;max-width:250px}
			.clat-doc-name{font-weight:600;font-size:13px;color:var(--text-color);display:flex;align-items:baseline;gap:6px;flex-wrap:wrap}
			.clat-req{font-weight:600;color:var(--text-color)}
			.clat-guide{font-size:11.5px;color:var(--text-muted);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:250px}
			.clat-note{font-size:11.5px;color:var(--bad);background:var(--bad-bg);border-radius:6px;padding:3px 8px;margin-top:5px}
			.clat-pill{display:inline-block;font-size:11px;font-weight:600;border-radius:99px;padding:2px 9px;white-space:nowrap}
			.clat-pill.green{background:var(--ok-bg);color:var(--ok)}
			.clat-pill.amber{background:var(--todo-bg);color:var(--todo)}
			.clat-pill.red{background:var(--bad-bg);color:var(--bad)}
			.clat-pill.grey{background:var(--gray-100,#f3f3f3);color:var(--text-muted)}
			.clat-chip{display:flex;width:max-content;align-items:center;gap:2px;border:1px solid var(--border-color);border-radius:8px;
				white-space:nowrap;font-size:11.5px;color:var(--text-color);background:var(--card-bg)}
			.clat-chip+.clat-chip{margin-top:4px}
			.clat-chip:hover{border-color:#920C24}
			.clat-chip.new{border-color:#e8a33d;background:var(--todo-bg)}
			.clat-chip.older{opacity:.75}
			.clat-chip-open{display:inline-flex;align-items:center;gap:6px;border:0;background:none;padding:3px 2px 3px 4px;color:inherit;cursor:pointer}
			.clat-chip-open:focus-visible,.clat-compare:focus-visible{outline:2px solid #920C24;outline-offset:2px;border-radius:6px}
			.clat-compare{display:block;text-align:left;white-space:nowrap;border:0;background:none;padding:0;margin-top:4px;font-size:11.5px;font-weight:600;color:#920C24;cursor:pointer}
			.clat-compare:hover{text-decoration:underline}
			.clat-chip-type{font-size:9.5px;font-weight:700;color:#920C24;background:color-mix(in srgb,#920C24 9%,transparent);border-radius:4px;padding:1px 4px}
			.clat-chip-label{font-variant-numeric:tabular-nums}
			.clat-chip-dl{display:inline-flex;color:var(--text-muted);padding:3px 6px 3px 2px} .clat-chip-dl:hover{color:#920C24}
			.clat-none{color:var(--text-light,#bbb)}
			.clat-actions{white-space:nowrap;width:150px}
			.clat-vbtns{display:flex;gap:4px}
			.clat-vbtns .btn{flex:1;padding-left:4px;padding-right:4px}
			.clat-on-green{background:var(--ok)!important;color:#fff!important;border-color:var(--ok)!important}
			.clat-on-red{background:var(--bad)!important;color:#fff!important;border-color:var(--bad)!important}
			.clat-empty{padding:22px;text-align:center;color:var(--text-muted);font-size:12.5px}
		</style>
		<div class="clat-sum">
			<div>
				<div class="clat-sum-title">${__("{0} of {1} uploaded documents verified", [n.verified, uploaded])}</div>
				<div class="clat-sum-sub">${[
					n.todo ? __("{0} to verify", [n.todo]) : "",
					n.returned ? __("{0} returned for correction", [n.returned]) : "",
					n.missing ? __("{0} required not uploaded", [n.missing]) : "",
				].filter(Boolean).join(" · ") || __("Nothing waiting")}</div>
			</div>
			<a class="clat-sum-grid">${__("Show table (advanced)")}</a>
		</div>
		<div class="clat-bar" role="img" aria-label="${esc(__("{0} verified, {1} to verify, {2} returned or missing", [n.verified, n.todo, n.returned + n.missing]))}">
			${seg("verified", "green")}${seg("todo", "amber")}${n.returned + n.missing ? `<i class="red" style="flex:${n.returned + n.missing}"></i>` : ""}
		</div>
		<div class="clat-filters">${FILTERS.filter(([k]) => k === "all" || n[k]).map(([k, lbl]) =>
			`<button type="button" class="clat-filter${k === filter ? " on" : ""}" data-filter="${k}">${esc(lbl)}<b>${k === "all" ? rows.length : n[k]}</b></button>`).join("")}</div>
		<div class="clat-wrap"><table class="clat-t">
			<thead><tr><th>${__("Document")}</th><th>${__("Status")}</th><th>${__("Original")}</th><th>${__("Re-uploaded")}</th>
				<th>${__("Check")}</th></tr></thead>
			<tbody>${visible.length ? visible.map(([d, i]) => row(d, i)).join("")
				: `<tr><td colspan="5" class="clat-empty">${__("No documents in this view.")}</td></tr>`}</tbody></table></div>
	</div>`);
	$board.prependTo(field.$wrapper);

	// the raw grid stays available for edge cases (adding a row, editing a remark), hidden by default
	const $grid = field.grid && field.grid.wrapper ? $(field.grid.wrapper) : null;
	const gridLabel = () => (frm.__clat_show_grid ? __("Hide table") : __("Show table (advanced)"));
	if ($grid) {
		$grid.toggle(!!frm.__clat_show_grid);
		$board.find(".clat-sum-grid").text(gridLabel()).on("click", () => {
			frm.__clat_show_grid = !frm.__clat_show_grid;
			$grid.toggle(!!frm.__clat_show_grid);
			$board.find(".clat-sum-grid").text(gridLabel());
		});
	} else {
		$board.find(".clat-sum-grid").remove();
	}
	$board.on("click", "[data-filter]", (e) => {
		frm.__clat_doc_filter = e.currentTarget.dataset.filter;
		render_document_links(frm);
	});

	const setRow = (rowName, values) => {
		const row = rows.find((r) => r.name === rowName);
		if (!row) return Promise.resolve();
		return Promise.all(Object.entries(values).map(([k, v]) => frappe.model.set_value(row.doctype, row.name, k, v)))
			.then(() => frm.save());
	};
	const verify = (rowName) => setRow(rowName, { verification_status: "Verified" });
	const giveBack = (rowName) => {
		const row = rows.find((r) => r.name === rowName);
		frappe.prompt(
			[{ fieldname: "remarks", fieldtype: "Small Text", label: __("What is wrong (a reviewer checks it before the candidate sees it)"), reqd: 1,
				default: row && row.remarks }],
			(v) => setRow(rowName, { verification_status: "Not Verified", remarks: v.remarks }),
			__("Mark {0} Not Verified", [row ? row.document_type : ""]),
			__("Not Verified")
		);
	};
	$board.on("click", "[data-verify]", (e) => verify(e.currentTarget.dataset.verify));
	$board.on("click", "[data-deficient]", (e) => giveBack(e.currentTarget.dataset.deficient));

	// Preview: the file in a dialog; after a re-upload, the original and the new file side by side
	$board.on("click", "[data-preview]", (e) => {
		const d = rows.find((r) => r.name === e.currentTarget.dataset.preview);
		if (!d) return;
		const vs = versions(d);
		const pane = (u, title, meta, note) => {
			const url = safe(u);
			const body = !url ? `<div class="clat-pv-empty">${__("No file")}</div>`
				: isImg(url) ? `<img src="${esc(url)}" alt="${esc(title)}">`
				: ext(url) === "pdf" ? `<iframe src="${esc(url)}#view=FitH" title="${esc(title)}"></iframe>`
				: `<div class="clat-pv-empty"><a href="${esc(url)}" target="_blank" rel="noopener">${__("Open file")}</a></div>`;
			return `<div class="clat-pv-pane">
				<div class="clat-pv-head"><div><b>${esc(title)}</b> <span>${meta}</span></div>
					${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${__("Open in new tab")}</a>` : ""}</div>
				${note ? `<div class="clat-note">${note}</div>` : ""}
				<div class="clat-pv-body">${body}</div></div>`;
		};
		const last = vs[vs.length - 1];
		const panes = vs.length
			? pane(last.file, __("Before"), `v${esc(last.version)} · ${esc(day(last.uploaded_on))}`,
				last.remarks ? `<b>${esc(__(last.verification_status || ""))}:</b> ${esc(last.remarks)}` : "")
				+ pane(d.file, __("Re-uploaded"), `v${esc(vs.length + 1)} · ${esc(day(d.uploaded_on))}`)
			: pane(d.file, __("Uploaded"), `v1 · ${esc(day(d.uploaded_on))}`);
		const dlg = new frappe.ui.Dialog({
			title: vs.length ? __("Compare: {0}", [d.document_type]) : d.document_type,
			size: "extra-large",
			fields: [{ fieldtype: "HTML", fieldname: "pv" }],
			primary_action_label: canEdit ? `✓ ${__("Verify")}` : __("Close"),
			primary_action: () => {
				dlg.hide();
				if (canEdit) verify(d.name);
			},
			secondary_action_label: canEdit ? `✗ ${__("Not Verified")}` : null,
			secondary_action: canEdit ? () => { dlg.hide(); giveBack(d.name); } : null,
		});
		dlg.fields_dict.pv.$wrapper.html(`<style>
			.clat-pv{display:grid;grid-template-columns:repeat(${vs.length ? 2 : 1},minmax(0,1fr));gap:12px}
			.clat-pv-pane{border:1px solid var(--border-color);border-radius:10px;overflow:hidden;display:flex;flex-direction:column}
			.clat-pv-head{display:flex;justify-content:space-between;gap:8px;align-items:center;padding:8px 12px;font-size:12.5px;
				background:var(--subtle-fg,#f7f7f7);border-bottom:1px solid var(--border-color)}
			.clat-pv-head span{color:var(--text-muted)} .clat-pv-head a{color:#920C24;font-weight:600;white-space:nowrap}
			.clat-pv .clat-note{margin:8px 12px 0;font-size:12px;color:#b42318;background:#fdecea;border-radius:6px;padding:4px 8px}
			.clat-pv-body{height:65vh;display:grid;place-items:center;background:var(--gray-100,#f3f3f3)}
			.clat-pv-body iframe{width:100%;height:100%;border:0;background:#fff}
			.clat-pv-body img{max-width:100%;max-height:100%;object-fit:contain}
			.clat-pv-empty{color:var(--text-muted)}
			@media (max-width:760px){.clat-pv{grid-template-columns:1fr}.clat-pv-body{height:50vh}}
		</style><div class="clat-pv">${panes}</div>`);
		dlg.show();
	});
}

// One chip per document: re-uploaded after a return for correction → "Re-uploaded · to verify"; still sent back → "Sent back".
function doc_state_chip(d, chip) {
	if (d.correction_requested && d.file && d.verification_status === "Pending") {
		return `<span class="clat-doc-chip reup">${__("Re-uploaded · to verify")}</span>`;
	}
	if (d.correction_requested && d.verification_status === "Returned for Correction") {
		return `<span class="clat-doc-chip bad">${__("Sent back")}</span>`;
	}
	return chip(d.verification_status === "Pending" && d.file ? "To verify" : d.verification_status);
}

// The candidate sent corrections back: tell the verifier what to check again.
function show_corrections_headline(frm) {
	if (!["Form Submitted", "Interview Scheduled"].includes(frm.doc.status)) return;
	const redo = (frm.doc.documents || []).filter((d) => d.correction_requested && d.file && d.verification_status === "Pending");
	if (!redo.length) return;
	const names = redo.map((d) => frappe.utils.escape_html(d.document_type)).join(", ");
	frm.dashboard.set_headline_alert(
		`${__("Corrections received on {0}: verify {1}.", [frappe.datetime.str_to_user(frm.doc.form_submitted_on), names])}
		<a href="#" class="clat-record-verification">${__("Record Verification")}</a>`,
		"blue"
	);
}
