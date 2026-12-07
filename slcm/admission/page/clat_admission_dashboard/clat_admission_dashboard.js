// CLAT Admission Dashboard (see clat_admission_dashboard.py).
// Zones: scope header → filters → KPIs → needs action + key dates → funnel + fees → categories → all rounds.
// Every number opens the candidate list with the filters that produced it.
frappe.pages["clat-admission-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("CLAT Admission Dashboard"), single_column: true });
	$(wrapper).addClass("er-theme");
	if (!document.getElementById("er-theme-font")) {
		$("head").append('<link id="er-theme-font" rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Merriweather:opsz,wght@18..144,300..900&display=swap">');
	}
	frappe.require("/assets/slcm/css/exam_results_theme.css");
	wrapper.dashboard = new ClatDashboard(page);
};

frappe.pages["clat-admission-dashboard"].on_page_show = function (wrapper) {
	if (wrapper.dashboard && wrapper.dashboard.data) wrapper.dashboard.load();
};

const cd_esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
const cd_num = (v) => format_number(v || 0, null, 0);
const cd_money = (v) => format_currency(v || 0, "INR", 0);
const cd_pct = (v, of) => (of ? Math.round((100 * (v || 0)) / of) : 0);
const CD_API = "slcm.admission.page.clat_admission_dashboard.clat_admission_dashboard.";
const CD_STORE = "clat_dashboard_filters";
// same buckets as OVERVIEW_BUCKETS in clat_admission_dashboard.py
const CD_BUCKETS = {
	form: ["Allotted", "Form Sent"],
	verification: ["Form Submitted", "Interview Scheduled", "Documents Deficient"],
	fee: ["Provisionally Accepted", "Fee Pending"],
	paid: ["Fee Paid", "Admission Confirmed"],
	enrolled: ["Enrolled"],
	closed: ["Withdrawn", "Cancelled", "Rejected"],
};
const CD_ACTION = {
	send_form: { label: __("Send forms"), confirm: __("Send the admission form mail to every Allotted candidate of this round?") },
	assign_slots: { label: __("Assign slots"), confirm: __("Place candidates without an interview into this round's slots (rank order) and send the interview mail?") },
	send_fee_link: { label: __("Send fee links"), confirm: __("Send the fee payment link to every Provisionally Accepted candidate of this round?") },
	send_reporting_mail: { label: __("Send mails"), confirm: __("Send the reporting day mail to every candidate who has paid and has not had it yet?") },
	create_student: { label: __("Create students"), confirm: __("Create Student Master records for every Admission Confirmed candidate of this round?") },
};

class ClatDashboard {
	constructor(page) {
		this.page = page;
		this.f = { admission_round: "", programme_level: "" };
		this.links = [];
		this.$root = $('<div class="cd"></div>').appendTo(page.main);
		this.$filters = $('<div class="cd-filters"></div>').appendTo(this.$root);
		this.$body = $('<div class="cd-body"></div>').appendTo(this.$root);
		this.add_styles();
		this.skeleton();
		page.set_primary_action(__("Open Round"), () => {
			if (this.f.admission_round) frappe.set_route("Form", "CLAT Admission Round", this.f.admission_round);
			else frappe.new_doc("CLAT Admission Round");
		});
		page.add_inner_button(__("Candidates"), () => frappe.set_route("List", "CLAT Admission Candidate", this.base()));
		page.add_inner_button(__("New Round"), () => frappe.new_doc("CLAT Admission Round"), __("Go to"));
		page.add_inner_button(__("All Rounds"), () => frappe.set_route("List", "CLAT Admission Round"), __("Go to"));
		page.add_inner_button(__("Payment Requests"), () =>
			frappe.set_route("List", "SLCM Payment Request", { reference_doctype: "CLAT Admission Candidate" }), __("Go to"));
		page.add_inner_button(__("Mail Templates"), () =>
			frappe.set_route("List", "Email Template", { name: ["like", "CLAT - %"] }), __("Go to"));
		page.add_inner_button(__("Settings"), () => frappe.set_route("Form", "CLAT Admission Settings"), __("Go to"));
		page.add_inner_button(__("Refresh"), () => this.load());
		this.bind();
		frappe.xcall(CD_API + "get_filter_options").then((o) => {
			this.options = o || { rounds: [] };
			let saved = {};
			try { saved = JSON.parse(localStorage.getItem(CD_STORE) || "{}") || {}; } catch (e) { /* storage blocked */ }
			const known = (n) => this.options.rounds.some((r) => r.name === n);
			this.f.admission_round = known(saved.admission_round) ? saved.admission_round : (this.options.default_round || "");
			this.f.programme_level = ["", "UG", "PG"].includes(saved.programme_level) ? saved.programme_level : "";
			this.render_filters();
			this.load();
		}).catch(() => this.error());
	}

