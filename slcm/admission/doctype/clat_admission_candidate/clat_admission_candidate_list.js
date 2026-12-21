// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const CLAT_LIST_COLORS = {
	"Allotted": "gray", "Form Sent": "blue", "Form Submitted": "cyan", "Interview Scheduled": "purple",
	"Correction Review": "yellow", "Returned for Correction": "orange", "Provisionally Verified": "cyan", "Provisionally Accepted": "light-blue", "Fee Pending": "yellow",
	"Fee Paid": "green", "Admission Confirmed": "green", "Enrolled": "darkgreen",
	"Withdrawn": "gray", "Cancelled": "red", "Rejected": "red",
};
// same keys as MAIL_TYPES in slcm/admission/clat/__init__.py, in the order of the CLAT Admission Settings mail templates
const CLAT_MAIL_TYPES = [
	["form", __("Admission Form")], ["form_reminder", __("Form Reminder")], ["interview", __("Interview Schedule")], ["deficiency", __("Returned for Correction")],
	["form_received", __("Application Form Received")], ["corrections_received", __("Corrected Documents Received")],
	["acceptance", __("Provisional Acceptance")], ["fee", __("University Fee Payment")], ["fee_reminder", __("Fee Reminder")],
	["fee_received", __("Fee Received")], ["cancellation", __("Admission Cancelled")], ["reporting", __("Reporting Day")],
	["xii_reminder", __("Class XII Reminder")],
];
const CLAT_BULK_METHOD = "slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate.bulk_action";
const CLAT_IMPORT_METHOD = "slcm.admission.doctype.clat_admission_round.clat_admission_round.import_allotment_list";

frappe.listview_settings["CLAT Admission Candidate"] = {
	add_fields: ["status", "university_fee_status"],
	get_indicator(doc) {
		let label = __(doc.status);
		if (doc.status === "Fee Pending" && doc.university_fee_status === "Overdue") label = __("Fee Overdue");
		return [label, CLAT_LIST_COLORS[doc.status] || "gray", "status,=," + doc.status];
	},
	onload(listview) {
		const group = __("CLAT Bulk Actions");
		// same order as the stages in CLAT Admission Settings (Mail Templates tab); all but the import
		// need candidates ticked in the list
		const actions = [
			{ label: __("Import Allotment List…"), run: () => import_allotment_dialog(listview) },
			{ action: "send_form", label: __("Send Admission Form") },
			{ action: "send_form_reminder", label: __("Send Form Reminder") },
			{ label: __("Assign Verifiers…"), run: () => assign_verifiers_dialog(listview) },
			{ label: __("Interview Slots (Excel)…"), run: () => slot_sheet_list_dialog(listview) },
			{ action: "schedule_interview", label: __("Schedule Interview (same slot)…"), dialog: schedule_fields },
			{ action: "send_interview_mail", label: __("Resend Interview Mail") },
			{ action: "request_documents", label: __("Return for Correction (mail)…"), dialog: documents_fields },
			{ action: "mark_confirmation_fee", label: __("Mark Consortium Confirmation Fee Paid…"), dialog: confirmation_fields },
			{ action: "mark_provisionally_accepted", label: __("Mark Provisionally Accepted…"), dialog: accept_fields },
			{ action: "send_fee_link", label: __("Send Fee Payment Link") },
			{ action: "close", label: __("Withdraw / Cancel…"), dialog: close_fields },
			{ action: "send_reporting_mail", label: __("Send Reporting Day Mail") },
			{ action: "create_student", label: __("Create Student") },
			{ action: "resend_mail", label: __("Resend a Mail…"), dialog: mail_fields },
			{ label: __("Set Portal Password (no mail)…"), run: () => set_password_dialog(listview) },
		];
		actions.forEach((a) => {
			listview.page.add_inner_button(a.label, () => (a.run ? a.run() : start_bulk(listview, a)), group);
		});
	},
};

