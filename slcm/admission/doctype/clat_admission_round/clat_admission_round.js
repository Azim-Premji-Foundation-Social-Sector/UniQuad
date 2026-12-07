// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const CLAT_STAGES = [
	"Allotted", "Form Sent", "Form Submitted", "Interview Scheduled", "Documents Deficient",
	"Provisionally Accepted", "Fee Pending", "Fee Paid", "Admission Confirmed", "Enrolled",
	"Withdrawn", "Cancelled", "Rejected",
];

frappe.ui.form.on("CLAT Admission Round", {
	refresh(frm) {
		// look: coloured tabs with icons and NLS maroon buttons (slcm/public/js/clat_form_theme.js)
		frappe.require("/assets/slcm/js/clat_form_theme.js", () =>
			clat_form_theme(frm, "round", {
				__details: ["file-text", "#920C24"],
				schedule_tab: ["calendar-days", "#920C24"],
				fees_tab: ["indian-rupee", "#920C24"],
				slots_tab: ["video", "#920C24"],
			})
		);
		if (frm.is_new()) return;
		render_summary(frm);
		render_interview_schedule(frm);

		frm.add_custom_button(__("Import Allotment List"), () => import_dialog(frm));
		frm.add_custom_button(__("Candidates"), () =>
			frappe.set_route("List", "CLAT Admission Candidate", { admission_round: frm.doc.name }));
		frm.add_custom_button(__("Download Master Sheet"), () => {
			const url = `/api/method/run_doc_method?${new URLSearchParams({
				dt: frm.doctype, dn: frm.doc.name, method: "download_master_sheet",
			})}`;
			window.open(url);
		});
	},

	list_published_on(frm) {
		if (frm.doc.list_published_on && !frm.doc.certificate_reference_date) {
			frm.set_value("certificate_reference_date", frm.doc.list_published_on.slice(0, 10));
		}
	},

});

// "Fill Dates from D": the intervals of the 2026 notification (process flow, date convention table)
frappe.ui.form.on("CLAT Admission Round", {
	refresh(frm) {
		frm.add_custom_button(__("Fill Dates from D"), () => {
			if (!frm.doc.list_published_on) return frappe.msgprint(__("Set D (list published on) first."));
			const d = frm.doc.list_published_on.slice(0, 10);
			const add = (n) => frappe.datetime.add_days(d, n);
			const values = {
				form_deadline: `${add(1)} 14:00:00`,
				certificate_reference_date: d,
				verification_from: add(1),
				verification_to: add(3),
				verification_closes_on: `${add(8)} 13:00:00`,
				confirmation_fee_deadline: `${add(8)} 13:00:00`,
				fee_opens_on: add(9),
			};
			const empty_only = Object.fromEntries(Object.entries(values).filter(([k]) => !frm.doc[k]));
			const target = Object.keys(empty_only).length ? empty_only : values;
			frm.set_value(target).then(() =>
				frappe.show_alert({ message: __("Dates filled. Check them against the Consortium calendar and Save."), indicator: "blue" }));
		}, __("Schedule"));
	},
});

frappe.ui.form.on("CLAT Round Fee", {
	admission_fee: calc_fee_row, tuition_fee: calc_fee_row, housing_fee: calc_fee_row,
	refundable_deposit: calc_fee_row, counselling_registration_fee: calc_fee_row, confirmation_fee: calc_fee_row,
});

function calc_fee_row(frm, cdt, cdn) {
	const r = locals[cdt][cdn];
	const total = flt(r.admission_fee) + flt(r.tuition_fee) + flt(r.housing_fee) + flt(r.refundable_deposit);
	frappe.model.set_value(cdt, cdn, "total_fee", total);
	frappe.model.set_value(cdt, cdn, "net_payable", Math.max(total - flt(r.counselling_registration_fee) - flt(r.confirmation_fee), 0));
}

const STEP_CONFIRM = {
	send_form: __("Send the admission form mail to every Allotted candidate?"),
	send_fee_link: __("Send the fee payment link to every Provisionally Accepted candidate?"),
	send_reporting_mail: __("Send the reporting day mail to every candidate who has paid and has not had it yet?"),
	create_student: __("Create Student Master records for every Admission Confirmed candidate?"),
};