	base() {
		const b = {};
		if (this.f.admission_round) b.admission_round = this.f.admission_round;
		if (this.f.programme_level) b.programme_level = this.f.programme_level;
		return b;
	}

	// a clickable number: remembers its list filters, opened by the delegated click handler
	link(filters, html, cls = "") {
		if (!filters) return html;
		const i = this.links.push(filters) - 1;
		return `<button class="cd-link ${cls}" data-link="${i}">${html}</button>`;
	}

	bind() {
		this.$root.on("change", ".cd-f-round", (e) => this.set({ admission_round: e.target.value }));
		this.$root.on("change", ".cd-f-level", (e) => this.set({ programme_level: e.target.value }));
		this.$root.on("click", ".cd-clear", () => this.set({ admission_round: "", programme_level: "" }));
		this.$root.on("click", "[data-link]", (e) => {
			const filters = this.links[+e.currentTarget.dataset.link];
			if (!filters) return;
			frappe.route_options = Object.assign({}, filters);
			frappe.set_route("List", "CLAT Admission Candidate");
		});
		this.$root.on("click", ".cd-pick-round", (e) => this.set({ admission_round: e.currentTarget.dataset.round }));
		this.$root.on("click", "[data-bucket]", (e) => {
			const b = CD_BUCKETS[e.currentTarget.dataset.bucket];
			const f = { admission_round: e.currentTarget.dataset.round };
			if (this.f.programme_level) f.programme_level = this.f.programme_level;
			if (b) f.status = ["in", b];
			frappe.route_options = f;
			frappe.set_route("List", "CLAT Admission Candidate");
		});
		this.$root.on("click", "[data-act]", (e) => this.run_action(e.currentTarget.dataset.act));
		this.$root.on("click", ".cd-retry", () => this.load());
	}

	set(changes) {
		Object.assign(this.f, changes);
		try { localStorage.setItem(CD_STORE, JSON.stringify(this.f)); } catch (e) { /* storage blocked */ }
		this.render_filters();
		this.load();
	}

	run_action(key) {
		const spec = CD_ACTION[key];
		const round = this.f.admission_round;
		if (!spec || !round) return;
		frappe.confirm(spec.confirm, () => {
			const method = key === "assign_slots" ? "assign_interview_slots" : "run_stage_action";
			const args = key === "assign_slots" ? { send_mail: 1, reslot_missed: 1 } : { action: key };
			frappe.call({
				method: "run_doc_method",
				args: { dt: "CLAT Admission Round", dn: round, method, args: JSON.stringify(args) },
				freeze: true,
				freeze_message: __("Working..."),
			}).then((r) => {
				const m = r.message || {};
				if (m.queued) {
					frappe.msgprint(__("Running in the background for {0} candidates. You will get a notification when it is done.", [m.count]));
				} else if (m.message) {
					frappe.msgprint(m.message);
				} else {
					const failed = (m.failed || []).map((x) => `<li><b>${cd_esc(x.name)}</b>: ${cd_esc(x.error)}</li>`).join("");
					const skipped = (m.skipped_slots || []).map((x) => `<li>${cd_esc(x)}</li>`).join("");
					const done = key === "assign_slots"
						? __("Assigned {0}. Waiting for a slot: {1}.", [m.assigned || 0, m.unassigned || 0])
							+ (skipped ? `<br><b>${__("Slots skipped")}:</b><ul>${skipped}</ul>` : "")
						: __("Done for {0}.", [m.done || 0]);
					frappe.msgprint({ title: __("Done"), indicator: failed ? "orange" : "green",
						message: done + (failed ? `<br>${__("Not done")}:<ul>${failed}</ul>` : "") });
				}
				this.load();
			});
		});
	}

