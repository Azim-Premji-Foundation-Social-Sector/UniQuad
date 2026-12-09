// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const CLAT_STATUS_COLOR = {
	"Allotted": "gray", "Form Sent": "blue", "Form Submitted": "cyan", "Interview Scheduled": "purple",
	"Returned for Correction": "orange", "Provisionally Accepted": "light-blue", "Fee Pending": "yellow",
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
	if (CLAT_ASK_DOCS_FROM.includes(s)) {
		frm.add_custom_button(s === "Returned for Correction" ? __("Return for Correction Again") : __("Return for Correction (mail)"),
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

// University Fee: the receipt (print format "CLAT Fee Receipt") and every online payment attempt
function add_fee_buttons(frm) {
	if (frm.doc.university_fee_status === "Paid") {
		frm.add_custom_button(__("Fee Receipt (PDF)"), () => {
			const q = new URLSearchParams({ doctype: frm.doctype, name: frm.doc.name, format: "CLAT Fee Receipt", no_letterhead: 1 });
			window.open(`/api/method/frappe.utils.print_format.download_pdf?${q}`, "_blank");
		}, __("Fee"));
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
			frappe.confirm(__("The candidate is logged out and sets a new password at the next visit (Admit Card Number, then Date of Birth). Continue?"), () =>
				run(frm, "action_reset_portal_password", {}, __("Portal password reset. The candidate sets a new password at the next visit."))), __("Portal"));
	}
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
		const programme = frm.doc.programme_level === "PG" ? __("LLM") : __("BA LLB");
		// Verifier: the team of the candidate's programme from CLAT Admission Settings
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
					: __("No verifier team for {0} yet: add it in CLAT Admission Settings → Verifier teams.", [programme]) };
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
					{ value: "Returned for Correction", label: __("No: return for correction (mail to the candidate)") },
					{ value: "Rejected", label: __("Reject the candidate") },
				], default: "Verified" },
			{ fieldname: "mark_documents_verified", fieldtype: "Check", default: 1,
				label: __("Mark every uploaded document that is still Pending as Verified"),
				depends_on: "eval:doc.result=='Verified'" },
			{ fieldname: "deficiency_details", fieldtype: "Small Text", label: __("Correction needed (goes to the candidate)"),
				depends_on: "eval:doc.result=='Returned for Correction'", mandatory_depends_on: "eval:doc.result=='Returned for Correction'",
				description: __("Filled in from documents returned for correction in the Documents tab (save the form first)."),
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
// (notification + "Assigned to me"); a verifier with only AAD Staff sees just their candidates.
function assign_verifiers_dialog(frm) {
	const esc = frappe.utils.escape_html;
	const team = (frm.doc.__onload && frm.doc.__onload.verifier_team) || [];
	const programme = frm.doc.programme_level === "PG" ? __("LLM") : __("BA LLB");
	if (!team.length) {
		frappe.msgprint(__("No verifier team for {0}. Add it in CLAT Admission Settings → Verifier teams.", [programme]));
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
		? (frm.doc.hostel_required === "Yes" ? __("LLM: off-campus accommodation, only if available") : __("Not opted"))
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
	const bad = (frm.doc.documents || []).filter((d) => d.verification_status === "Returned for Correction");
	if (!bad.length || frm.is_new() || !CLAT_ASK_DOCS_FROM.includes(frm.doc.status)) return;
	const names = bad.map((d) => frappe.utils.escape_html(d.document_type)).join(", ");
	const waiting = frm.doc.status === "Returned for Correction" && frm.doc.deficiency_mail_sent_on;
	frm.dashboard.set_headline_alert(
		waiting
			? `${__("Waiting for the candidate to correct")}: ${names}. ${__("Correction mail sent on {0}.", [frappe.datetime.str_to_user(frm.doc.deficiency_mail_sent_on)])}`
			: `${__("Returned for correction")}: ${names}. <a href="#" class="clat-ask-docs">${__("Send the correction mail")}</a>`,
		waiting ? "blue" : "yellow"
	);
}

function request_documents_dialog(frm) {
	// grid changes (Returned for Correction + remarks) must be saved first: the mail text is built from them
	const ready = frm.is_dirty() ? frm.save() : Promise.resolve();
	ready.then(() => frm.call({ method: "action_deficiency_suggestion", doc: frm.doc })).then((r) => {
		const d = new frappe.ui.Dialog({
			title: __("Ask for Documents"),
			fields: [
				{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
					"The candidate gets the correction mail with this text, and their portal reopens so they can upload again. Tip: mark each document as Returned for Correction in the Documents tab and write what is wrong in Remarks; it is filled in here and shown next to that document on the portal.")}</p>` },
				{ fieldname: "deficiency_details", fieldtype: "Small Text", label: __("What the candidate must fix (goes in the mail)"), reqd: 1,
					default: (r && r.message) || frm.doc.deficiency_details || "" },
				{ fieldname: "correction_deadline", fieldtype: "Datetime", label: __("Correction deadline"),
					description: __("In the mail and on the portal. Empty = the round's online verification closing time.") },
				{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the correction mail now"), default: 1 },
			],
			primary_action_label: __("Send"),
			primary_action(v) {
				d.hide();
				run(frm, "action_request_documents", { deficiency_details: v.deficiency_details, send_mail: v.send_mail ? 1 : 0,
					correction_deadline: v.correction_deadline || "" },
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
		"Returned for Correction": [__("Waiting for corrected documents. Record Verification → Yes once they are in order."), __("Record Verification"), () => verification_dialog(frm)],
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

// Documents tab: one table row per document with a small preview, status, upload date, View / Download and
// Verified / Return for Correction buttons; Frappe's raw grid is behind "Show table (advanced)".
function render_document_links(frm) {
	const field = frm.fields_dict.documents;
	if (!field || !field.$wrapper) return;
	field.$wrapper.find(".clat-board").remove();
	const rows = frm.doc.documents || [];
	if (!rows.length) return;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const canEdit = frm.perm && frm.perm[0] && frm.perm[0].write && !["Withdrawn", "Cancelled", "Rejected"].includes(frm.doc.status);

	const counts = { total: rows.length, verified: 0, toVerify: 0, deficient: 0, missing: 0 };
	rows.forEach((d) => {
		if (!d.file) counts.missing += d.is_mandatory ? 1 : 0;
		else if (d.verification_status === "Verified") counts.verified += 1;
		else if (d.verification_status === "Returned for Correction") counts.deficient += 1;
		else counts.toVerify += 1;
	});
	const pct = Math.round((100 * counts.verified) / Math.max(rows.filter((d) => d.file).length, 1));

	const row = (d, i) => {
		const url = d.file && /^\/(private\/)?files\//.test(d.file) ? d.file : null;
		const ext = url ? url.split(".").pop().toLowerCase() : "";
		const name = url ? url.split("/").pop() : "";
		const thumb = !url
			? `<span class="clat-thumb empty">${frappe.utils.icon("file-x", "sm")}</span>`
			: ["png", "jpg", "jpeg"].includes(ext)
				? `<a class="clat-thumb" href="${esc(url)}" target="_blank" rel="noopener"><img src="${esc(url)}" alt="" loading="lazy"></a>`
				: `<a class="clat-thumb pdf" href="${esc(url)}" target="_blank" rel="noopener">${esc(ext.toUpperCase() || "FILE")}</a>`;
		const state = !url ? (d.is_mandatory ? "missing" : "optional")
			: d.correction_requested && d.verification_status === "Pending" ? "reup"
			: d.verification_status === "Returned for Correction" ? "deficient"  // style key
			: (d.verification_status || "Pending").toLowerCase();
		const label = { missing: __("Missing"), optional: __("Not uploaded"), reup: __("Re-uploaded · to verify"),
			pending: __("To verify"), verified: __("Verified"), deficient: __("Returned for correction"),
			"not applicable": __("Not applicable") }[state] || __(d.verification_status);
		const cls = esc(state.replace(" ", "-"));
		return `<tr class="${cls}">
			<td class="clat-num">${i + 1}</td>
			<td><div class="clat-doc">${thumb}<div class="clat-doc-text">
				<div class="clat-doc-title">${esc(d.document_type)}${d.is_mandatory ? ' <span class="clat-req">*</span>' : ""}</div>
				${d.remarks ? `<div class="clat-remark">${esc(d.remarks)}</div>` : ""}
				${d.guidance ? `<div class="clat-guide" title="${esc(d.guidance)}">${esc(d.guidance)}</div>` : ""}
			</div></div></td>
			<td><span class="clat-pill ${cls}">${esc(label)}</span></td>
			<td class="clat-date">${d.uploaded_on ? esc(frappe.datetime.str_to_user(d.uploaded_on).split(" ")[0]) : "—"}</td>
			<td class="clat-act">${url ? `<a class="btn btn-xs btn-default" href="${esc(url)}" target="_blank" rel="noopener">${__("View")}</a>
				<a class="btn btn-xs btn-default" href="${esc(url)}" download="${esc(name)}">${__("Download")}</a>` : ""}</td>
			<td class="clat-act">${canEdit && url ? `<button class="btn btn-xs ${d.verification_status === "Verified" ? "btn-primary" : "btn-default"}" data-verify="${esc(d.name)}">✓ ${__("Verified")}</button>
				<button class="btn btn-xs ${d.verification_status === "Returned for Correction" ? "btn-primary" : "btn-default"}" data-deficient="${esc(d.name)}">✗ ${__("Returned for Correction")}</button>` : ""}</td>
		</tr>`;
	};

	const $board = $(`<div class="clat-board">
		<style>
			.clat-board{margin-bottom:16px}
			.clat-board-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}
			.clat-board-stats{display:flex;gap:16px;flex-wrap:wrap;font-size:12.5px;color:var(--text-muted)}
			.clat-board-stats b{color:var(--text-color);font-size:15px;margin-right:4px}
			.clat-board-bar{height:6px;border-radius:99px;background:var(--gray-200,#ececec);overflow:hidden;margin-bottom:14px}
			.clat-board-bar i{display:block;height:100%;background:#920C24}
			.clat-doc-table-wrap{border:1px solid var(--border-color);border-radius:12px;overflow:auto}
			.clat-doc-table{width:100%;border-collapse:collapse;font-size:12.5px}
			.clat-doc-table th{text-align:left;font-size:11.5px;font-weight:600;color:var(--text-muted);padding:9px 12px;
				background:color-mix(in srgb,#920C24 5%,var(--card-bg));border-bottom:1px solid var(--border-color);white-space:nowrap}
			.clat-doc-table td{padding:10px 12px;border-bottom:1px solid var(--border-color);vertical-align:middle}
			.clat-doc-table tr:last-child td{border-bottom:0}
			.clat-doc-table tr:hover td{background:var(--fg-hover-color,#fafafa)}
			.clat-doc-table tr.deficient td:first-child,.clat-doc-table tr.missing td:first-child,
			.clat-doc-table tr.reup td:first-child{box-shadow:inset 3px 0 0 #920C24}
			.clat-num{width:36px;color:var(--text-muted);font-variant-numeric:tabular-nums}
			.clat-doc{display:flex;gap:10px;align-items:center;min-width:240px}
			.clat-thumb{flex:none;width:40px;height:40px;border-radius:8px;overflow:hidden;display:grid;place-items:center;
				border:1px solid var(--border-color);background:color-mix(in srgb,#920C24 5%,var(--card-bg));color:#920C24;
				font-size:10px;font-weight:700;text-decoration:none}
			.clat-thumb img{width:100%;height:100%;object-fit:cover}
			.clat-thumb.empty{color:var(--text-muted)}
			.clat-thumb svg{stroke:currentColor}
			.clat-doc-text{min-width:0}
			.clat-doc-title{font-weight:600;font-size:13px}
			.clat-req{color:#920C24}
			.clat-remark{font-size:12px;color:#920C24;margin-top:2px}
			.clat-guide{font-size:11.5px;color:var(--text-muted);max-width:420px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
			.clat-pill{display:inline-block;font-size:11px;font-weight:600;border-radius:99px;padding:2px 9px;white-space:nowrap;
				background:var(--gray-100,#f3f3f3);color:var(--text-muted)}
			.clat-pill.verified{background:color-mix(in srgb,#920C24 10%,transparent);color:#920C24}
			.clat-pill.deficient,.clat-pill.missing{background:#920C24;color:#fff}
			.clat-pill.reup{background:#fff;color:#920C24;border:1px solid #920C24}
			.clat-date{white-space:nowrap;color:var(--text-muted);font-variant-numeric:tabular-nums}
			.clat-act{white-space:nowrap;text-align:right}
			.clat-act .btn{margin-left:4px}
			.clat-toggle-grid{font-size:12px;color:var(--text-muted);cursor:pointer;text-decoration:underline}
		</style>
		<div class="clat-board-head">
			<div class="clat-board-stats">
				<span><b>${counts.total}</b>${__("documents")}</span>
				<span><b>${counts.verified}</b>${__("verified")}</span>
				<span><b>${counts.toVerify}</b>${__("to verify")}</span>
				<span><b>${counts.deficient}</b>${__("need correction")}</span>
				${counts.missing ? `<span><b>${counts.missing}</b>${__("required, missing")}</span>` : ""}
			</div>
			<a class="clat-toggle-grid">${__("Show table (advanced)")}</a>
		</div>
		<div class="clat-board-bar"><i style="width:${pct}%"></i></div>
		<div class="clat-doc-table-wrap"><table class="clat-doc-table">
			<thead><tr><th>#</th><th>${__("Document")}</th><th>${__("Status")}</th><th>${__("Uploaded")}</th>
				<th class="clat-act">${__("File")}</th><th class="clat-act">${__("Verify")}</th></tr></thead>
			<tbody>${rows.map(row).join("")}</tbody></table></div>
	</div>`);
	$board.prependTo(field.$wrapper);

	// the raw grid stays available for edge cases (adding a row, editing a remark), hidden by default
	const $grid = field.grid && field.grid.wrapper ? $(field.grid.wrapper) : null;
	if ($grid) {
		if (!frm.__clat_show_grid) $grid.hide();
		$board.find(".clat-toggle-grid").text(frm.__clat_show_grid ? __("Hide table") : __("Show table (advanced)"))
			.on("click", () => {
				frm.__clat_show_grid = !frm.__clat_show_grid;
				$grid.toggle(!!frm.__clat_show_grid);
				$board.find(".clat-toggle-grid").text(frm.__clat_show_grid ? __("Hide table") : __("Show table (advanced)"));
			});
	}

	const setRow = (rowName, values) => {
		const row = rows.find((r) => r.name === rowName);
		if (!row) return Promise.resolve();
		return Promise.all(Object.entries(values).map(([k, v]) => frappe.model.set_value(row.doctype, row.name, k, v)))
			.then(() => frm.save());
	};
	$board.on("click", "[data-verify]", (e) => setRow(e.currentTarget.dataset.verify, { verification_status: "Verified" }));
	$board.on("click", "[data-deficient]", (e) => {
		const rowName = e.currentTarget.dataset.deficient;
		const row = rows.find((r) => r.name === rowName);
		frappe.prompt(
			[{ fieldname: "remarks", fieldtype: "Small Text", label: __("What is wrong (the candidate sees this)"), reqd: 1,
				default: row && row.remarks }],
			(v) => setRow(rowName, { verification_status: "Returned for Correction", remarks: v.remarks }),
			__("Return {0} for correction", [row ? row.document_type : ""]),
			__("Return for Correction")
		);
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