// The Details tab's control panel: setup gaps, next steps (each with its action), pipeline, dates, fees.
function render_summary(frm) {
	const $w = frm.get_field("summary_html").$wrapper;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	$w.html(`<p class="text-muted small">${__("Loading...")}</p>`);
	frm.call("get_summary").then((r) => {
		const s = r.message || { by_status: {}, total: 0, steps: [], dates: [] };
		const setup = [];
		if (!frm.doc.notification) setup.push(__("Attach the Admission Notification PDF (it goes with the form mail)."));
		if (!s.fee_rows) setup.push(__("Fill the Fee Table: fee links need it."));
		if (!s.slots.count) setup.push(__("Add Interview Slots before assigning interviews."));
		if (frm.doc.status !== "Active") setup.push(__("Set Status to Active: the daily reminders and fee checks run only for Active rounds."));

		const steps = (s.steps || []).map((st, i) => `
			<div class="clat-step ${st.count ? "has" : ""}">
				<div class="clat-step-top"><span class="clat-step-no">${i + 1}</span>
					<span class="clat-step-n">${cint(st.count)}</span></div>
				<div class="clat-step-title">${esc(st.title)}</div>
				<div class="clat-step-hint">${esc(st.hint)}</div>
				<div class="clat-step-actions">
					${st.count
						? `${st.button ? `<button class="btn btn-xs btn-primary" data-act="${esc(st.key)}">${esc(st.button)}</button>` : ""}
							<button class="btn btn-xs btn-default" data-view="${i}">${__("View")}</button>`
						: `<span class="clat-step-empty">${st.button ? __("Nothing waiting · {0} appears here when candidates reach this step", [esc(st.button)]) : __("Nothing waiting")}</span>`}
				</div>
			</div>`).join("");

		const chips = CLAT_STAGES.filter((st) => s.by_status[st]).map((st) =>
			`<button class="clat-chip" data-status="${esc(st)}"><b>${cint(s.by_status[st])}</b> ${esc(__(st))}</button>`).join("");

		const now = frappe.datetime.now_datetime();
		const dates = (s.dates || []).map((d) => {
			const days = frappe.datetime.get_day_diff(String(d.value).slice(0, 10), frappe.datetime.get_today());
			const passed = d.is_datetime ? d.value < now : days < 0;
			const rel = passed ? __("passed") : days === 0 ? __("today") : days === 1 ? __("tomorrow") : __("in {0} days", [days]);
			const shown = d.is_datetime ? frappe.datetime.str_to_user(d.value) : frappe.datetime.str_to_user(d.value);
			return `<tr class="${passed ? "past" : days <= 2 ? "soon" : ""}"><td>${esc(d.label)}</td><td>${esc(shown)}</td>
				<td class="rel">${esc(rel)}</td></tr>`;
		}).join("");

		$w.html(`
			<style>
				.clat-panel{display:flex;flex-direction:column;gap:18px}
				.clat-panel h5{font-size:13px;font-weight:600;margin:0 0 8px;color:var(--text-color)}
				.clat-setup{border:1px solid color-mix(in srgb,#920C24 35%,transparent);background:color-mix(in srgb,#920C24 6%,var(--card-bg));border-radius:8px;padding:10px 14px}
				.clat-setup b{color:#920C24}
				.clat-setup ul{margin:4px 0 0;padding-left:18px}
				.clat-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
				.clat-kpi{border:1px solid var(--border-color);border-radius:10px;padding:10px 12px}
				.clat-kpi span{display:block;font-size:12px;color:var(--text-muted)}
				.clat-kpi b{font-size:20px;font-variant-numeric:tabular-nums}
				.clat-kpi small{color:var(--text-muted)}
				.clat-steps{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:10px}
				.clat-step{border:1px solid var(--border-color);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:4px;opacity:.65}
				.clat-step.has{opacity:1;border-color:#920C24;box-shadow:inset 3px 0 0 #920C24}
				.clat-step-top{display:flex;justify-content:space-between;align-items:center}
				.clat-step-no{font-size:11px;color:var(--text-muted);border:1px solid var(--border-color);border-radius:10px;padding:0 7px}
				.clat-step-n{font-size:22px;font-weight:700;font-variant-numeric:tabular-nums}
				.clat-step-title{font-weight:600}
				.clat-step-hint{font-size:12px;color:var(--text-muted);min-height:32px}
				.clat-step-actions{display:flex;gap:6px;flex-wrap:wrap;margin-top:4px}
				.clat-step-empty{font-size:11.5px;color:var(--text-muted);font-style:italic}
				.clat-chips{display:flex;flex-wrap:wrap;gap:8px}
				.clat-chip{font:inherit;padding:5px 10px;border:1px solid var(--border-color);border-radius:8px;background:none;color:var(--text-color)}
				.clat-chip:hover{background:var(--fg-hover-color)}
				.clat-cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px}
				.clat-dates{width:100%;border-collapse:collapse;font-size:12.5px}
				.clat-dates td{padding:6px 8px;border-bottom:1px solid var(--border-color)}
				.clat-dates td.rel{text-align:right;color:var(--text-muted);white-space:nowrap}
				.clat-dates tr.past td{color:var(--text-muted)}
				.clat-dates tr.soon td.rel{color:#920C24;font-weight:600}
				@media (max-width:900px){.clat-cols{grid-template-columns:1fr}}
			</style>
			<div class="clat-panel">
				${setup.length ? `<div class="clat-setup"><b>${__("Before you start")}</b><ul>${setup.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
				<div class="clat-kpis">
					<div class="clat-kpi"><span>${__("Candidates")}</span><b>${cint(s.total)}</b></div>
					<div class="clat-kpi"><span>${__("University Fee paid")}</span><b>${cint(s.fee_paid_count)}</b>
						<small>${esc(format_currency(s.fee_paid_amount || 0, "INR"))}</small></div>
					<div class="clat-kpi"><span>${__("Fee pending")}</span><b>${cint(s.fee_due_count)}</b>
						<small>${esc(format_currency(s.fee_due_amount || 0, "INR"))} ${__("due")}</small></div>
					<div class="clat-kpi"><span>${__("Fee overdue")}</span><b>${cint(s.fee_overdue_count)}</b></div>
					<div class="clat-kpi"><span>${__("Interview capacity")}</span><b>${cint(s.slots.capacity)}</b>
						<small>${__("{0} slots", [cint(s.slots.count)])}</small></div>
				</div>
				<div><h5>${__("Next steps")}</h5>
					${s.total ? `<div class="clat-steps">${steps}</div>`
						: `<p class="text-muted">${__("No candidates yet.")} <button class="btn btn-xs btn-primary" data-import="1">${__("Import Allotment List")}</button></p>`}</div>
				<div class="clat-cols">
					<div><h5>${__("Candidates by status")}</h5><div class="clat-chips">${chips || `<span class="text-muted">—</span>`}</div></div>
					<div><h5>${__("Key dates")}</h5>${dates ? `<table class="clat-dates">${dates}</table>`
						: `<p class="text-muted">${__("Set the dates on the Schedule tab (Schedule → Fill Dates from D).")}</p>`}</div>
				</div>
			</div>`);

		$w.off("click.clat");
		$w.on("click.clat", "[data-act]", (e) => {
			const key = e.currentTarget.dataset.act;
			if (frm.is_dirty()) return frappe.msgprint(__("Save the round first."));
			if (key === "assign_slots") return slots_dialog(frm);
			stage_action(frm, key, STEP_CONFIRM[key]);
		});
		$w.on("click.clat", "[data-view]", (e) => {
			const st = s.steps[+e.currentTarget.dataset.view];
			frappe.route_options = st.filters;
			frappe.set_route("List", "CLAT Admission Candidate");
		});
		$w.on("click.clat", "[data-status]", (e) =>
			frappe.set_route("List", "CLAT Admission Candidate", { admission_round: frm.doc.name, status: e.currentTarget.dataset.status }));
		$w.on("click.clat", "[data-import]", () => import_dialog(frm));
	});
}

function stage_action(frm, action, question) {
	frappe.confirm(question, () => {
		frm.call({ method: "run_stage_action", doc: frm.doc, args: { action }, freeze: true }).then((r) => {
			const m = r.message || {};
			if (m.queued) {
				frappe.msgprint(__("Running in the background for {0} candidates. You will get a notification when it is done.", [m.count]));
			} else if (m.message) {
				frappe.msgprint(m.message);
			} else {
				const rows = (m.failed || []).map((f) =>
					`<li><b>${frappe.utils.escape_html(f.name)}</b>: ${frappe.utils.escape_html(f.error)}</li>`).join("");
				frappe.msgprint({ title: __("Done"), indicator: rows ? "orange" : "green",
					message: __("Done for {0}.", [m.done || 0]) + (rows ? `<br>${__("Not done")}:<ul>${rows}</ul>` : "") });
			}
			frm.reload_doc();
		});
	});
}

function import_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Import Allotment List"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
				"CSV or Excel with the Consortium columns: Admit Card Number, Application No, Name, Gender, Mobile Number, Alternate Number, Email Id, Counselling Fee Paid, Rank, Category, Alloted Category, Horizontal Category, candidate Status, Confirmation Fee. Candidates are matched on Admit Card Number; re-importing updates them.")}</p>
				<p><a href="/api/method/slcm.admission.clat.importer.download_allotment_template" target="_blank" rel="noopener">
					${frappe.utils.icon("download", "sm")} ${__("Download sample sheet")}</a>
				<span class="text-muted small">${__("(the columns to use, with 3 example rows; delete them before importing)")}</span></p>` },
			{ fieldname: "file_url", fieldtype: "Attach", label: __("File"), reqd: 1 },
			{ fieldname: "update_existing", fieldtype: "Check", label: __("Update candidates already in this round"), default: 1 },
		],
		primary_action_label: __("Import"),
		primary_action(v) {
			d.hide();
			frm.call({ method: "import_allotment", doc: frm.doc, args: { file_url: v.file_url, update_existing: v.update_existing ? 1 : 0 },
				freeze: true, freeze_message: __("Importing...") }).then((r) => {
				const m = r.message || {};
				if (m.queued) {
					frappe.msgprint(__("{0} rows are importing in the background. You will get a notification when it is done.", [m.rows]));
					return;
				}
				const errs = (m.errors || []).map((e) => `<li>${__("Row")} ${cint(e.row)}: ${frappe.utils.escape_html(e.error)}</li>`).join("");
				frappe.msgprint({ title: __("Import finished"), indicator: errs ? "orange" : "green",
					message: __("Created {0}, updated {1}, skipped {2}.", [m.created || 0, m.updated || 0, m.skipped || 0]) +
						(errs ? `<br>${__("Errors")}:<ul>${errs}</ul>` : "") });
				frm.reload_doc();
			});
		},
	});
	d.show();
}