	render_filters() {
		const f = this.f;
		const opt = (v, l, cur) => `<option value="${cd_esc(v)}" ${v === cur ? "selected" : ""}>${cd_esc(l)}</option>`;
		this.$filters.html(`
			<select class="cd-input cd-f-round" aria-label="${__("Round")}">
				${opt("", __("All rounds"), f.admission_round)}
				${(this.options.rounds || []).map((r) => opt(r.name, `${r.name}${r.status === "Active" ? "" : ` (${__(r.status)})`}`, f.admission_round)).join("")}
			</select>
			<select class="cd-input cd-f-level" aria-label="${__("Programme")}">
				${opt("", __("BA LLB and LLM"), f.programme_level)}${opt("UG", __("BA LLB (UG)"), f.programme_level)}${opt("PG", __("LLM (PG)"), f.programme_level)}
			</select>
			${f.admission_round || f.programme_level ? `<button class="cd-clear">${__("Show all rounds")}</button>` : ""}`);
	}

	load() {
		const req = (this._req = (this._req || 0) + 1);
		if (this.data) this.$body.addClass("cd-refreshing");
		return frappe.call({ method: CD_API + "get_dashboard", args: this.f }).then((r) => {
			if (req !== this._req) return;
			this.data = r.message || {};
			this.$body.removeClass("cd-refreshing");
			this.render();
		}).catch(() => { if (req === this._req) this.error(); });
	}

	skeleton() {
		const card = '<div class="cd-card cd-skel"></div>';
		this.$body.html(`<div class="cd-skel cd-skel-line"></div><div class="cd-kpis">${card.repeat(6)}</div>
			<div class="cd-grid cd-grid-7-5"><div class="cd-card cd-skel cd-skel-tall"></div><div class="cd-card cd-skel cd-skel-tall"></div></div>`);
	}

	error() {
		this.$body.removeClass("cd-refreshing").html(`<div class="cd-card cd-empty">${__("Could not load the dashboard.")}
			<button class="btn btn-xs btn-default cd-retry">${__("Retry")}</button></div>`);
	}

	render() {
		const d = this.data;
		this.links = [];
		this.$body.html(`
			${this.header(d.scope)}
			${this.kpis(d.kpis)}
			${d.scope.total ? `
				<div class="cd-grid cd-grid-7-5">${this.actions(d.actions)}${this.dates(d.dates, d.scope)}</div>
				<div class="cd-grid cd-grid-7-5">${this.funnel(d.funnel, d.closed)}${this.fees(d.fees)}</div>
				${this.categories(d.categories)}`
				: `<div class="cd-card cd-empty">${d.scope.round
					? __("No candidates in this round yet. Open the round and use Import Allotment List.")
					: __("No candidates yet. Create a round with Open Round, then import the Consortium allotment list.")}</div>`}
			${this.rounds_table(d.rounds_overview || [])}`);
	}