// Assign Verifiers: the ticked candidates get the chosen verifier(s) (first = lead); each one is
// checked against the verifier team of the candidate's programme on the server.
function assign_verifiers_dialog(listview) {
	const names = listview.get_checked_items(true);
	if (!names.length) {
		frappe.msgprint({ title: __("Select candidates"), indicator: "orange", message: __("Tick the candidates in the list first, then choose Assign Verifiers.") });
		return;
	}
	const d = new frappe.ui.Dialog({
		title: __("Assign Verifiers · {0} candidate(s)", [names.length]),
		fields: [
			{ fieldname: "verifiers", fieldtype: "MultiSelectList", label: __("Verifiers"), reqd: 1,
				description: __("From the round's Interview Verifiers team; the first one is the lead."),
				get_data: (txt) => {
					const q = (txt || "").toLowerCase();
					return CLAT_VERIFIERS.filter((o) => !q || o.text.toLowerCase().includes(q));
				} },
			{ fieldname: "mode", fieldtype: "Select", label: __("Existing verifiers"),
				options: [{ value: "replace", label: __("Replace them") }, { value: "add", label: __("Keep them and add these") }], default: "replace" },
		],
		primary_action_label: __("Assign"),
		primary_action(v) {
			d.hide();
			frappe.call({ method: "slcm.admission.clat.verifiers.assign_verifiers",
				args: { candidates: JSON.stringify(names), verifiers: JSON.stringify(v.verifiers || []), mode: v.mode },
				freeze: true, freeze_message: __("Assigning...") }).then((r) => {
				const m = r.message || {};
				const failed = (m.failed || []).map((x) => `<li><b>${frappe.utils.escape_html(x.name)}</b>: ${frappe.utils.escape_html(x.error)}</li>`).join("");
				frappe.msgprint({ title: __("Verifiers assigned"), indicator: failed ? "orange" : "green",
					message: __("Assigned {0}.", [m.done || 0]) + (failed ? `<br>${__("Not done")}:<ul>${failed}</ul>` : "") });
				listview.refresh();
			});
		},
	});
	d.show();
}

// Set Portal Password: one known password on the ticked candidates, no mail. Its own endpoint (not
// bulk_action), so the password never goes to a background job; the server checks permlevel-1 write.
function set_password_dialog(listview) {
	const names = listview.get_checked_items(true);
	if (!names.length) {
		frappe.msgprint({ title: __("Select candidates"), indicator: "orange", message: __("Tick the candidates in the list first, then choose Set Portal Password.") });
		return;
	}
	const d = new frappe.ui.Dialog({
		title: __("Set Portal Password · {0} candidate(s)", [names.length]),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted">${__("Every ticked candidate gets this password. They log in at /clat-admission with their Admit Card Number and this password. No mail is sent: share it yourself. Older portal sessions end.")}</p>` },
			{ fieldname: "new_password", fieldtype: "Password", label: __("New password"), reqd: 1,
				description: __("8 to 128 characters, with letters and numbers, without the admit card number.") },
			{ fieldname: "confirm_password", fieldtype: "Password", label: __("Confirm password"), reqd: 1 },
		],
		primary_action_label: __("Set for {0}", [names.length]),
		primary_action(v) {
			if (v.new_password !== v.confirm_password) {
				frappe.msgprint({ title: __("Passwords do not match"), indicator: "orange", message: __("Enter the same password in both boxes.") });
				return;
			}
			d.hide();
			frappe.call({
				method: "slcm.admission.doctype.clat_admission_candidate.clat_admission_candidate.bulk_set_portal_password",
				args: { names, new_password: v.new_password }, freeze: true, freeze_message: __("Setting passwords..."),
			}).then((r) => {
				const m = r.message || {};
				const failed = (m.failed || []).map((f) => `<li><b>${frappe.utils.escape_html(f.name)}</b>: ${frappe.utils.escape_html(f.error)}</li>`).join("");
				frappe.msgprint({ title: __("Set Portal Password"), indicator: failed ? "orange" : "green",
					message: __("Password set for {0}. No mail was sent.", [m.done || 0]) + (failed ? `<br>${__("Not done")}:<ul>${failed}</ul>` : "") });
				listview.clear_checked_items && listview.clear_checked_items();
			});
		},
	});
	d.show();
}

