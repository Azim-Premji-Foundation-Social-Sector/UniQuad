// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

const CLAT_STAGES = [
	"Allotted", "Form Sent", "Form Submitted", "Interview Scheduled", "Returned for Correction",
	"Provisionally Verified", "Provisionally Accepted", "Fee Pending", "Fee Paid", "Admission Confirmed", "Enrolled",
	"Withdrawn", "Cancelled", "Rejected",
];

frappe.ui.form.on("CLAT Admission Round", {
	// the slot dates follow the online verification window
	verification_from: (frm) => slot_dropdowns(frm),
	verification_to: (frm) => slot_dropdowns(frm),
	refresh(frm) {
		// look: coloured tabs with icons and NLS maroon buttons (slcm/public/js/clat_form_theme.js)
		frappe.require("/assets/slcm/js/clat_form_theme.js", () =>
			clat_form_theme(frm, "round", {
				__details: ["file-text", "#920C24"],
				schedule_tab: ["calendar-days", "#920C24"],
				fees_tab: ["indian-rupee", "#920C24"],
				slots_tab: ["video", "#920C24"],
				verifiers_tab: ["users", "#920C24"],
				reporting_tab: ["school", "#920C24"],
			})
		);
		slot_dropdowns(frm);
		// slot verifiers: only the verifier team of this round's programme (CLAT Admission Settings)
		frappe.xcall("slcm.admission.clat.get_verifier_teams", {}, "GET").then((teams) => {
			const team = (teams[frm.doc.programme_level === "PG" ? "PG" : "UG"] || []).map((o) => o.value);
			frm.set_query("verifier", "interview_slots", () => team.length ? { filters: { name: ["in", team] } } : {});
		});
		if (frm.is_new()) return;
		render_summary(frm);
		render_slot_tools(frm);
		render_interview_schedule(frm);
		render_reporting_day(frm);
		render_verifier_board(frm);

		frm.add_custom_button(__("Import Allotment List"), () => import_dialog(frm));
		frm.add_custom_button(__("Candidates"), () =>
			frappe.set_route("List", "CLAT Admission Candidate", { admission_round: frm.doc.name }));
		if ((frm.doc.interview_slots || []).length)
			frm.add_custom_button(__("Interview Schedule"), () =>
				frappe.set_route("query-report", "CLAT Interview Schedule", { admission_round: frm.doc.name }));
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
	await_form: __("Send the form reminder to every candidate who has not submitted the admission form yet?"),
	send_fee_link: __("Send the fee payment link to every Provisionally Accepted candidate?"),
	send_reporting_mail: __("Send the reporting day mail to every candidate who has paid and has not had it yet?"),
	create_student: __("Create Student Master records for every Admission Confirmed candidate?"),
};

// The Details tab's control panel: setup checklist, figures, status mix, next steps by phase, key dates.
const CLAT_PHASES = [
	[__("Admission form"), ["send_form", "await_form"]],
	[__("Online verification"), ["assign_slots", "verify", "deficient"]],
	[__("University Fee"), ["check_consortium", "send_fee_link", "await_fee"]],
	[__("Reporting & enrolment"), ["send_reporting_mail", "report", "create_student"]],
];
// steps that wait on the candidate rather than the office
const CLAT_CANDIDATE_STEPS = new Set(["await_form", "deficient", "await_fee"]);
const CLAT_STATUS_COLORS = {
	"Allotted": "#94a3b8", "Form Sent": "#64748b", "Form Submitted": "#2b4f7e", "Interview Scheduled": "#6d3b8c",
	"Returned for Correction": "#b7651b", "Provisionally Verified": "#3b7a8c", "Provisionally Accepted": "#0f6b63", "Fee Pending": "#8a5a00", "Fee Paid": "#4f7a28",
	"Admission Confirmed": "#2f7d4f", "Enrolled": "#1f5f3a", "Withdrawn": "#b42318", "Cancelled": "#9f1d14", "Rejected": "#7a1410",
};

function render_summary(frm) {
	const $w = frm.get_field("summary_html").$wrapper;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const money = (v) => format_currency(v || 0, "INR", 0);
	$w.html(`<div class="text-muted small" style="padding:12px 0">${__("Loading...")}</div>`);
	frm.call("get_summary").then((r) => {
		const s = r.message || { by_status: {}, total: 0, steps: [], dates: [], slots: {} };
		const slots = s.slots || {};

		// ── setup checklist ──
		const setup = [
			[!!frm.doc.notification, __("Admission Notification attached"), __("It goes with the form mail."), "notification"],
			[!!s.fee_rows, __("Fee Table filled"), __("Fee links need it."), "fees"],
			[!!slots.count, __("Interview slots added"), __("Needed before assigning interviews."), "interview_slots"],
			[frm.doc.status === "Active", __("Round is Active"), __("Daily reminders and fee checks run only for Active rounds."), "status"],
		];
		const done = setup.filter((x) => x[0]).length;
		const setup_html = done === setup.length ? "" : `
			<div class="crs-card crs-setup">
				<div class="crs-setup-head">
					<div><div class="crs-title">${__("Round setup")}</div>
						<div class="crs-sub">${__("{0} of {1} complete · finish these before sending mails", [done, setup.length])}</div></div>
					<div class="crs-meter" aria-hidden="true"><i style="width:${(100 * done) / setup.length}%"></i></div>
				</div>
				<ul class="crs-checklist">${setup.map(([ok, label, hint, field]) => `
					<li class="${ok ? "is-ok" : ""}">
						<span class="crs-tick">${ok ? "✓" : ""}</span>
						<span class="crs-check-l">${esc(label)}${ok ? "" : `<small>${esc(hint)}</small>`}</span>
						${ok ? "" : `<button class="btn btn-xs btn-default" data-goto="${field}">${__("Set up")}</button>`}
					</li>`).join("")}</ul>
			</div>`;

		// ── figures ──
		const fig = (label, value, sub = "", tone = "") =>
			`<div class="crs-fig ${tone}"><span>${esc(label)}</span><b>${esc(value)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</div>`;
		const figs = `<div class="crs-card crs-figs">
			${fig(__("Candidates"), format_number(s.total || 0, null, 0), __("allotted in this round"))}
			${fig(__("Fee collected"), money(s.fee_paid_amount), __("{0} paid", [cint(s.fee_paid_count)]))}
			${fig(__("Fee due"), money(s.fee_due_amount), __("{0} pending", [cint(s.fee_due_count)]))}
			${fig(__("Fee overdue"), cint(s.fee_overdue_count), __("past the deadline"), s.fee_overdue_count ? "is-bad" : "")}
			${fig(__("Interview capacity"), cint(slots.capacity), __("{0} slots", [cint(slots.count)]))}
		</div>`;

		// ── status mix ──
		const statuses = CLAT_STAGES.filter((st) => s.by_status[st]);
		const mix = s.total ? `<div class="crs-card">
			<div class="crs-card-head"><div class="crs-title">${__("Where candidates are")}</div>
				<div class="crs-sub">${__("Click a status for its list")}</div></div>
			<div class="crs-mix">${statuses.map((st) =>
				`<i style="width:${(100 * s.by_status[st]) / s.total}%;background:${CLAT_STATUS_COLORS[st]}" title="${esc(__(st))}: ${cint(s.by_status[st])}"></i>`).join("")}</div>
			<div class="crs-legend">${statuses.map((st) => `
				<button class="crs-leg" data-status="${esc(st)}"><span class="crs-dot" style="background:${CLAT_STATUS_COLORS[st]}"></span>
					${esc(__(st))}<b>${cint(s.by_status[st])}</b></button>`).join("")}</div>
		</div>` : "";

		// ── next steps, by phase ──
		const by_key = {};
		(s.steps || []).forEach((st, i) => { by_key[st.key] = { ...st, i }; });
		let no = 0;
		const phases = CLAT_PHASES.map(([phase, keys]) => {
			const rows = keys.filter((k) => by_key[k]).map((k) => {
				const st = by_key[k];
				no += 1;
				const n = cint(st.count);
				const who = CLAT_CANDIDATE_STEPS.has(k) ? "candidate" : "office";
				return `<div class="crs-step ${n ? `is-live is-${who}` : "is-clear"}">
					<span class="crs-no">${n ? no : "✓"}</span>
					<div class="crs-step-text">
						<div class="crs-step-title">${esc(st.title)}
							<span class="crs-owner">${who === "office" ? __("Office") : __("Candidate")}</span></div>
						<div class="crs-step-hint">${esc(st.hint)}</div>
					</div>
					<span class="crs-count">${n}</span>
					<div class="crs-step-actions">${n ? `
						${st.button ? `<button class="btn btn-xs btn-primary" data-act="${esc(st.key)}">${esc(st.button)}</button>` : ""}
						<button class="btn btn-xs btn-default" data-view="${st.i}">${__("View")}</button>` : ""}</div>
				</div>`;
			}).join("");
			const open = keys.reduce((a, k) => a + cint((by_key[k] || {}).count), 0);
			return `<div class="crs-phase">
				<div class="crs-phase-head"><span>${esc(phase)}</span>
					<span class="crs-phase-n">${open ? __("{0} in progress", [open]) : __("Clear")}</span></div>
				${rows}
			</div>`;
		}).join("");
		const office_open = (s.steps || []).filter((st) => st.count && !CLAT_CANDIDATE_STEPS.has(st.key)).length;
		const steps_html = `<div class="crs-card">
			<div class="crs-card-head"><div class="crs-title">${__("Next steps")}</div>
				<div class="crs-sub">${s.total
					? (office_open ? __("{0} steps need the office", [office_open]) : __("Nothing waiting on the office"))
					: ""}</div></div>
			${s.total ? `<div class="crs-phases">${phases}</div>`
				: `<div class="crs-empty"><div>${__("No candidates in this round yet.")}</div>
					<button class="btn btn-sm btn-primary" data-import="1">${__("Import Allotment List")}</button></div>`}
		</div>`;

		// ── key dates ──
		const now = frappe.datetime.now_datetime();
		const today = frappe.datetime.get_today();
		let next_marked = false;
		const dates = (s.dates || []).slice().sort((a, b) => String(a.value).localeCompare(String(b.value))).map((d) => {
			const days = frappe.datetime.get_day_diff(String(d.value).slice(0, 10), today);
			const passed = d.is_datetime ? d.value < now : days < 0;
			const rel = passed ? __("Done") : days === 0 ? __("Today") : days === 1 ? __("Tomorrow") : __("In {0} days", [days]);
			const is_next = !passed && !next_marked;
			if (is_next) next_marked = true;
			const shown = frappe.datetime.str_to_user(d.value).replace(/:\d{2}$/, "");
			return `<li class="${passed ? "is-past" : ""} ${is_next ? "is-next" : ""} ${!passed && days <= 2 ? "is-soon" : ""}">
				<span class="crs-tl-dot"></span>
				<div class="crs-tl-l">${esc(d.label)}${is_next ? `<span class="crs-next">${__("Next")}</span>` : ""}</div>
				<div class="crs-tl-d">${esc(shown)}<small>${esc(rel)}</small></div></li>`;
		}).join("");
		const dates_html = `<div class="crs-card">
			<div class="crs-card-head"><div class="crs-title">${__("Key dates")}</div>
				<div class="crs-sub">${__("From the Schedule tab")}</div></div>
			${dates ? `<ul class="crs-tl">${dates}</ul>`
				: `<div class="crs-empty"><div>${__("No dates set yet.")}</div>
					<button class="btn btn-xs btn-default" data-goto="list_published_on">${__("Open Schedule")}</button></div>`}
		</div>`;

		$w.html(`
			<style>
				.crs{display:flex;flex-direction:column;gap:16px;font-size:13px;color:var(--text-color)}
				.crs-card{background:var(--card-bg);border:1px solid var(--border-color);border-radius:10px;padding:14px 16px;min-width:0}
				.crs-card-head{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin-bottom:12px}
				.crs-title{font-size:14px;font-weight:600;color:var(--heading-color,var(--text-color))}
				.crs-sub{font-size:12px;color:var(--text-muted)}
				.crs-empty{display:flex;flex-direction:column;align-items:flex-start;gap:8px;color:var(--text-muted);padding:4px 0}
				/* setup */
				.crs-setup{border-color:color-mix(in srgb,#920C24 30%,var(--border-color))}
				.crs-setup-head{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:10px}
				.crs-meter{width:160px;height:6px;border-radius:99px;background:var(--gray-200,#e5e7eb);overflow:hidden;flex:none}
				.crs-meter i{display:block;height:100%;background:#920C24;border-radius:99px}
				.crs-checklist{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 24px}
				.crs-checklist li{display:grid;grid-template-columns:20px minmax(0,1fr) auto;gap:10px;align-items:center;padding:8px 0;border-top:1px solid var(--border-color)}
				.crs-tick{width:18px;height:18px;border-radius:50%;border:1.5px solid var(--gray-400,#9ca3af);display:grid;place-items:center;font-size:11px;font-weight:700;color:#fff}
				.crs-checklist li.is-ok .crs-tick{background:#2f7d4f;border-color:#2f7d4f}
				.crs-checklist li.is-ok .crs-check-l{color:var(--text-muted)}
				.crs-check-l{font-weight:500}
				.crs-check-l small{display:block;font-weight:400;color:var(--text-muted);font-size:11.5px}
				/* figures */
				.crs-figs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));padding:0}
				.crs-fig{display:flex;flex-direction:column;gap:2px;padding:14px 18px;min-width:0}
				.crs-fig + .crs-fig{border-left:1px solid var(--border-color)}
				.crs-fig span{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:var(--text-muted)}
				.crs-fig b{font-size:22px;font-weight:700;line-height:1.25;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
				.crs-fig small{font-size:12px;color:var(--text-muted)}
				.crs-fig.is-bad b{color:#b42318}
				/* status mix */
				.crs-mix{display:flex;height:10px;border-radius:99px;overflow:hidden;background:var(--gray-100,#f3f4f6);gap:2px}
				.crs-mix i{display:block;height:100%;min-width:4px}
				.crs-legend{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:12px}
				.crs-leg{display:inline-flex;align-items:center;gap:7px;border:0;background:none;padding:2px 0;font:inherit;font-size:12.5px;color:var(--text-color);cursor:pointer}
				.crs-leg b{font-variant-numeric:tabular-nums}
				.crs-leg:hover{color:#920C24;text-decoration:underline;text-underline-offset:3px}
				.crs-dot{width:9px;height:9px;border-radius:2px;flex:none}
				/* steps */
				.crs-phases{display:flex;flex-direction:column;gap:14px}
				.crs-phase-head{display:flex;justify-content:space-between;align-items:center;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;
					color:var(--text-muted);padding:0 0 6px;border-bottom:1px solid var(--border-color)}
				.crs-phase-n{font-weight:600;text-transform:none;letter-spacing:0;font-size:12px}
				.crs-step{display:grid;grid-template-columns:28px minmax(0,1fr) 48px 220px;gap:14px;align-items:center;padding:10px 4px;border-bottom:1px solid var(--border-color)}
				.crs-phase .crs-step:last-child{border-bottom:0}
				.crs-no{width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-size:12px;font-weight:700;
					border:1.5px solid var(--gray-300,#d1d5db);color:var(--text-muted)}
				.crs-step.is-office .crs-no{background:#920C24;border-color:#920C24;color:#fff}
				.crs-step.is-candidate .crs-no{border-color:#920C24;color:#920C24}
				.crs-step.is-clear .crs-no{border-color:transparent;background:var(--gray-100,#f3f4f6);color:#2f7d4f;font-size:11px}
				.crs-step.is-clear .crs-step-title{color:var(--text-muted);font-weight:500}
				.crs-step.is-clear .crs-step-hint,.crs-step.is-clear .crs-count{display:none}
				.crs-step.is-clear{padding:6px 4px}
				.crs-step-title{font-weight:600;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
				.crs-owner{font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;padding:1px 6px;border-radius:4px;
					color:var(--text-muted);background:var(--gray-100,#f3f4f6)}
				.crs-step.is-office .crs-owner{color:#920C24;background:color-mix(in srgb,#920C24 9%,transparent)}
				.crs-step-hint{font-size:12px;color:var(--text-muted);margin-top:1px}
				.crs-count{font-size:20px;font-weight:700;text-align:right;font-variant-numeric:tabular-nums}
				.crs-step-actions{display:flex;justify-content:flex-end;gap:6px}
				/* dates */
				.crs-cols{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;align-items:start}
				.crs-tl{list-style:none;margin:0;padding:0;position:relative}
				.crs-tl li{display:grid;grid-template-columns:14px minmax(0,1fr) auto;gap:10px;align-items:start;padding:7px 0;position:relative}
				.crs-tl li:not(:last-child)::before{content:"";position:absolute;left:4px;top:19px;bottom:-7px;width:2px;background:var(--border-color)}
				.crs-tl-dot{width:10px;height:10px;border-radius:50%;margin-top:4px;background:var(--card-bg);border:2px solid #920C24;position:relative;z-index:1}
				.crs-tl li.is-past .crs-tl-dot{background:var(--gray-300,#d1d5db);border-color:var(--gray-300,#d1d5db)}
				.crs-tl li.is-next .crs-tl-dot{background:#920C24}
				.crs-tl li.is-past{color:var(--text-muted)}
				.crs-tl-l{font-weight:500}
				.crs-next{margin-left:8px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:#fff;background:#920C24;border-radius:4px;padding:1px 6px}
				.crs-tl-d{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;font-size:12.5px}
				.crs-tl-d small{display:block;font-size:11.5px;color:var(--text-muted)}
				.crs-tl li.is-soon .crs-tl-d small{color:#920C24;font-weight:600}
				.crs{container-type:inline-size}
				@container (max-width:760px){.crs-figs{grid-template-columns:repeat(2,minmax(0,1fr))}.crs-fig{border-left:0 !important;border-top:1px solid var(--border-color)}
					.crs-fig:nth-child(-n+2){border-top:0}.crs-fig:nth-child(even){border-left:1px solid var(--border-color) !important}
					.crs-checklist{grid-template-columns:minmax(0,1fr)}
					.crs-step{grid-template-columns:28px minmax(0,1fr) 40px}.crs-step-actions{grid-column:2 / -1;justify-content:flex-start}
					.crs-setup-head{flex-direction:column;align-items:flex-start}.crs-meter{width:100%}}
				@container (min-width:1150px){.crs-cols{grid-template-columns:minmax(0,3fr) minmax(0,2fr)}}
			</style>
			<div class="crs clat-panel">
				${setup_html}
				${figs}
				${mix}
				<div class="crs-cols">${steps_html}${dates_html}</div>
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
		$w.on("click.clat", "[data-goto]", (e) => frm.scroll_to_field(e.currentTarget.dataset.goto));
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
				const warns = (m.warnings || []).map((w) => `<li>${__("Row")} ${cint(w.row)}: ${frappe.utils.escape_html(w.warning)}</li>`).join("");
				frappe.msgprint({ title: __("Import finished"), indicator: errs || warns ? "orange" : "green",
					message: __("Created {0}, updated {1}, skipped {2}.", [m.created || 0, m.updated || 0, m.skipped || 0]) +
						(errs ? `<br>${__("Errors")}:<ul>${errs}</ul>` : "") +
						(warns ? `<br>${__("Imported, but check against the Consortium list")}:<ul>${warns}</ul>` : "") });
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
				"Candidates without an interview are placed into the upcoming slots on the Interview Slots tab in rank order, up to each slot's capacity. Each candidate gets the slot's meeting link (pasted from Zoom), Meeting ID and Passcode by mail, so slots without a link, and slots already past, are skipped.")}</p>` },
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
				if (m.queued) {
					// a whole round: scheduled and mailed in the background (clat_slots_done reloads the form)
					frappe.msgprint({ title: __("Interview slots"), indicator: "blue",
						message: __("{0} candidates are being scheduled and mailed in the background. You will get a notification when it is done.", [m.candidates]) });
					return;
				}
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

// Interview Slots tab, top: the three steps for a whole round by Excel. 1 Download the Slot Sheet
// (rows for everyone waiting, at most N per slot), 2 create one Zoom meeting per row (Waiting Room
// on) and upload the sheet, 3 assign and mail everyone their own slot's link. Numbers from the server.
function render_slot_tools(frm) {
	const field = frm.get_field("slots_help");
	if (!field || frm.is_new()) return;
	const $w = field.$wrapper;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	frappe.call({ method: "slcm.admission.clat.interview_slots.get_slot_overview", type: "GET",
		args: { round_name: frm.doc.name } }).then((r) => {
		const o = r.message || {};
		const canWrite = !!(frm.perm && frm.perm[0] && frm.perm[0].write);
		const short = Math.max((o.waiting || 0) - (o.free_seats || 0), 0);
		const blockers = [
			o.no_link ? __("{0} without a meeting link", [o.no_link]) : "",
			o.no_waiting_room ? __("{0} without the Waiting Room confirmed", [o.no_waiting_room]) : "",
		].filter(Boolean).join(" · ");
		const step = (n, title, text, btn, done) => `<div class="cst-step${done ? " done" : ""}">
			<span class="cst-n">${done ? "✓" : n}</span>
			<div class="cst-body"><div class="cst-title">${title}</div><div class="cst-text">${text}</div></div>
			<div class="cst-btn">${btn}</div></div>`;
		$w.html(`<div class="cst">
			<style>
				.cst{border:1px solid var(--border-color);border-radius:12px;padding:14px 16px;margin-bottom:14px}
				.cst-figs{display:flex;gap:22px;flex-wrap:wrap;margin-bottom:12px;font-size:12.5px;color:var(--text-muted)}
				.cst-figs b{display:block;font-size:20px;color:var(--text-color);font-variant-numeric:tabular-nums;line-height:1.2}
				.cst-figs .warn b{color:#b42318}
				.cst-step{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:12px;align-items:center;padding:10px 0;border-top:1px solid var(--border-color)}
				.cst-n{width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-size:12px;font-weight:700;
					border:1.5px solid #920C24;color:#920C24}
				.cst-step.done .cst-n{background:#920C24;color:#fff}
				.cst-title{font-weight:600;font-size:13px}
				.cst-text{font-size:12px;color:var(--text-muted)}
				.cst-warn{color:#b42318}
				@media (max-width:700px){.cst-step{grid-template-columns:28px minmax(0,1fr)}.cst-btn{grid-column:2}}
			</style>
			<div class="cst-figs">
				<span><b>${esc(o.waiting || 0)}</b>${__("waiting for a slot")}</span>
				<span><b>${esc(o.usable || 0)}</b>${__("usable slots")}</span>
				<span${short ? ' class="warn"' : ""}><b>${esc(o.free_seats || 0)}</b>${__("free seats")}</span>
				<span><b>${esc(o.max_per_slot || 8)}</b>${__("max per slot")}</span>
			</div>
			${step(1, __("Download the Slot Sheet"),
				short ? __("Has the current slots plus {0} new rows (dates and times in the verification window) so all {1} waiting candidates fit, at most {2} per slot.", [o.slots_needed, o.waiting, o.max_per_slot])
					: __("Has the current slots. Add rows if you need more."),
				`<button class="btn btn-sm btn-default" data-cst="download">${frappe.utils.icon("download", "sm")} ${__("Slot Sheet")}</button>`, !short && o.usable)}
			${step(2, __("Create the Zoom meetings and upload the sheet"),
				__("One Zoom meeting per row with the <b>Waiting Room on</b>. Paste its link, Meeting ID and Passcode, and enter Yes under Waiting Room. Rows without a link are skipped; nothing is saved if a row is wrong.")
					+ (blockers ? `<div class="cst-warn">${esc(blockers)}</div>` : ""),
				canWrite ? `<button class="btn btn-sm btn-default" data-cst="upload">${frappe.utils.icon("upload", "sm")} ${__("Upload Sheet")}</button>` : "",
				o.usable && !blockers && !short)}
			${step(3, __("Assign and email all candidates"),
				__("Fills the slots in rank order and emails each candidate their own slot's date, time, Zoom link, Meeting ID and Passcode, all at once."),
				canWrite ? `<button class="btn btn-sm btn-primary" data-cst="assign" ${o.waiting && o.usable ? "" : "disabled"}>${__("Assign & Email ({0})", [o.waiting || 0])}</button>` : "",
				!o.waiting && o.usable)}
		</div>`);
		$w.off("click.cst").on("click.cst", "[data-cst]", (e) => {
			const act = e.currentTarget.dataset.cst;
			if (frm.is_dirty()) return frappe.msgprint(__("Save the round first."));
			if (act === "download") {
				window.open(`/api/method/slcm.admission.clat.interview_slots.download_slot_sheet?round_name=${encodeURIComponent(frm.doc.name)}`);
			} else if (act === "upload") {
				slot_sheet_dialog(frm);
			} else if (act === "assign") {
				slots_dialog(frm);
			}
		});
	});
	if (!frm.__clat_slots_rt) {
		frm.__clat_slots_rt = true;
		frappe.realtime.on("clat_slots_done", (m) => {
			if (m && m.round === frm.doc.name && frm.doc.doctype === "CLAT Admission Round") {
				frappe.show_alert({ indicator: "green", message: __("Interview slots: {0} scheduled, {1} still waiting.", [m.assigned, m.unassigned]) });
				frm.reload_doc();
			}
		});
	}
}

function slot_sheet_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Upload Slot Sheet"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted small">${__(
				"The Slot Sheet with one row per Zoom meeting. Slots are added, or updated when the date and start time match; none are removed. A slot whose candidates already got the link by mail cannot change its link or time here.")}</p>` },
			{ fieldname: "file_url", fieldtype: "Attach", label: __("Slot Sheet (.xlsx or .csv)"), reqd: 1 },
		],
		primary_action_label: __("Upload"),
		primary_action(v) {
			d.hide();
			frappe.call({ method: "slcm.admission.clat.interview_slots.import_slot_sheet", type: "POST",
				args: { round_name: frm.doc.name, file_url: v.file_url }, freeze: true, freeze_message: __("Checking the sheet...") })
				.then((r) => {
					const m = r.message || {};
					frappe.msgprint({ title: __("Slot Sheet uploaded"), indicator: "green",
						message: __("Slots added: {0}, updated: {1}. Rows without a link skipped: {2}.", [m.added || 0, m.updated || 0, m.skipped || 0])
							+ "<br>" + __("{0} free seats for {1} waiting candidates.", [m.free_seats || 0, m.waiting || 0])
							+ (m.waiting > m.free_seats ? `<br><b>${__("Add {0} more slots to fit everyone.", [m.slots_needed])}</b>` : "") });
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
			<td>${esc(c.admit_card_number)}</td><td>${esc(__(c.interview_status || c.status))}</td><td>${esc((c.verifiers || []).join(", ") || c.verifier || "—")}</td></tr>`;
		const head = `<tr><th class="num">#</th><th class="num">${__("Rank")}</th><th>${__("Candidate")}</th>
			<th>${__("Admit Card")}</th><th>${__("Interview")}</th><th>${__("Verifier")}</th></tr>`;
		const now = frappe.datetime.now_datetime();
		const blocks = Object.entries(groups).map(([key, list]) => {
			const [date, time] = key.split("|");
			const sl = slotInfo[key];
			const past = `${date} ${time.slice(0, 5)}:00` < now;
			const notes = [
				sl ? `${list.length}/${sl.capacity}` : __("not one of the round's slots"),
				sl && !sl.meeting_link ? `<span class="clat-sch-warn">${__("no meeting link")}</span>` : "",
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

// Reporting Day tab: who paid and is expected, who has reported, who is still to come.
function render_reporting_day(frm) {
	const field = frm.get_field("reporting_day_html");
	if (!field) return;
	const esc = frappe.utils.escape_html;
	field.$wrapper.html(`<p class="text-muted small">${__("Loading...")}</p>`);
	frm.call("get_reporting_day").then((r) => {
		const m = r.message || { rows: [] };
		const fig = (label, n, tone) => `<div class="crd-fig ${tone || ""}"><span>${esc(label)}</span><b>${cint(n)}</b></div>`;
		const stay = (c) => c.accommodation_eligible ? (c.hostel_required === "Yes" ? __("Opted") : __("Not opted")) : __("Bengaluru");
		const rows = (m.rows || []).map((c) => {
			const done = c.status !== "Fee Paid";
			return `<tr data-q="${esc(`${c.candidate_name} ${c.admit_card_number} ${c.name}`.toLowerCase())}" class="${done ? "is-done" : ""}">
				<td class="num">${cint(c.clat_rank) || "—"}</td>
				<td><a href="/desk/clat-admission-candidate/${encodeURIComponent(c.name)}">${esc(c.candidate_name)}</a><small>${esc(c.admit_card_number || "")}</small></td>
				<td>${esc(c.seat_reservation || "")}</td>
				<td>${esc(stay(c))}</td>
				<td>${done ? `<span class="crd-pill ok">✓ ${esc(frappe.datetime.str_to_user(c.reported_on || ""))}</span>`
					: `<span class="crd-pill">${__("Not yet")}</span>`}${c.class_xii_compliance === "Pending" ? ` <span class="crd-pill warn">${__("XII due")}</span>` : ""}</td>
				<td>${esc(c.reporting_parent_name ? `${c.reporting_parent_name} (${c.reporting_parent_relation || ""})` : "")}</td>
				<td>${c.student ? `<a href="/desk/student-master/${encodeURIComponent(c.student)}">${esc(c.student)}</a>` : ""}</td>
				<td class="act">${done ? "" : `<button class="btn btn-xs btn-primary" data-report="${esc(c.name)}">${__("Report")}</button>`}</td></tr>`;
		}).join("");
		field.$wrapper.html(`
			<style>
				.crd{display:flex;flex-direction:column;gap:14px;font-size:13px}
				.crd-head{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:flex-end}
				.crd-when{font-size:15px;font-weight:600}.crd-when small{display:block;font-weight:400;color:var(--text-muted)}
				.crd-figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border:1px solid var(--border-color);border-radius:10px}
				.crd-fig{padding:12px 16px}.crd-fig+.crd-fig{border-left:1px solid var(--border-color)}
				.crd-fig span{display:block;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:var(--text-muted)}
				.crd-fig b{font-size:22px;font-variant-numeric:tabular-nums}.crd-fig.warn b{color:#b7651b}.crd-fig.ok b{color:#2f7d4f}
				.crd-search{max-width:320px}
				.crd-table{width:100%;border-collapse:collapse}
				.crd-table th{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;color:var(--text-muted);text-align:left;padding:8px;border-bottom:1px solid var(--border-color)}
				.crd-table td{padding:8px;border-bottom:1px solid var(--border-color);vertical-align:middle}
				.crd-table td small{display:block;color:var(--text-muted)}
				.crd-table td.num{text-align:right;font-variant-numeric:tabular-nums;width:56px}
				.crd-table td.act{text-align:right}
				.crd-table tr.is-done td{color:var(--text-muted)}
				.crd-pill{font-size:11px;font-weight:600;border-radius:99px;padding:2px 8px;background:var(--gray-100,#f3f4f6);color:var(--text-muted);white-space:nowrap}
				.crd-pill.ok{background:#e7f3ec;color:#2f7d4f}.crd-pill.warn{background:#fdf1e4;color:#b7651b}
				@media (max-width:760px){.crd-figs{grid-template-columns:repeat(2,minmax(0,1fr))}.crd-fig:nth-child(3){border-left:0}}
			</style>
			<div class="crd">
				<div class="crd-head">
					<div class="crd-when">${m.reporting_date ? esc(frappe.datetime.str_to_user(m.reporting_date)) : __("Reporting Day not set (Schedule tab)")}
						<small>${esc(m.reporting_venue || "")}</small></div>
					<input class="form-control input-sm crd-search" type="search" placeholder="${__("Search name or admit card")}">
				</div>
				<div class="crd-figs">${fig(__("Expected (fee paid)"), m.expected)}${fig(__("Reported"), m.reported, "ok")}
					${fig(__("Still to come"), m.pending, m.pending ? "warn" : "")}${fig(__("Students created"), m.students)}</div>
				${rows ? `<div style="overflow-x:auto"><table class="crd-table"><thead><tr><th>${__("Rank")}</th><th>${__("Candidate")}</th>
					<th>${__("Seat")}</th><th>${__("Accommodation")}</th><th>${__("Reported")}</th><th>${__("Parent / guardian")}</th>
					<th>${__("Student")}</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`
					: `<p class="text-muted">${__("Nobody has paid the University Fee in this round yet.")}</p>`}
			</div>`);
		field.$wrapper.off(".crd");
		field.$wrapper.on("input.crd", ".crd-search", (e) => {
			const q = e.target.value.trim().toLowerCase();
			field.$wrapper.find("tbody tr").each((_i, tr) => { tr.hidden = q && !tr.dataset.q.includes(q); });
		});
		field.$wrapper.on("click.crd", "[data-report]", (e) => {
			const name = e.currentTarget.dataset.report;
			try { sessionStorage.setItem("clat_report_candidate", name); } catch (err) { /* storage blocked */ }
			frappe.set_route("Form", "CLAT Admission Candidate", name);
		});
	});
}

// Interview Slots table: Date, From and To as dropdowns. The stored types stay Date / Time (so
// nothing changes in the database); the grid shows them as Select with friendly labels.
// Dates: the online verification window (else today + 3 weeks); times: 7 am to 9 pm, 15 minutes.
// A value already on a row that is not in the list is kept as an extra option.
function slot_dropdowns(frm) {
	const grid = frm.fields_dict.interview_slots && frm.fields_dict.interview_slots.grid;
	if (!grid) return;
	const rows = frm.doc.interview_slots || [];
	const today = frappe.datetime.get_today();
	const from = frm.doc.verification_from && frm.doc.verification_from > today ? frm.doc.verification_from : today;
	const to = frm.doc.verification_to && frm.doc.verification_to >= from ? frm.doc.verification_to : frappe.datetime.add_days(from, 21);
	const day_label = (d) => frappe.datetime.str_to_obj(d).toLocaleDateString("en-IN", { weekday: "short", day: "2-digit", month: "short", year: "numeric" });
	const dates = [];
	for (let d = from; d <= to && dates.length < 60; d = frappe.datetime.add_days(d, 1)) dates.push(d);
	rows.forEach((r) => { if (r.slot_date && !dates.includes(r.slot_date)) dates.push(r.slot_date); });
	dates.sort();
	const time_label = (t) => {
		const [hh, mm] = String(t).split(":").map(Number);
		return `${hh % 12 || 12}:${String(mm).padStart(2, "0")} ${hh < 12 ? "am" : "pm"}`;
	};
	const norm = (t) => (t ? `${String(t).slice(0, 5)}:00` : "");
	const times = [];
	for (let m = 7 * 60; m <= 21 * 60; m += 15) times.push(`${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}:00`);
	rows.forEach((r) => ["from_time", "to_time"].forEach((f) => { const v = norm(r[f]); if (v && !times.includes(v)) times.push(v); }));
	times.sort();
	const date_options = [{ value: "", label: "" }].concat(dates.map((d) => ({ value: d, label: day_label(d) })));
	const time_options = [{ value: "", label: "" }].concat(times.map((t) => ({ value: t, label: time_label(t) })));
	// stored times can come back as "13:00:00.000000": compare on HH:MM
	rows.forEach((r) => ["from_time", "to_time"].forEach((f) => { if (r[f] && r[f] !== norm(r[f])) r[f] = norm(r[f]); }));
	const set = (field, options, label_of) => {
		grid.update_docfield_property(field, "fieldtype", "Select");
		grid.update_docfield_property(field, "options", options);
		grid.update_docfield_property(field, "formatter", (value) => (value ? frappe.utils.escape_html(label_of(value)) : ""));
	};
	set("slot_date", date_options, day_label);
	set("from_time", time_options, (v) => time_label(norm(v)));
	set("to_time", time_options, (v) => time_label(norm(v)));
	grid.refresh();
}

// Verifiers tab: the programme's verifier team with their workload, who still needs a verifier,
// and Auto-assign (rank order, each candidate to the verifier with the least still to verify).
function render_verifier_board(frm) {
	const field = frm.get_field("verifiers_html");
	if (!field || frm.is_new()) return;
	const esc = frappe.utils.escape_html;
	field.$wrapper.html(`<p class="text-muted small">${__("Loading...")}</p>`);
	frappe.xcall("slcm.admission.clat.verifiers.get_verifier_board", { round_name: frm.doc.name }, "GET").then((m) => {
		const rows = (m.verifiers || []).map((v) => `<tr>
			<td><b>${esc(v.label)}</b></td>
			<td class="num">${cint(v.assigned)}</td><td class="num ${v.to_verify ? "warn" : ""}">${cint(v.to_verify)}</td><td class="num">${cint(v.verified)}</td>
			<td class="act"><a href="#" data-view="${esc(v.user)}">${__("View")}</a></td></tr>`).join("");
		const waiting = (m.waiting || []).map((c) => `<li><a href="/desk/clat-admission-candidate/${encodeURIComponent(c.name)}">${esc(c.candidate_name)}</a>
			<span class="text-muted">· ${__("Rank")} ${cint(c.clat_rank) || "—"} · ${esc(__(c.status))}</span></li>`).join("");
		field.$wrapper.html(`
			<style>
				.cvb{display:flex;flex-direction:column;gap:14px;font-size:13px}
				.cvb-table{width:100%;border-collapse:collapse}
				.cvb-table th{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;color:var(--text-muted);text-align:left;padding:8px;border-bottom:1px solid var(--border-color)}
				.cvb-table th.num,.cvb-table td.num{text-align:right;width:120px;font-variant-numeric:tabular-nums}
				.cvb-table td{padding:9px 8px;border-bottom:1px solid var(--border-color)}
				.cvb-table td.warn{color:#b7651b;font-weight:600}.cvb-table td.act{text-align:right;width:70px}
				.cvb-wait{border:1px solid var(--border-color);border-radius:10px;padding:12px 16px}
				.cvb-wait ul{margin:8px 0 0;padding-left:18px;columns:2;column-gap:28px}
				.cvb-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
			</style>
			<div class="cvb">
				<div class="cvb-head"><div><b>${__("{0} verifier team", [esc(m.programme)])}</b>
					<div class="text-muted small">${__("From CLAT Admission Settings → Verifier teams. Verifiers with only the AAD Staff role see just their own candidates.")}</div></div>
					${m.can_assign ? `<button class="btn btn-sm btn-primary" data-auto="1" ${m.waiting.length ? "" : "disabled"}>${__("Auto-assign {0} waiting", [m.waiting.length])}</button>` : ""}</div>
				${rows ? `<table class="cvb-table"><thead><tr><th>${__("Verifier")}</th><th class="num">${__("Assigned")}</th>
					<th class="num">${__("Still to verify")}</th><th class="num">${__("Verified")}</th><th></th></tr></thead><tbody>${rows}</tbody></table>`
					: `<p class="text-muted">${__("No verifier team yet. Add it in CLAT Admission Settings → Verifier teams.")}</p>`}
				<div class="cvb-wait"><b>${__("Waiting for a verifier")} (${(m.waiting || []).length})</b>
					${waiting ? `<ul>${waiting}</ul>` : `<div class="text-muted small">${__("Everyone who submitted the form has a verifier.")}</div>`}
					${m.can_assign && waiting ? `<div class="text-muted small" style="margin-top:8px">${__("Or tick candidates in the Candidates list and use CLAT Bulk Actions → Assign Verifiers.")}</div>` : ""}</div>
			</div>`);
		field.$wrapper.off(".cvb");
		field.$wrapper.on("click.cvb", "[data-view]", (e) => {
			e.preventDefault();
			frappe.route_options = { admission_round: frm.doc.name, verifier: e.currentTarget.dataset.view };
			frappe.set_route("List", "CLAT Admission Candidate");
		});
		field.$wrapper.on("click.cvb", "[data-auto]", () => {
			frappe.confirm(__("Give each waiting candidate a verifier from the team, in rank order (the verifier with the least still to verify first)? Each verifier is notified."), () => {
				frappe.call({ method: "slcm.admission.clat.verifiers.auto_assign", args: { round_name: frm.doc.name }, freeze: true, freeze_message: __("Assigning...") })
					.then((r) => {
						const by = (r.message && r.message.by_verifier) || {};
						frappe.msgprint({ title: __("Verifiers assigned"), indicator: "green",
							message: __("Assigned {0}.", [cint(r.message && r.message.assigned)]) + (Object.keys(by).length
								? "<ul>" + Object.entries(by).map(([u, n]) => `<li>${esc(u)}: ${cint(n)}</li>`).join("") + "</ul>" : "") });
						render_verifier_board(frm);
					});
			});
		});
	});
}