	header(s) {
		const nd = s.next_date;
		const soon = nd && nd.days <= 2;
		const time = frappe.datetime.str_to_user(s.updated).split(" ").slice(-1)[0];
		return `<div class="cd-head">
			<div>
				<div class="cd-title">${cd_esc(s.round || __("All rounds"))}
					${s.round_status ? `<span class="cd-pill ${s.round_status === "Active" ? "green" : "gray"}">${cd_esc(__(s.round_status))}</span>` : ""}</div>
				<div class="cd-scope">${__("{0} candidates", [cd_num(s.total)])}
					${s.level ? ` · ${cd_esc(s.level === "PG" ? __("LLM") : __("BA LLB"))}` : ""}
					· ${__("Updated {0}", [cd_esc(time)])}</div>
			</div>
			<div class="cd-head-right">
				${s.phase ? `<span class="cd-pill blue">${__("Now")}: ${cd_esc(s.phase)}</span>` : ""}
				${nd ? `<span class="cd-pill ${soon ? "red" : "amber"}">${__("Next")}: ${cd_esc(nd.label)}${nd.round ? ` (${cd_esc(nd.round)})` : ""} · ${cd_esc(frappe.datetime.str_to_user(nd.value))}</span>` : ""}
			</div>
		</div>`;
	}

	kpis(list) {
		return `<div class="cd-kpis">${(list || []).map((k) => {
			const pct = k.of !== undefined && k.of !== null ? cd_pct(k.value, k.of) : null;
			const body = `<span class="cd-kpi-label">${cd_esc(k.label)}</span>
				<span class="cd-kpi-value">${cd_esc(cd_num(k.value))}${pct !== null && k.of ? `<small>${pct}%</small>` : ""}</span>
				${pct !== null ? `<span class="cd-bar"><i style="width:${pct}%"></i></span>` : ""}
				<span class="cd-kpi-note">${k.attention ? "⚠ " : ""}${cd_esc(k.note || "")}</span>`;
			const cls = `cd-card cd-kpi ${k.attention ? "attention" : ""}`;
			return k.filters ? this.link(k.filters, body, cls) : `<div class="${cls}">${body}</div>`;
		}).join("")}</div>`;
	}

	actions(list) {
		const rows = (list || []).map((a) => {
			const act = a.action && CD_ACTION[a.action]
				? `<button class="btn btn-xs btn-primary" data-act="${cd_esc(a.action)}">${cd_esc(CD_ACTION[a.action].label)}</button>` : "";
			return `<div class="cd-action ${a.urgent ? "urgent" : ""}">
				${this.link(a.filters, `<span class="cd-count">${cd_esc(cd_num(a.count))}</span>`)}
				<div class="cd-action-text"><b>${cd_esc(a.title)}</b><small>${cd_esc(a.hint)}</small></div>
				<div class="cd-action-btns">${act}${this.link(a.filters, __("View"), "btn btn-xs btn-default")}</div>
			</div>`;
		}).join("");
		return `<section class="cd-card"><h4>${__("Needs action")} <small>${(list || []).length ? __("in process order") : ""}</small></h4>
			${rows || `<p class="cd-ok">✓ ${__("Nothing needs action right now.")}</p>`}
			${!this.f.admission_round && (list || []).length ? `<p class="cd-muted">${__("Pick a round above to run these steps from here.")}</p>` : ""}
		</section>`;
	}

	dates(list, scope) {
		const rows = (list || []).map((x) => {
			const rel = x.passed ? __("done") : x.days === 0 ? __("today") : x.days === 1 ? __("tomorrow") : __("in {0} days", [x.days]);
			const cls = x.passed ? "past" : x.days <= 2 ? "soon" : "next";
			return `<li class="${cls}"><span class="cd-dot"></span>
				<div><b>${cd_esc(x.label)}</b>${x.round ? `<small>${cd_esc(x.round)}</small>` : ""}</div>
				<div class="cd-date">${cd_esc(frappe.datetime.str_to_user(x.value))}<span class="cd-rel">${cd_esc(rel)}</span></div></li>`;
		}).join("");
		return `<section class="cd-card"><h4>${scope.round ? __("Key dates") : __("Upcoming dates")}
				<small>${scope.round ? "" : __("Active rounds")}</small></h4>
			${rows ? `<ul class="cd-timeline">${rows}</ul>`
				: `<p class="cd-muted">${scope.round ? __("No dates set. Open the round → Schedule → Fill Dates from D.") : __("No upcoming dates in Active rounds.")}</p>`}
		</section>`;
	}