function slots_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Assign Interview Slots"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
				"Candidates without an interview are placed into the upcoming slots on the Interview Slots tab in rank order, up to each slot's capacity. Each candidate gets the slot's Teams link, Meeting ID and Passcode, so slots without a Teams link, and slots already past, are skipped.")}</p>` },
			{ fieldname: "include_not_submitted", fieldtype: "Check", label: __("Include candidates who have not submitted the form yet") },
			{ fieldname: "reslot_missed", fieldtype: "Check", default: 1,
				label: __("Also give a new slot to candidates whose interview date passed without a result") },
			{ fieldname: "send_mail", fieldtype: "Check", label: __("Send the interview mail"), default: 1 },
		],
		primary_action_label: __("Assign"),
		primary_action(v) {
			d.hide();
			frm.call({ method: "assign_interview_slots", doc: frm.doc,
				args: { send_mail: v.send_mail ? 1 : 0, include_not_submitted: v.include_not_submitted ? 1 : 0,
					reslot_missed: v.reslot_missed ? 1 : 0 },
				freeze: true, freeze_message: __("Assigning...") }).then((r) => {
				const m = r.message || {};
				const errs = (m.failed || []).map((f) => `<li>${frappe.utils.escape_html(f.name)}: ${frappe.utils.escape_html(f.error)}</li>`).join("");
				frappe.msgprint({ title: __("Interview slots"), indicator: (m.unassigned || errs) ? "orange" : "green",
					message: __("Assigned {0}. Waiting for a slot: {1}.", [m.assigned || 0, m.unassigned || 0]) +
						(m.unassigned ? `<br>${__("Add more slots or capacity and run again.")}` : "") +
						(errs ? `<ul>${errs}</ul>` : "") +
						((m.skipped_slots || []).length ? `<br><b>${__("Slots skipped")}:</b><ul>${m.skipped_slots
							.map((x) => `<li>${frappe.utils.escape_html(x)}</li>`).join("")}</ul>` : "") });
				frm.reload_doc();
			});
		},
	});
	d.show();
}

// Interview Slots tab: candidates per slot in rank order, and who is waiting for a slot (rank order).
function render_interview_schedule(frm) {
	const field = frm.get_field("slots_schedule_html");
	if (!field) return;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	frm.call("get_interview_schedule").then((r) => {
		const m = r.message || { scheduled: [], waiting: [] };
		const slotInfo = {};
		(frm.doc.interview_slots || []).forEach((sl) => {
			const label = `${(sl.from_time || "").slice(0, 5)} - ${(sl.to_time || "").slice(0, 5)}`;
			slotInfo[`${sl.slot_date}|${label}`] = sl;
		});
		const groups = {};
		m.scheduled.forEach((c) => { (groups[`${c.interview_date}|${c.interview_time}`] ||= []).push(c); });
		const row = (c, i) => `<tr>
			<td class="num">${i + 1}</td><td class="num"><b>${esc(c.clat_rank || "—")}</b></td>
			<td><a href="/desk/clat-admission-candidate/${encodeURIComponent(c.name)}">${esc(c.candidate_name)}</a></td>
			<td>${esc(c.admit_card_number)}</td><td>${esc(__(c.interview_status || c.status))}</td><td>${esc(c.verifier || "—")}</td></tr>`;
		const head = `<tr><th class="num">#</th><th class="num">${__("Rank")}</th><th>${__("Candidate")}</th>
			<th>${__("Admit Card")}</th><th>${__("Interview")}</th><th>${__("Verifier")}</th></tr>`;
		const now = frappe.datetime.now_datetime();
		const blocks = Object.entries(groups).map(([key, list]) => {
			const [date, time] = key.split("|");
			const sl = slotInfo[key];
			const past = `${date} ${time.slice(0, 5)}:00` < now;
			const notes = [
				sl ? `${list.length}/${sl.capacity}` : __("not one of the round's slots"),
				sl && !sl.meeting_link ? `<span class="clat-sch-warn">${__("no Teams link")}</span>` : "",
				past ? `<span class="clat-sch-warn">${__("date passed")}</span>` : "",
			].filter(Boolean).join(" · ");
			return `<div class="clat-sch-slot"><div class="clat-sch-title"><b>${esc(frappe.datetime.str_to_user(date))} · ${esc(time)}</b>
				<span class="text-muted small">${notes}</span></div>
				<table class="clat-sch-table">${head}${list.map(row).join("")}</table></div>`;
		}).join("");
		const waiting = m.waiting.length
			? `<div class="clat-sch-slot"><div class="clat-sch-title"><b>${__("Waiting for a slot")} (${m.waiting.length})</b>
				<span class="text-muted small">${__("next in line, by rank")}</span></div>
				<table class="clat-sch-table">${head}${m.waiting.map(row).join("")}</table></div>` : "";
		field.$wrapper.html(`
			<style>
				.clat-sch{margin-top:16px}
				.clat-sch h5{font-size:13px;font-weight:600;margin:0 0 8px}
				.clat-sch-slot{border:1px solid var(--border-color);border-radius:10px;margin-bottom:12px;overflow:auto}
				.clat-sch-title{display:flex;justify-content:space-between;gap:10px;padding:8px 12px;background:color-mix(in srgb,#920C24 6%,transparent);border-bottom:1px solid var(--border-color)}
				.clat-sch-table{width:100%;border-collapse:collapse;font-size:12.5px}
				.clat-sch-table th{text-align:left;color:var(--text-muted);font-weight:600;padding:6px 12px;border-bottom:1px solid var(--border-color)}
				.clat-sch-table td{padding:6px 12px;border-bottom:1px solid var(--border-color)}
				.clat-sch-table tr:last-child td{border-bottom:0}
				.clat-sch-table .num{text-align:right;width:56px;font-variant-numeric:tabular-nums}
				.clat-sch-warn{color:#920C24;font-weight:600}
			</style>
			<div class="clat-sch"><h5>${__("Interview schedule")} <span class="text-muted small">${__("candidates in each slot, in rank order")}</span></h5>
				${blocks || `<p class="text-muted">${__("No interviews scheduled yet. Use Assign Interview Slots on the Details tab.")}</p>`}
				${waiting}</div>`);
	});
}
