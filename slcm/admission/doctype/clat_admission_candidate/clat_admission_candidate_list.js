// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const CLAT_LIST_COLORS = {
	"Allotted": "gray", "Form Sent": "blue", "Form Submitted": "cyan", "Interview Scheduled": "purple",
	"Returned for Correction": "orange", "Provisionally Accepted": "light-blue", "Fee Pending": "yellow",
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
			{ action: "schedule_interview", label: __("Schedule Interview (same slot)…"), dialog: schedule_fields },
			{ action: "send_interview_mail", label: __("Resend Interview Mail") },
			{ action: "request_documents", label: __("Return for Correction (mail)…"), dialog: documents_fields },
			{ action: "mark_confirmation_fee", label: __("Mark Consortium Confirmation Fee Paid…"), dialog: confirmation_fields },
			{ action: "send_fee_link", label: __("Send Fee Payment Link") },
			{ action: "close", label: __("Withdraw / Cancel…"), dialog: close_fields },
			{ action: "send_reporting_mail", label: __("Send Reporting Day Mail") },
			{ action: "create_student", label: __("Create Student") },
			{ action: "resend_mail", label: __("Resend a Mail…"), dialog: mail_fields },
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
				description: __("From the verifier teams in CLAT Admission Settings; the first one is the lead."),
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

// BA LLB + LLM verifier teams (each candidate is still checked against their own programme's team)
let CLAT_VERIFIERS = [];
frappe.xcall("slcm.admission.clat.get_verifier_teams", {}, "GET")
	.then((t) => {
		const seen = new Set();
		CLAT_VERIFIERS = [...(t.UG || []), ...(t.PG || [])].filter((o) => !seen.has(o.value) && seen.add(o.value))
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
			description: __("From the verifier teams in CLAT Admission Settings; the first one is the lead."),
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