	funnel(list, closed) {
		const top = (list && list[0] && list[0].value) || 0;
		const rows = (list || []).map((x, i) => {
			const pct = cd_pct(x.value, top);
			const prev = i ? list[i - 1].value : null;
			const drop = prev !== null && prev > x.value ? prev - x.value : 0;
			return `<div class="cd-fun-row">
				<span class="cd-fun-label">${cd_esc(x.label)}</span>
				${this.link(x.filters, `<span class="cd-fun-track"><i style="width:${Math.max(pct, x.value ? 2 : 0)}%"></i></span>`, "cd-fun-bar")}
				<span class="cd-fun-n">${this.link(x.filters, cd_esc(cd_num(x.value)))}</span>
				<span class="cd-fun-pct">${pct}%${drop ? `<small>−${cd_esc(cd_num(drop))}</small>` : ""}</span>
			</div>`;
		}).join("");
		const out = (closed || []).filter((c) => c.value).map((c) =>
			this.link(c.filters, `${cd_esc(c.label)} <b>${cd_esc(cd_num(c.value))}</b>`, "cd-tag")).join("");
		return `<section class="cd-card"><h4>${__("Admission funnel")} <small>${__("% of allotted · − drop from the step above")}</small></h4>
			${rows}
			<div class="cd-closed">${__("Closed")}: ${out || `<span class="cd-muted">${__("none")}</span>`}</div>
		</section>`;
	}

	fees(x) {
		const expected = (x.collected || 0) + (x.due || 0);
		const pct = expected ? Math.round((100 * x.collected) / expected) : 0;
		const tile = (label, value, filters, cls = "") =>
			`<div class="cd-mini ${cls}"><span>${cd_esc(label)}</span>${this.link(filters, `<b>${cd_esc(value)}</b>`)}</div>`;
		return `<section class="cd-card"><h4>${__("University Fee")}</h4>
			<div class="cd-fee-top">
				<div><span class="cd-muted">${__("Collected")}</span><div class="cd-fee-big">${cd_esc(cd_money(x.collected))}</div></div>
				<div class="cd-right"><span class="cd-muted">${__("Still due")}</span><div class="cd-fee-due">${cd_esc(cd_money(x.due))}</div></div>
			</div>
			<span class="cd-bar cd-bar-lg"><i style="width:${pct}%"></i></span>
			<p class="cd-muted">${expected ? __("{0}% of the fee from candidates sent a fee link is in", [pct]) : __("No fee links sent yet")}</p>
			<div class="cd-minis">
				${tile(__("Paid"), cd_num(x.paid_count), x.filters_paid)}
				${tile(__("Pending"), cd_num(x.due_count), x.filters_due)}
				${tile(__("Overdue"), cd_num(x.overdue_count), x.filters_overdue, x.overdue_count ? "bad" : "")}
				${tile(__("Online / offline"), `${cd_num(x.online)} / ${cd_num(x.offline)}`, x.filters_paid)}
				${tile(__("Consortium fee paid"), cd_num(x.confirmation_paid), Object.assign(this.base(), { confirmation_fee_paid: 1 }))}
			</div>
		</section>`;
	}

	categories(list) {
		if (!list || !list.length) return "";
		const max = Math.max(...list.map((c) => c.total), 1);
		const rows = list.map((c) => {
			const f = Object.assign(this.base(), { allotted_category: c.category || ["is", "not set"] });
			return `<tr><td>${this.link(f, cd_esc(c.category || __("Not set")), "cd-cell-link")}</td>
				<td class="cd-bar-cell"><span class="cd-bar"><i style="width:${cd_pct(c.total, max)}%"></i></span></td>
				<td class="num">${cd_num(c.total)}</td><td class="num">${cd_num(c.accepted)}</td>
				<td class="num">${cd_num(c.paid)}</td><td class="num">${cd_num(c.closed)}</td></tr>`;
		}).join("");
		return `<section class="cd-card"><h4>${__("By allotted category")}</h4>
			<div class="cd-table-wrap"><table class="cd-table"><thead><tr><th>${__("Category")}</th><th></th>
				<th class="num">${__("Candidates")}</th><th class="num">${__("Accepted or later")}</th>
				<th class="num">${__("Fee paid")}</th><th class="num">${__("Closed")}</th></tr></thead><tbody>${rows}</tbody></table></div>
		</section>`;
	}