function start_bulk(listview, a) {
	const names = listview.get_checked_items(true);
	if (!names.length) {
		frappe.msgprint({ title: __("Select candidates"), indicator: "orange",
			message: __("Tick the candidates in the list first, then choose {0}.", [`<b>${frappe.utils.escape_html(a.label)}</b>`]) });
		return;
	}
	const label = a.label.replace("…", "");
	if (!a.dialog) {
		frappe.confirm(__("{0} for {1} candidate(s)?", [label, names.length]), () => run_bulk(listview, names, a.action, {}, label));
		return;
	}
	const d = new frappe.ui.Dialog({
		title: `${label} · ${names.length} ${__("candidate(s)")}`,
		fields: a.dialog(),
		size: a.action === "schedule_interview" ? "large" : undefined,
		primary_action_label: __("Apply to {0}", [names.length]),
		primary_action(values) {
			d.hide();
			Object.keys(values).forEach((k) => { if (typeof values[k] === "boolean") values[k] = values[k] ? 1 : 0; });
			run_bulk(listview, names, a.action, values, label);
		},
	});
	d.show();
}

function run_bulk(listview, names, action, params, label) {
	frappe.call({ method: CLAT_BULK_METHOD, args: { names, action, params }, freeze: true, freeze_message: __("Working...") })
		.then((r) => {
			const m = r.message || {};
			if (m.queued) {
				frappe.msgprint(__("Running in the background for {0} candidates. You will get a notification when it is done.", [m.count]));
			} else {
				const failed = m.failed || [];
				const rows = failed.map((f) => `<li><b>${frappe.utils.escape_html(f.name)}</b>: ${frappe.utils.escape_html(f.error)}</li>`).join("");
				frappe.msgprint({
					title: label,
					indicator: failed.length ? "orange" : "green",
					message: __("Done for {0}.", [m.done || 0]) + (rows ? `<br>${__("Not done")}:<ul>${rows}</ul>` : ""),
				});
			}
			listview.clear_checked_items && listview.clear_checked_items();
			listview.refresh();
		});
}

function current_round(listview) {
	const f = (listview.filter_area ? listview.filter_area.get() : listview.filters || [])
		.find((x) => x[1] === "admission_round" && x[2] === "=");
	return f ? f[3] : undefined;
}

function import_allotment_dialog(listview) {
	const d = new frappe.ui.Dialog({
		title: __("Import Allotment List"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
				"CSV or Excel with the Consortium columns: Admit Card Number, Application No, Name, Gender, Mobile Number, Alternate Number, Email Id, Counselling Fee Paid, Rank, Category, Alloted Category, Horizontal Category, candidate Status, Confirmation Fee. Candidates are matched on Admit Card Number; re-importing updates them.")}</p>
				<p><a href="/api/method/slcm.admission.clat.importer.download_allotment_template" target="_blank" rel="noopener">
					${frappe.utils.icon("download", "sm")} ${__("Download sample sheet")}</a>
				<span class="text-muted small">${__("(the columns to use, with 3 example rows; delete them before importing)")}</span></p>` },
			{ fieldname: "admission_round", fieldtype: "Link", options: "CLAT Admission Round", label: __("Round"), reqd: 1,
				default: current_round(listview) },
			{ fieldname: "file_url", fieldtype: "Attach", label: __("File"), reqd: 1 },
			{ fieldname: "update_existing", fieldtype: "Check", label: __("Update candidates already in this round"), default: 1 },
		],
		primary_action_label: __("Import"),
		primary_action(v) {
			d.hide();
			frappe.call({ method: CLAT_IMPORT_METHOD, freeze: true, freeze_message: __("Importing..."),
				args: { admission_round: v.admission_round, file_url: v.file_url, update_existing: v.update_existing ? 1 : 0 } })
				.then((r) => {
					const m = r.message || {};
					if (m.queued) {
						frappe.msgprint(__("{0} rows are importing in the background. You will get a notification when it is done.", [m.rows]));
						return;
					}
					const errs = (m.errors || []).map((e) => `<li>${__("Row")} ${cint(e.row)}: ${frappe.utils.escape_html(e.error)}</li>`).join("");
					const warns = (m.warnings || []).map((w) => `<li>${__("Row")} ${cint(w.row)}: ${frappe.utils.escape_html(w.warning)}</li>`).join("");
					frappe.msgprint({ title: __("Import finished"), indicator: errs || warns ? "orange" : "green",
						message: __("Created {0}, updated {1}, skipped {2}.", [m.created || 0, m.updated || 0, m.skipped || 0]) +
							(errs ? `<br>${__("Errors")}:<ul>${errs}</ul>` : "") +
							(warns ? `<br>${__("Imported, but check against the Consortium list")}:<ul>${warns}</ul>` : "") });
					listview.refresh();
				});
		},
	});
	d.show();
}

// Interview Slots (Excel) for a whole round, from the Candidates list: the round's numbers, then
// 1 download the Slot Sheet, 2 upload it with one Zoom meeting per row (Waiting Room on),
// 3 assign everyone waiting in rank order and email each their own slot's details.
const CLAT_SLOTS = "slcm.admission.clat.interview_slots";

// the CLAT Interview Schedule report: each slot with the candidates in it
const schedule_url = (round) => `/desk/query-report/${encodeURIComponent("CLAT Interview Schedule")}?admission_round=${encodeURIComponent(round)}`;

function slot_sheet_list_dialog(listview) {
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	// ticked rows: Assign & Email works on just those; nothing ticked = everyone waiting in the round
	const picked = listview.get_checked_items(true);
	const cand_arg = picked.length ? JSON.stringify(picked) : undefined;
	const d = new frappe.ui.Dialog({
		title: __("Interview Slots (Excel)"),
		size: "large",
		fields: [
			{ fieldname: "admission_round", fieldtype: "Link", options: "CLAT Admission Round", label: __("Round"), reqd: 1,
				default: current_round(listview), onchange: () => load() },
			{ fieldname: "overview", fieldtype: "HTML" },
			{ fieldtype: "Section Break", label: __("1. Download the Slot Sheet") },
			{ fieldname: "download_html", fieldtype: "HTML" },
			{ fieldtype: "Section Break", label: __("2. Create the Zoom meetings and upload the sheet") },
			{ fieldname: "upload_help", fieldtype: "HTML", options: `<p class="text-muted small">${__(
				"One Zoom meeting per row with the <b>Waiting Room on</b>. Paste its link, Meeting ID and Passcode and enter Yes under Waiting Room. Rows without a link are skipped; if any row is wrong nothing is saved and the rows to fix are listed.")}</p>` },
			{ fieldname: "file_url", fieldtype: "Attach", label: __("Filled Slot Sheet (.xlsx)"), onchange: () => upload() },
			{ fieldname: "view_html", fieldtype: "HTML" },
			{ fieldtype: "Section Break", label: __("3. Assign and email") },
			{ fieldname: "scope_html", fieldtype: "HTML" },
			{ fieldname: "send_mail", fieldtype: "Check", default: 1, label: __("Email each candidate their slot's date, time, Zoom link, Meeting ID and Passcode") },
			{ fieldname: "include_not_submitted", fieldtype: "Check", label: __("Include candidates who have not submitted the form yet") },
			{ fieldname: "reslot_missed", fieldtype: "Check", default: 1, label: __("Also give a new slot to candidates whose interview date passed without a result") },
		],
		primary_action_label: __("Assign & Email"),
		primary_action(v) {
			frappe.call({ method: `${CLAT_SLOTS}.assign_round_slots`, type: "POST", freeze: true, freeze_message: __("Assigning..."),
				args: { round_name: v.admission_round, send_mail: v.send_mail ? 1 : 0,
					include_not_submitted: v.include_not_submitted ? 1 : 0, reslot_missed: v.reslot_missed ? 1 : 0,
					candidates: cand_arg } })
				.then((r) => {
					const m = r.message || {};
					d.hide();
					listview.refresh();
					const view_btn = `<p style="margin-top:10px"><a class="btn btn-sm btn-primary" href="${schedule_url(v.admission_round)}">${__("View slots and candidates")}</a></p>`;
					if (m.queued) {
						frappe.msgprint({ title: __("Interview slots"), indicator: "blue", message:
							__("{0} candidates are being scheduled and mailed in the background. You will get a notification when it is done.", [m.candidates]) + view_btn });
						return;
					}
					const errs = (m.failed || []).map((f) => `<li>${esc(f.name)}: ${esc(f.error)}</li>`).join("");
					frappe.msgprint({ title: __("Interview slots"), indicator: m.unassigned || errs ? "orange" : "green",
						message: __("Assigned {0}. Waiting for a slot: {1}.", [m.assigned || 0, m.unassigned || 0])
							+ (m.not_waiting ? `<br>${__("{0} of the selected candidates were left alone: they are not waiting for a slot in this round.", [m.not_waiting])}` : "")
							+ (m.unassigned ? `<br>${__("Add more slots to the sheet and upload it again.")}` : "")
							+ (errs ? `<ul>${errs}</ul>` : "") + view_btn });
				});
		},
	});

	const load = () => {
		const round = d.get_value("admission_round");
		const $o = d.fields_dict.overview.$wrapper;
		const $dl = d.fields_dict.download_html.$wrapper;
		if (!round) {
			$o.html(`<p class="text-muted small">${__("Choose the round (or filter the list by Round first).")}</p>`);
			$dl.empty();
			return;
		}
		frappe.call({ method: `${CLAT_SLOTS}.get_slot_overview`, type: "GET", args: { round_name: round, candidates: cand_arg } }).then((r) => {
			const o = r.message || {};
			const short = Math.max((o.waiting || 0) - (o.free_seats || 0), 0);
			const fig = (n, l, warn) => `<div class="cso-fig${warn ? " warn" : ""}"><b>${esc(n)}</b><span>${esc(l)}</span></div>`;
			$o.html(`<style>
				.cso-figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border:1px solid var(--border-color);border-radius:10px;margin:4px 0 6px}
				.cso-fig{padding:10px 12px}.cso-fig+.cso-fig{border-left:1px solid var(--border-color)}
				.cso-fig b{display:block;font-size:20px;font-variant-numeric:tabular-nums}.cso-fig span{font-size:12px;color:var(--text-muted)}
				.cso-fig.warn b{color:#b42318}
				.cso-note{font-size:12px;color:#b42318;margin-bottom:4px}
				.cso-scope{font-size:13px;background:var(--subtle-fg);border:1px solid var(--border-color);border-radius:8px;padding:8px 10px;margin-bottom:6px}
				@media (max-width:600px){.cso-figs{grid-template-columns:repeat(2,minmax(0,1fr))}}
			</style>
			<div class="cso-figs">${fig(o.waiting || 0, __("waiting for a slot"))}${fig(o.usable || 0, __("usable slots"))}
				${fig(o.free_seats || 0, __("free seats"), short)}${fig(o.max_per_slot || 8, __("max per slot"))}</div>
			${o.no_link || o.no_waiting_room ? `<div class="cso-note">${esc([
				o.no_link ? __("{0} slots without a meeting link", [o.no_link]) : "",
				o.no_waiting_room ? __("{0} slots without the Waiting Room confirmed", [o.no_waiting_room]) : ""].filter(Boolean).join(" · "))}</div>` : ""}`);
			$dl.html(`<p class="small text-muted">${short
				? __("The sheet has the round's current slots plus {0} new rows so all {1} waiting candidates fit, at most {2} per slot.", [o.slots_needed, o.waiting, o.max_per_slot])
				: __("The sheet has the round's current slots; there are seats for everyone waiting.")}</p>
				<a class="btn btn-sm btn-default" href="/api/method/${CLAT_SLOTS}.download_slot_sheet?round_name=${encodeURIComponent(round)}">
					${frappe.utils.icon("download", "sm")} ${__("Download Slot Sheet")}</a>`);
			d.fields_dict.view_html.$wrapper.html(o.slots ? `<div style="display:flex;align-items:center;gap:10px;margin-top:4px">
				<a class="btn btn-sm btn-default" href="${schedule_url(round)}">${__("View uploaded slots")}</a>
				<span class="small text-muted">${__("Each slot with its date, time and Zoom details, and the candidates in it")}</span></div>` : "");
			const n = picked.length ? (o.selected_waiting || 0) : (o.waiting || 0);
			d.fields_dict.scope_html.$wrapper.html(picked.length
				? `<div class="cso-scope">${__("{0} candidates selected on the list: {1} of them are waiting for a slot and will be assigned. The others are left as they are.", [picked.length, n])}
					<br><span class="text-muted">${__("To schedule everyone waiting in the round, close this, untick the rows and open it again.")}</span></div>`
				: `<div class="text-muted small">${__("No rows selected: all {0} candidates waiting in this round are assigned, best rank first. Tick rows on the list to assign only those.", [o.waiting || 0])}</div>`);
			d.get_primary_btn().prop("disabled", !(n && o.usable))
				.text(n ? (picked.length ? __("Assign & Email {0} selected", [n]) : __("Assign & Email all {0}", [n])) : __("Assign & Email"));
		});
	};

	const upload = () => {
		const file_url = d.get_value("file_url");
		const round = d.get_value("admission_round");
		if (!file_url) return;
		if (!round) {
			frappe.msgprint(__("Choose the round first."));
			return;
		}
		Promise.resolve(frappe.call({ method: `${CLAT_SLOTS}.import_slot_sheet`, type: "POST", freeze: true,
			freeze_message: __("Checking the sheet..."), args: { round_name: round, file_url } }))
			.then((r) => {
				const m = r.message || {};
				frappe.show_alert({ indicator: "green", message:
					__("Slots added: {0}, updated: {1}, rows without a link skipped: {2}.", [m.added || 0, m.updated || 0, m.skipped || 0]) }, 8);
				load();
			})
			.catch(() => { /* the row errors are shown by frappe.call */ })
			.finally(() => d.set_value("file_url", ""));
	};

	d.show();
	load();
}

// Interview verifier teams of all rounds (each candidate is still checked against their own round's team)
let CLAT_VERIFIERS = [];
frappe.xcall("slcm.admission.clat.get_verifier_teams", {}, "GET")
	.then((t) => {
		const seen = new Set();
		CLAT_VERIFIERS = (t.interview || []).filter((o) => !seen.has(o.value) && seen.add(o.value))
			.map((o) => ({ value: o.value, label: frappe.utils.escape_html(o.label), description: "", text: o.label }));
	})
	.catch(() => { /* no access: the field stays a plain user search */ });

function schedule_fields() {
	// dropdowns: the next 30 days, and 15-minute steps from 7 am to 9 pm
	const today = frappe.datetime.get_today();
	const dates = [{ value: "", label: "" }];
	for (let i = 0; i < 30; i++) {
		const d = frappe.datetime.add_days(today, i);
		dates.push({ value: d, label: frappe.datetime.str_to_obj(d).toLocaleDateString("en-IN", { weekday: "short", day: "2-digit", month: "short", year: "numeric" }) });
	}
	const times = [{ value: "", label: "" }];
	for (let m = 7 * 60; m <= 21 * 60; m += 15) {
		const hh = Math.floor(m / 60), mm = m % 60;
		times.push({ value: `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`, label: `${hh % 12 || 12}:${String(mm).padStart(2, "0")} ${hh < 12 ? "am" : "pm"}` });
	}
	return [
		{ fieldtype: "HTML", options: `<p class="text-muted small">${__("Every selected candidate gets this slot and the interview mail with the meeting details. Create the meeting in Zoom first and paste its link. To spread candidates over several slots by rank, use the round's Assign Interview Slots instead.")}</p>` },
		{ fieldname: "interview_date", fieldtype: "Select", label: __("Date"), reqd: 1, options: dates },
		{ fieldname: "interview_start_time", fieldtype: "Select", label: __("Start time"), reqd: 1, options: times },
		{ fieldname: "interview_end_time", fieldtype: "Select", label: __("End time"), reqd: 1, options: times },
		{ fieldname: "verifier", fieldtype: "MultiSelectList", label: __("Verifiers"),
			description: __("From the round's Interview Verifiers team; the first one is the lead."),
			get_data: (txt) => {
				const q = (txt || "").toLowerCase();
				return CLAT_VERIFIERS.filter((o) => !q || o.text.toLowerCase().includes(q));
			} },
		{ fieldname: "cb", fieldtype: "Column Break" },
		{ fieldname: "meeting_link", fieldtype: "Small Text", label: __("Meeting link (paste from Zoom)"), reqd: 1,
			description: __("Starts with https://") },
		{ fieldname: "meeting_id", fieldtype: "Data", label: __("Meeting ID") },
		{ fieldname: "meeting_passcode", fieldtype: "Data", label: __("Passcode") },
		{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the interview mail"), default: 1, hidden: 1 },
	];
}

function documents_fields() {
	return [
		{ fieldtype: "HTML", options: `<p class="text-muted small">${__("Leave the text empty to use, for each candidate, the documents returned for correction (with their remarks) and the mandatory documents not uploaded yet.")}</p>` },
		{ fieldname: "deficiency_details", fieldtype: "Small Text", label: __("What the candidates must fix (optional, same for all)") },
		{ fieldname: "correction_deadline", fieldtype: "Datetime", label: __("Correction deadline"),
			description: __("Empty = each round's online verification closing time.") },
		{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the correction mail"), default: 1 },
	];
}

function accept_fields() {
	return [
		{ fieldtype: "HTML", options: `<p class="text-muted small">${__("For <b>Provisionally Verified</b> candidates whose Confirmation Fee you have checked on the CLAT Consortium portal. They become <b>Provisionally Accepted</b> and the Consortium fee is recorded as paid. Candidates at another stage are skipped with a reason.")}</p>` },
		{ fieldname: "paid_on", fieldtype: "Date", label: __("Consortium fee paid on"), default: frappe.datetime.get_today() },
	];
}

function confirmation_fields() {
	return [
		{ fieldtype: "HTML", options: `<p class="text-muted small">${__("For candidates who have paid the Confirmation Fee on the CLAT Consortium portal.")}</p>` },
		{ fieldname: "paid_on", fieldtype: "Date", label: __("Paid On"), default: frappe.datetime.get_today() },
	];
}

function mail_fields() {
	return [
		{ fieldname: "mail_type", fieldtype: "Select", label: __("Mail"), reqd: 1,
			options: CLAT_MAIL_TYPES.map(([value, label]) => ({ value, label })) },
	];
}

function close_fields() {
	return [
		{ fieldname: "outcome", fieldtype: "Select", label: __("Outcome"), reqd: 1,
			options: [
				{ value: "Withdrawn", label: __("Withdrawn (exited / floated away)") },
				{ value: "Cancelled", label: __("Cancelled (fee default, discrepancy, ...)") },
				{ value: "Rejected", label: __("Rejected (documents not in order)") },
			] },
		{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
		{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the cancellation mail") },
	];
}