	rounds_table(rows) {
		if (!rows.length) return "";
		const n = (v, round, bucket) => v ? `<button class="cd-link cd-num" data-round="${cd_esc(round)}" data-bucket="${bucket}">${cd_num(v)}</button>`
			: '<span class="cd-muted">0</span>';
		const date = (v) => v ? cd_esc(frappe.datetime.str_to_user(String(v).slice(0, 10))) : "—";
		return `<section class="cd-card"><h4>${__("All rounds")} (${rows.length})
				<small>${__("click a round to focus on it, or a number to open those candidates")}</small></h4>
			<div class="cd-table-wrap"><table class="cd-table">
				<thead><tr><th>${__("Round")}</th><th>${__("Status")}</th><th class="num">${__("Candidates")}</th>
					<th class="num">${__("Form stage")}</th><th class="num">${__("Verification")}</th><th class="num">${__("Fee due")}</th>
					<th class="num">${__("Fee paid")}</th><th class="num">${__("Enrolled")}</th><th class="num">${__("Closed")}</th>
					<th class="num">${__("Collected")}</th><th>${__("Fee deadline")}</th><th>${__("Reporting")}</th></tr></thead>
				<tbody>${rows.map((x) => `<tr>
					<td><button class="cd-cell-link cd-pick-round" data-round="${cd_esc(x.name)}">${cd_esc(x.name)}</button>
						<small class="cd-sub">${cd_esc(x.programme_level === "PG" ? __("LLM") : __("BA LLB"))} · ${cd_esc(x.allotment_list)} ${__("list")}</small></td>
					<td><span class="cd-pill ${x.status === "Active" ? "green" : "gray"}">${cd_esc(__(x.status))}</span></td>
					<td class="num">${n(x.total, x.name, "")}</td>
					<td class="num">${n(x.form, x.name, "form")}</td><td class="num">${n(x.verification, x.name, "verification")}</td>
					<td class="num">${n(x.fee, x.name, "fee")}</td><td class="num">${n(x.paid, x.name, "paid")}</td>
					<td class="num">${n(x.enrolled, x.name, "enrolled")}</td><td class="num">${n(x.closed, x.name, "closed")}</td>
					<td class="num">${cd_esc(cd_money(x.collected))}</td><td>${date(x.fee_deadline)}</td><td>${date(x.reporting_date)}</td></tr>`).join("")}
				</tbody></table></div></section>`;
	}

	add_styles() {
		if (document.getElementById("cd-styles-v2")) return;
		$("head").append(`<style id="cd-styles-v2">
			.cd{display:flex;flex-direction:column;gap:16px;padding:6px 16px 40px;font-size:13px;color:var(--text-color)}
			.cd-body{display:flex;flex-direction:column;gap:16px;transition:opacity .15s}
			.cd-body.cd-refreshing{opacity:.6}
			.cd-filters{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
			.cd-input{font:inherit;height:32px;border:1px solid var(--border-color);border-radius:8px;background:var(--control-bg,#fff);color:var(--text-color);padding:0 10px;max-width:320px}
			.cd-clear{font:inherit;font-size:12px;font-weight:600;border:0;background:none;color:var(--er-brand,#920C24);cursor:pointer}
			.cd-card{background:var(--card-bg);border:1px solid var(--border-color);border-radius:12px;padding:16px;min-width:0}
			.cd-card h4{font-family:var(--er-font,inherit);font-size:14px;font-weight:700;margin:0 0 12px}
			.cd-card h4 small{font-weight:400;color:var(--text-muted);font-size:12px;margin-left:6px}
			.cd-muted{color:var(--text-muted);font-size:12px;margin:6px 0 0}
			.cd-head{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap}
			.cd-title{font-family:var(--er-font,inherit);font-size:20px;font-weight:700;display:flex;align-items:center;gap:8px}
			.cd-scope{color:var(--text-muted);font-size:12.5px;margin-top:2px}
			.cd-head-right{display:flex;gap:8px;flex-wrap:wrap}
			.cd-pill{display:inline-flex;align-items:center;font-size:11.5px;font-weight:600;border-radius:999px;padding:3px 10px}
			.cd-pill.green{background:color-mix(in srgb,#920C24 10%,transparent);color:#920C24}
			.cd-pill.gray{background:var(--gray-100,#f1f1f1);color:var(--gray-700,#555)}
			.cd-pill.blue{background:color-mix(in srgb,#920C24 10%,transparent);color:#920C24}
			.cd-pill.amber{background:color-mix(in srgb,#920C24 10%,transparent);color:#920C24;border:1px solid color-mix(in srgb,#920C24 30%,transparent)}
			.cd-pill.red{background:#920C24;color:#fff}
			.cd-kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px}
			.cd-kpi{display:flex;flex-direction:column;gap:6px;text-align:left;font:inherit;color:inherit}
			button.cd-kpi{cursor:pointer} button.cd-kpi:hover{border-color:var(--er-brand,#920C24)}
			.cd-kpi.attention{background:color-mix(in srgb,#920C24 6%,var(--card-bg));border-color:#920C24}
			.cd-kpi-label{font-size:12px;color:var(--text-muted)}
			.cd-kpi-value{font-size:26px;line-height:1.1;font-weight:700;font-variant-numeric:tabular-nums}
			.cd-kpi-value small{font-size:12px;font-weight:600;color:var(--text-muted);margin-left:6px}
			.cd-kpi-note{font-size:11.5px;color:var(--text-muted)}
			.cd-bar{display:block;height:6px;border-radius:99px;background:var(--gray-200,#ececec);overflow:hidden}
			.cd-bar i{display:block;height:100%;background:var(--er-brand,#920C24);border-radius:99px}
			.cd-bar-lg{height:10px;margin-top:10px}
			.cd-grid{display:grid;gap:16px}
			.cd-grid-7-5{grid-template-columns:minmax(0,7fr) minmax(0,5fr)}
			.cd-link{font:inherit;border:0;background:none;padding:0;color:inherit;cursor:pointer;text-align:left}
			.cd-link:focus-visible{outline:2px solid var(--er-brand,#920C24);outline-offset:2px}
			.cd-action{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:12px;align-items:center;padding:10px 0;border-top:1px solid var(--border-color)}
			.cd-action:first-of-type{border-top:0}
			.cd-action.urgent .cd-count{background:#920C24;color:#fff}
			.cd-count{display:inline-flex;align-items:center;justify-content:center;min-width:40px;height:32px;border-radius:8px;background:var(--gray-100,#f3f3f3);font-weight:700;font-size:15px;font-variant-numeric:tabular-nums}
			.cd-action-text b{display:block;font-weight:600}
			.cd-action-text small{color:var(--text-muted);font-size:12px}
			.cd-action-btns{display:flex;gap:6px}
			.cd-ok{color:#920C24;font-weight:600;margin:4px 0}
			.cd-timeline{list-style:none;margin:0;padding:0}
			.cd-timeline li{display:grid;grid-template-columns:14px minmax(0,1fr) auto;gap:10px;align-items:start;padding:7px 0;border-top:1px dashed var(--border-color)}
			.cd-timeline li:first-child{border-top:0}
			.cd-timeline small{display:block;color:var(--text-muted);font-size:11.5px}
			.cd-dot{width:10px;height:10px;border-radius:50%;margin-top:4px;background:color-mix(in srgb,#920C24 55%,#fff)}
			.cd-timeline li.past{color:var(--text-muted)}
			.cd-timeline li.past .cd-dot{background:var(--gray-400,#bbb)}
			.cd-timeline li.soon .cd-dot{background:#920C24}
			.cd-date{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
			.cd-rel{display:block;font-size:11.5px;color:var(--text-muted)}
			.cd-timeline li.soon .cd-rel{color:#920C24;font-weight:600}
			.cd-fun-row{display:grid;grid-template-columns:150px minmax(0,1fr) 48px 64px;gap:10px;align-items:center;padding:6px 0}
			.cd-fun-label{font-size:12.5px}
			.cd-fun-bar{display:block;width:100%}
			.cd-fun-track{display:block;height:22px;border-radius:6px;background:var(--gray-100,#f3f3f3);overflow:hidden}
			.cd-fun-track i{display:block;height:100%;background:var(--er-brand,#920C24);opacity:.85;border-radius:6px}
			.cd-fun-bar:hover .cd-fun-track i{opacity:1}
			.cd-fun-n{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
			.cd-fun-pct{text-align:right;color:var(--text-muted);font-variant-numeric:tabular-nums;font-size:12px}
			.cd-fun-pct small{display:block;color:#920C24}
			.cd-closed{margin-top:10px;padding-top:10px;border-top:1px solid var(--border-color);display:flex;gap:8px;flex-wrap:wrap;align-items:center;color:var(--text-muted);font-size:12px}
			.cd-tag{border:1px solid var(--border-color);border-radius:999px;padding:2px 10px;font-size:12px}
			.cd-fee-top{display:flex;justify-content:space-between;gap:12px}
			.cd-right{text-align:right}
			.cd-fee-big{font-size:24px;font-weight:700;font-variant-numeric:tabular-nums}
			.cd-fee-due{font-size:18px;font-weight:600;font-variant-numeric:tabular-nums}
			.cd-minis{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin-top:12px}
			.cd-mini{border:1px solid var(--border-color);border-radius:8px;padding:8px 10px}
			.cd-mini span{display:block;font-size:11.5px;color:var(--text-muted)}
			.cd-mini b{font-size:16px;font-variant-numeric:tabular-nums}
			.cd-mini.bad{border-color:#920C24}
			.cd-mini.bad b{color:#920C24}
			.cd-table-wrap{overflow:auto}
			.cd-table{width:100%;border-collapse:collapse;font-size:12.5px}
			.cd-table th{text-align:left;font-weight:600;color:var(--text-muted);font-size:11.5px;padding:8px 10px;border-bottom:1px solid var(--border-color);white-space:nowrap}
			.cd-table td{padding:8px 10px;border-bottom:1px solid var(--border-color);vertical-align:middle}
			.cd-table tr:last-child td{border-bottom:0}
			.cd-table .num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
			.cd-bar-cell{width:30%}
			.cd-cell-link{font:inherit;border:0;background:none;padding:0;font-weight:600;color:var(--text-color);cursor:pointer;text-align:left}
			.cd-cell-link:hover,.cd-num:hover{color:var(--er-brand,#920C24);text-decoration:underline}
			.cd-num{font-weight:700}
			.cd-sub{display:block;color:var(--text-muted);font-size:11px}
			.cd-empty{color:var(--text-muted)}
			.cd-skel{background:var(--gray-100,#f2f2f2);min-height:96px;border-radius:12px}
			.cd-skel-line{min-height:28px;width:40%;border-radius:8px}
			.cd-skel-tall{min-height:240px}
			@media (max-width:1280px){.cd-kpis{grid-template-columns:repeat(3,minmax(0,1fr))}}
			@media (max-width:900px){.cd-grid-7-5{grid-template-columns:minmax(0,1fr)}}
			@media (max-width:600px){.cd-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}
				.cd-fun-row{grid-template-columns:110px minmax(0,1fr) 40px 52px}
				.cd-action{grid-template-columns:44px minmax(0,1fr)}.cd-action-btns{grid-column:2}}
		</style>`);
	}
}
