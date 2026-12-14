// CLAT Admission Dashboard — /desk/clat-admission-dashboard
//
// Laid out like the Uniquad Overall Dashboard: tabs (Dashboard / Timeline / Admission Funnel) →
// filter card (date presets, round, CLAT year, programme, category, gender, status, Apply/Reset) →
// stage tabs (Overview, Admission form, Online verification, University Fee, Reporting &
// enrolment, Rounds) with split cards, a chevron funnel and round snapshots.
// Uniquad look: #920C24 + Merriweather.
//
// Every number opens a centred drilldown: a server-paged, sortable, searchable table with
// "Export all (CSV)" and "Open in list". Clicking a candidate opens their timeline.
// The card rules live in clat_admission_dashboard.py; the page only sends card keys.
// Every value rendered into HTML goes through esc().

const CAD_API = 'slcm.admission.page.clat_admission_dashboard.clat_admission_dashboard.';
const CAD_DT = 'CLAT Admission Candidate';
const CAD_STORE_KEY = 'cad-filters-v2';
const CAD_SECTION_KEY = 'cad-section-v2';
const CAD_LIST_FILTERS = ['rounds', 'years', 'levels', 'categories', 'genders', 'statuses'];
const CAD_TONES = { good: '#2F7D4F', bad: '#B42318', action: '#B7651B', neutral: '#6B7A8A' };
const CAD_KIND_COLORS = { allotment: '#920c24', form: '#2b4f7e', mail: '#6B7A8A', verification: '#6d3b8c',
	fee: '#0f6b63', reporting: '#8a5a00', enrolment: '#2F7D4F', closed: '#B42318' };
const CAD_STATUS_COLORS = { 'Allotted': '#6B7A8A', 'Form Sent': '#6B7A8A', 'Form Submitted': '#2b4f7e', 'Interview Scheduled': '#6d3b8c',
	'Returned for Correction': '#B7651B', 'Provisionally Verified': '#3b7a8c', 'Provisionally Accepted': '#0f6b63', 'Fee Pending': '#8a5a00', 'Fee Paid': '#2F7D4F',
	'Admission Confirmed': '#2F7D4F', 'Enrolled': '#2F7D4F', 'Withdrawn': '#B42318', 'Cancelled': '#B42318', 'Rejected': '#B42318' };
const CAD_SECTIONS = [
	['overview', __('Overview'), 'grid'],
	['form', __('Admission form'), 'form'],
	['verification', __('Online verification'), 'check'],
	['fees', __('University Fee'), 'fee'],
	['reporting', __('Reporting & enrolment'), 'user'],
	['rounds', __('Rounds'), 'list'],
];
const CAD_ACTION = {
	send_form: { label: __('Send forms'), confirm: __('Send the admission form mail to every Allotted candidate of this round?') },
	await_form: { label: __('Send reminders'), confirm: __('Send the form reminder to every candidate of this round who has not submitted the admission form yet?') },
	assign_slots: { label: __('Assign slots'), confirm: __('Place candidates without an interview into this round\'s slots (rank order) and send the interview mail?') },
	send_fee_link: { label: __('Send fee links'), confirm: __('Send the fee payment link to every Provisionally Accepted candidate of this round?') },
	send_reporting_mail: { label: __('Send mails'), confirm: __('Send the reporting day mail to every candidate who has paid and has not had it yet?') },
	create_student: { label: __('Create students'), confirm: __('Create Student Master records for every Admission Confirmed candidate of this round?') },
};
const CAD_ICONS = {
	grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
	form: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>',
	check: '<path d="M20 6 9 17l-5-5"/>',
	fee: '<path d="M6 3h12"/><path d="M6 8h12"/><path d="m6 13 8.5 8"/><path d="M6 13h3a5 5 0 0 0 0-10"/>',
	user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
	list: '<path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M3 6h.01"/><path d="M3 12h.01"/><path d="M3 18h.01"/>',
	round: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4"/><path d="M8 2v4"/><path d="M3 10h18"/>',
};
const cad_icon = (k) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${CAD_ICONS[k] || ''}</svg>`;

frappe.pages['clat-admission-dashboard'].on_page_load = function (wrapper) {
	if (!document.getElementById('uod-font')) {
		$('head').append('<link id="uod-font" rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Merriweather:opsz,wght@18..144,300..900&display=swap">');
	}
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __('CLAT Admission Dashboard'), single_column: true });
	const go = __('Go to');
	page.add_inner_button(__('Candidates'), () => frappe.set_route('List', CAD_DT), go);
	page.add_inner_button(__('Rounds'), () => frappe.set_route('List', 'CLAT Admission Round'), go);
	page.add_inner_button(__('New Round'), () => frappe.new_doc('CLAT Admission Round'), go);
	page.add_inner_button(__('Payment Requests'), () =>
		frappe.set_route('List', 'SLCM Payment Request', { reference_doctype: CAD_DT }), go);
	page.add_inner_button(__('Mail Templates'), () => frappe.set_route('List', 'Email Template', { name: ['like', 'CLAT - %'] }), go);
	page.add_inner_button(__('Settings'), () => frappe.set_route('Form', 'CLAT Admission Settings'), go);
	wrapper.cad = new ClatAdmissionDashboard(page, wrapper);
};

frappe.pages['clat-admission-dashboard'].on_page_show = function (wrapper) {
	// Coming back from a form or list: refresh, the office may have changed records.
	if (wrapper.cad && wrapper.cad.data) wrapper.cad.load(wrapper.cad.filters);
};

class ClatAdmissionDashboard {
	constructor(page, wrapper) {
		this.page = page;
		this.$root = $(wrapper).find('.page-content');
		this.meta = null;
		this.data = null;
		this.funnel = null;
		this.filters = null;
		this.ms = {};
		this.tab = 'dash';
		this.section = this.read_pref(CAD_SECTION_KEY) || 'overview';
		this.render_shell();
		frappe.xcall(CAD_API + 'get_meta', {}, 'GET').then((meta) => {
			this.meta = meta;
			CAD_LIST_FILTERS.forEach(k => this.ms[k].set_options(meta.options[k] || []));
			const saved = this.read_saved() || {};
			// keep only values still offered (a removed round, or a saved UG/PG from before programmes)
			CAD_LIST_FILTERS.forEach(k => {
				const known = new Set((meta.options[k] || []).map(o => o.value));
				this.ms[k].set_value((saved[k] || []).filter(v => known.has(v)));
			});
			this.load(this.current_filters());
		}).catch(() => this.fail());
	}

	// ── helpers ────────────────────────────────────────────────────────────
	esc(v) { return frappe.utils.escape_html(v === null || v === undefined ? '' : String(v)); }
	n(v) { return v === null || v === undefined ? '—' : Number(v).toLocaleString('en-IN'); }
	money(v) { return format_currency(v || 0, 'INR', 0); }
	pct_txt(a, b) {
		if (!b) return '0%';
		const p = (a / b) * 100;
		return a && p < 0.1 ? '<0.1%' : `${Math.round(p * 10) / 10}%`;
	}
	fmt_date(d) { return d ? frappe.datetime.str_to_user(String(d).slice(0, 10)) : ''; }
	desk_link(dt, name) { return `/desk/${String(dt).toLowerCase().replace(/[^a-z0-9]+/g, '-')}/${encodeURIComponent(name)}`; }
	status_pill(s) { return s ? `<span class="cad-pill" style="--c:${CAD_STATUS_COLORS[s] || '#64748B'}">${this.esc(__(s))}</span>` : ''; }
	read_pref(k) { try { return localStorage.getItem(k) || null; } catch (e) { return null; } }
	save_pref(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }
	read_saved() { try { return JSON.parse(localStorage.getItem(CAD_STORE_KEY) || 'null'); } catch (e) { return null; } }
	// Dates are not remembered: the page always opens on "All time" (a CLAT cycle crosses a year end).
	save_filters(f) {
		const keep = {};
		CAD_LIST_FILTERS.forEach(k => { keep[k] = f[k] || []; });
		this.save_pref(CAD_STORE_KEY, JSON.stringify(keep));
	}
	card(key) { return (this.meta.cards || {})[key]; }
	val(key) { return ((this.data && this.data.cards) || {})[key] || { total: null, amount: null }; }
	info_html(text) {
		return text ? `<span class="cad-info" data-tip="${this.esc(text)}" title="${this.esc(text)}" tabindex="0" aria-label="${this.esc(text)}">i</span>` : '';
	}
	dot(tone) { return `<span class="cad-dot" style="--c:${CAD_TONES[tone] || CAD_TONES.neutral}"></span>`; }
	click_attrs(key, group) {
		return `data-card="${this.esc(key)}"${group ? ` data-group="${this.esc(JSON.stringify(group))}"` : ''} tabindex="0" role="button"`;
	}

	// ── layout ─────────────────────────────────────────────────────────────
	render_shell() {
		const ms = (k, label, ph) => `<div class="cad-f"><label>${label}</label><div class="cad-ms" id="cad-ms-${k}" data-placeholder="${ph}"></div></div>`;
		const panel = (id, title, sub, tools = '', body = `<div class="cad-panel-body" id="${id}"></div>`) => `
			<div class="cad-panel">
				<div class="cad-panel-head"><div><div class="cad-panel-title">${title}</div><div class="cad-panel-sub">${sub}</div></div>${tools}</div>
				${body}
			</div>`;
		this.$root.html(`
			<style>${CAD_CSS}</style>
			<div class="cad-root">
				<div class="cad-tabs" role="tablist">
					<button class="cad-tab is-on" data-tab="dash" role="tab">${__('Dashboard')}</button>
					<button class="cad-tab" data-tab="timeline" role="tab">${__('Timeline')}</button>
					<button class="cad-tab" data-tab="funnel" role="tab">${__('Admission Funnel')}</button>
				</div>
				<div class="cad-filters">
					<div class="cad-topbar">
						<div class="cad-presets">
							${[['month', __('This month')], ['last30', __('Last 30 days')], ['last90', __('Last 90 days')],
								['year', __('This year')], ['all', __('All time')]]
								.map(([k, l]) => `<button class="cad-preset" data-p="${k}">${l}</button>`).join('')}
						</div>
						<div class="cad-topbar-right">
							<span class="cad-muted" title="${__('Ignores every filter')}">${__('All-time candidates')}: <b id="cad-alltime">—</b></span>
							<span class="cad-muted" id="cad-sub"></span>
							<button class="btn btn-default btn-xs" id="cad-guide">ⓘ ${__('Card guide')}</button>
							<button class="btn btn-default btn-xs" id="cad-refresh">⟳ ${__('Refresh')}</button>
						</div>
					</div>
					<div class="cad-filter-row">
						<div class="cad-f"><label>${__('Allotted from')}</label><input type="date" id="cad-from"></div>
						<div class="cad-f"><label>${__('To')}</label><input type="date" id="cad-to"></div>
						${ms('rounds', __('Round'), __('All rounds'))}
						${ms('years', __('CLAT year'), __('All years'))}
						${ms('levels', __('Programme'), __('All programmes'))}
						${ms('categories', __('Allotted category'), __('All categories'))}
						${ms('genders', __('Gender'), __('All genders'))}
						${ms('statuses', __('Status'), __('All statuses'))}
						<div class="cad-f cad-f-btns">
							<button class="btn btn-primary btn-sm" id="cad-apply">${__('Apply')}</button>
							<button class="btn btn-default btn-sm" id="cad-reset">${__('Reset')}</button>
						</div>
					</div>
				</div>

				<div class="cad-pane" data-pane="dash">
					<div class="cad-mnav" id="cad-mnav" role="tablist" aria-label="${__('Stages')}">
						${CAD_SECTIONS.map(([k, l, ico]) => `<button class="cad-mtab" data-sec="${k}" role="tab">${cad_icon(ico)}<span>${l}</span></button>`).join('')}
					</div>
					<div id="cad-board"><div class="cad-skel-grid">${'<div class="cad-skel"></div>'.repeat(8)}</div></div>
				</div>

				<div class="cad-pane" data-pane="timeline" hidden>
					<div class="cad-panel">
						<div class="cad-panel-head"><div>
							<div class="cad-panel-title">${__('Candidate journey timeline')}</div>
							<div class="cad-panel-sub">${__('Every candidate matching the filters above · search, then click a name to open their timeline, allotment to enrolment')}</div>
						</div></div>
						<div class="cad-panel-body" id="cad-tl-list"></div>
					</div>
				</div>

				<div class="cad-pane" data-pane="funnel" hidden>
					${panel('cad-funbars', __('Admission funnel'), __('How many candidates reach each step · bar length = share of all candidates · click a step for its list'))}
					${panel('cad-by-round', __('Funnel by round'), __('The same steps for each round · % = share of the step before · click a number for its list'), '',
						'<div class="cad-table-scroll" id="cad-by-round"></div>')}
					${panel('cad-by-category', __('Funnel by allotted category'), __('Where each category stands · click a number for its list'), '',
						'<div class="cad-table-scroll" id="cad-by-category"></div>')}
					<div class="cad-grid-2">
						${panel('cad-pr-status', __('Where candidates are'), __('Current status · click a bar for the list'))}
						${panel('cad-pr-category', __('Who is joining'), __('Category, gender and hostel · click a bar for the list'))}
					</div>
					<div class="cad-grid-2">
						${panel('cad-pr-state', __('Home state'), __('Top 10 states from the admission form'))}
						${panel('cad-by-gender', __('Funnel by gender'), __('Each step split by gender'), '', '<div class="cad-table-scroll" id="cad-by-gender"></div>')}
					</div>
				</div>
			</div>
		`);

		const $c = this.$root;
		CAD_LIST_FILTERS.forEach(k => { this.ms[k] = this.make_multiselect($c.find(`#cad-ms-${k}`)); });
		$c.find('#cad-apply').on('click', () => this.load(this.current_filters()));
		$c.find('#cad-refresh').on('click', () => this.load(this.filters || this.current_filters()));
		$c.find('#cad-reset').on('click', () => {
			Object.values(this.ms).forEach(m => m.clear());
			$c.find('#cad-from, #cad-to').val('');
			this.load(this.current_filters());
		});
		// A preset is one click = the user is done choosing → apply at once.
		$c.find('.cad-preset').on('click', (e) => {
			const [f, t] = this.preset_range($(e.currentTarget).data('p'));
			$c.find('#cad-from').val(f || '');
			$c.find('#cad-to').val(t || '');
			this.load(this.current_filters());
		});
		$c.find('#cad-guide').on('click', () => this.open_guide());
		$c.find('.cad-tab').on('click', (e) => this.show_tab(String($(e.currentTarget).data('tab'))));
		$c.find('.cad-mtab').on('click', (e) => this.show_section(String($(e.currentTarget).data('sec'))));
		$(document).off('click.cad').on('click.cad', (e) => {
			if (!$(e.target).closest('.cad-ms').length) $('.cad-ms.open').removeClass('open');
		});
		// One delegated handler for every clickable number on the page.
		this.bind_cards($c);
		$c.on('click', '[data-act]', (e) => { e.stopPropagation(); this.run_action(String(e.currentTarget.dataset.act)); });
		$c.on('click', '[data-focus-round]', (e) => this.focus_round(String(e.currentTarget.dataset.focusRound)));
		$c.on('click', '[data-goto]', (e) => this.show_section(String(e.currentTarget.dataset.goto)));
		$c.on('click', '[data-money]', () => this.drill_money());
		$c.on('click', '.cad-retry', () => this.load(this.filters || this.current_filters()));
		this.mark_section();
	}

	bind_cards($scope) {
		const open = (el) => {
			const key = String(el.dataset.card);
			let group = null;
			try { group = el.dataset.group ? JSON.parse(el.dataset.group) : null; } catch (e) { group = null; }
			this.drill(key, group);
		};
		$scope.on('click', '[data-card]', (e) => {
			if ($(e.target).closest('.cad-info, [data-act]').length) return;
			e.stopPropagation();
			open(e.currentTarget);
		});
		$scope.on('keydown', '[data-card]', (e) => {
			if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(e.currentTarget); }
		});
	}

	preset_range(p) {
		const today = frappe.datetime.get_today();
		const d = frappe.datetime;
		if (p === 'month') return [d.month_start(), today];
		if (p === 'last30') return [d.add_days(today, -29), today];
		if (p === 'last90') return [d.add_days(today, -89), today];
		if (p === 'year') return [today.slice(0, 4) + '-01-01', today];
		return ['', ''];
	}
	current_filters() {
		const f = { from_date: this.$root.find('#cad-from').val() || null, to_date: this.$root.find('#cad-to').val() || null };
		CAD_LIST_FILTERS.forEach(k => { f[k] = this.ms[k].get_value(); });
		return f;
	}
	mark_preset() {
		const f = this.filters || {};
		let on = null;
		['month', 'last30', 'last90', 'year', 'all'].forEach(p => {
			const [a, b] = this.preset_range(p);
			if ((a || null) === (f.from_date || null) && (b || null) === (f.to_date || null)) on = p;
		});
		this.$root.find('.cad-preset').each((_i, el) => $(el).toggleClass('is-on', $(el).data('p') === on));
	}

	// Searchable multi-select with chips (same control as the Uniquad dashboard).
	make_multiselect($el) {
		const ph = $el.data('placeholder');
		let options = [];
		let value = [];
		$el.html(`<div class="cad-ms-box" tabindex="0" role="button"></div>
			<div class="cad-ms-panel">
				<div class="cad-ms-search"><input type="text" placeholder="${__('Search')}"></div>
				<div class="cad-ms-actions"><a data-a="all">${__('Select all')}</a><a data-a="none">${__('Clear')}</a></div>
				<div class="cad-ms-list"></div>
			</div>`);
		const $box = $el.find('.cad-ms-box');
		const $list = $el.find('.cad-ms-list');
		const $q = $el.find('.cad-ms-search input');
		const label_of = (v) => (options.find(o => o.value === v) || { label: v }).label;
		const draw_box = () => {
			if (!value.length) { $box.html(`<span class="cad-ms-ph">${this.esc(ph)}</span>`); return; }
			const chips = value.slice(0, 2).map(v => `<span class="cad-ms-chip"><span class="txt">${this.esc(label_of(v))}</span><span class="x" data-v="${this.esc(v)}">×</span></span>`).join('');
			$box.html(chips + (value.length > 2 ? `<span class="cad-ms-more">+${value.length - 2}</span>` : ''));
		};
		const draw_list = () => {
			const q = ($q.val() || '').toLowerCase();
			const shown = options.filter(o => !q || String(o.label).toLowerCase().includes(q));
			$list.html(shown.length ? shown.map(o => `<label class="cad-ms-opt"><input type="checkbox" value="${this.esc(o.value)}" ${value.includes(o.value) ? 'checked' : ''}> ${this.esc(o.label)}</label>`).join('')
				: `<div class="cad-empty">${__('No matches')}</div>`);
		};
		const toggle = () => {
			$('.cad-ms.open').not($el).removeClass('open');
			$el.toggleClass('open');
			if ($el.hasClass('open')) { draw_list(); $q.trigger('focus'); }
		};
		$box.on('click', (e) => {
			const $x = $(e.target).closest('.x');
			if ($x.length) {
				value = value.filter(v => v !== String($x.attr('data-v')));
				draw_box(); draw_list();
				e.stopPropagation();
				return;
			}
			toggle();
		});
		$box.on('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
		$el.on('keydown', (e) => { if (e.key === 'Escape') { $el.removeClass('open'); $box.trigger('focus'); } });
		$q.on('input', draw_list);
		$list.on('change', 'input', (e) => {
			const v = e.target.value;
			value = e.target.checked ? value.concat([v]) : value.filter(x => x !== v);
			draw_box();
		});
		$el.find('.cad-ms-actions a').on('click', (e) => {
			value = $(e.currentTarget).data('a') === 'all' ? options.map(o => o.value) : [];
			draw_box(); draw_list();
		});
		draw_box();
		return {
			set_options: (o) => { options = o || []; value = value.filter(v => options.some(x => x.value === v)); draw_box(); },
			set_value: (v) => { value = (v || []).filter(x => options.some(o => o.value === x)); draw_box(); },
			get_value: () => value.slice(),
			clear: () => { value = []; draw_box(); },
		};
	}

	// ── data ───────────────────────────────────────────────────────────────
	load(filters) {
		if (!this.meta) return;
		this.filters = filters;
		this.save_filters(filters);
		this.mark_preset();
		this.funnel = null;
		const req = (this._req = (this._req || 0) + 1);
		const $r = this.$root.find('.cad-root').addClass('cad-loading');
		frappe.xcall(CAD_API + 'get_dashboard', { filters: JSON.stringify(filters) }, 'GET').then((data) => {
			if (req !== this._req) return;   // a newer Apply is on its way
			this.data = data;
			$r.removeClass('cad-loading');
			this.$root.find('#cad-alltime').text(this.n(data.alltime));
			this.$root.find('#cad-sub').text(`${__('Updated')} ${data.updated}`);
			this.render_board();
			if (this.tab === 'timeline') this.render_timeline_tab();
			if (this.tab === 'funnel') this.render_funnel_tab();
		}).catch(() => { if (req === this._req) { $r.removeClass('cad-loading'); this.fail(); } });
	}

	fail() {
		this.$root.find('#cad-board').html(`<div class="cad-panel cad-empty">${__('Could not load the dashboard.')}
			<button class="btn btn-xs btn-default cad-retry">${__('Retry')}</button></div>`);
	}

	show_tab(tab) {
		this.tab = tab;
		this.$root.find('.cad-tab').each((_i, el) => $(el).toggleClass('is-on', $(el).data('tab') === tab));
		this.$root.find('.cad-pane').each((_i, el) => { el.hidden = $(el).data('pane') !== tab; });
		if (!this.data) return;
		if (tab === 'timeline') this.render_timeline_tab();
		if (tab === 'funnel') this.render_funnel_tab();
	}

	show_section(key) {
		if (!CAD_SECTIONS.some(s => s[0] === key)) key = 'overview';
		this.section = key;
		this.save_pref(CAD_SECTION_KEY, key);
		this.mark_section();
		if (this.tab !== 'dash') this.show_tab('dash');
		if (this.data) this.render_board();
	}
	mark_section() {
		this.$root.find('.cad-mtab').each((_i, el) => {
			const on = $(el).data('sec') === this.section;
			$(el).toggleClass('is-on', on).attr('aria-selected', on ? 'true' : 'false');
		});
	}

	focus_round(name) {
		this.ms.rounds.set_value([name]);
		this.show_section('overview');
		this.load(this.current_filters());
		window.scrollTo({ top: 0, behavior: 'smooth' });
	}

	// ── dashboard tab ──────────────────────────────────────────────────────
	render_board() {
		const html = {
			overview: () => this.overview_html(),
			rounds: () => this.rounds_html(),
		}[this.section] || (() => this.stage_html(this.section));
		this.$root.find('#cad-board').html(html());
	}

	section_title(title, note = '') {
		return `<div class="cad-section-title"><span>${this.esc(title)}</span>${note ? `<span class="cad-section-note">${note}</span>` : ''}</div>`;
	}

	tile_html(t) {
		const cards = t.cards.map(k => this.card(k)).filter(Boolean);
		const guide = cards.map(c => `${c.label}: ${c.guide}`).join('\n');
		const value = (c) => {
			const v = this.val(c.key);
			return t.money ? (v.total === null ? '—' : this.money(v.amount)) : this.n(v.total);
		};
		const sub = (c) => {
			const v = this.val(c.key);
			if (t.money) return `${this.n(v.total)} ${v.total === 1 ? __('candidate') : __('candidates')}`;
			return '';
		};
		if (cards.length === 1) {
			const c = cards[0];
			const live = c.tone === 'action' && this.val(c.key).total;
			return `<div class="cad-tile is-click" ${this.click_attrs(c.key)}>
				<div class="cad-tile-head"><span class="cad-tile-title">${this.esc(t.title)}</span>${this.info_html(guide)}</div>
				<div class="cad-kpi-value" style="${live ? `color:${CAD_TONES.action}` : ''}">${value(c)}</div>
				<div class="cad-kpi-sub">${this.esc(sub(c) || c.label)}</div>
			</div>`;
		}
		const halves = cards.map(c => {
			const live = c.tone === 'action' && this.val(c.key).total;
			const s = sub(c);
			return `<div class="cad-half is-click" ${this.click_attrs(c.key)}>
				<div class="cad-half-label">${this.dot(c.tone)}${this.esc(c.label)}${live ? `<span class="cad-flag">${__('Action')}</span>` : ''}</div>
				<div class="cad-kpi-value" style="${live ? `color:${CAD_TONES.action}` : ''}">${value(c)}</div>
				${s ? `<div class="cad-kpi-sub">${this.esc(s)}</div>` : ''}
			</div>`;
		}).join('');
		let tools = '';
		if (t.money) {
			tools = `<span class="cad-tile-tools">
				<span class="cad-money-total">${__('Collected')} <b>${this.money(this.val('fee_paid').amount)}</b></span>
				<button class="cad-link-btn" data-money="1">${__('Round-wise')} ›</button></span>`;
		}
		return `<div class="cad-tile${t.money ? ' is-money' : ''}">
			<div class="cad-tile-head"><span class="cad-tile-title">${this.esc(t.title)}${this.info_html(guide)}</span>${tools}</div>
			<div class="cad-halves" style="--n:${cards.length}">${halves}</div>
		</div>`;
	}

	tiles_html(sec) {
		const plain = sec.tiles.filter(t => !t.money);
		const money = sec.tiles.filter(t => t.money);
		return `${money.length ? `<div class="cad-tiles is-wide">${money.map(t => this.tile_html(t)).join('')}</div>` : ''}
			${plain.length ? `<div class="cad-tiles${money.length ? ' cad-mt' : ''}">${plain.map(t => this.tile_html(t)).join('')}</div>` : ''}`;
	}

	funnel_html() {
		const base = this.val('total').total;
		const html = this.meta.headline.map((key) => {
			const c = this.card(key);
			const v = this.val(key).total;
			const aside = key === 'closed' ? ' is-aside' : '';
			return `<div class="cad-kpi is-click${aside}" ${this.click_attrs(key)}>
				<div class="cad-kpi-top"><span class="cad-kpi-label">${['good', 'bad'].includes(c.tone) && key !== 'total' ? this.dot(c.tone) : ''}${this.esc(c.label)}</span>${this.info_html(c.guide)}</div>
				<div class="cad-kpi-value">${this.n(v)}<span class="cad-share">${this.pct_txt(v, base)}</span></div>
				<div class="cad-kpi-sub">${key === 'total' ? __('in the selected filters') : __('of all candidates')}</div>
			</div>`;
		}).join('');
		return `<div class="cad-section">${this.section_title(__('CLAT admission funnel'))}<div class="cad-headline">${html}</div></div>`;
	}

	actions_html(only = null) {
		const one = (this.filters.rounds || []).length === 1;
		const rows = this.meta.actions.filter(a => !only || only.has(a.card)).map((a) => {
			const c = this.card(a.card);
			const n = this.val(a.card).total || 0;
			if (!n) return '';
			const act = a.action && one && CAD_ACTION[a.action]
				? `<button class="btn btn-xs btn-primary cad-act" data-act="${this.esc(a.action)}">${this.esc(CAD_ACTION[a.action].label)}</button>` : '';
			return `<div class="cad-action is-click ${c.tone === 'action' ? 'is-urgent' : ''}" ${this.click_attrs(a.card)}>
				<span class="cad-count">${this.n(n)}</span>
				<div class="cad-action-text"><b>${this.esc(c.label)}</b><small>${this.esc(c.guide)}</small></div>
				<div class="cad-action-btns">${act}<span class="cad-go" aria-hidden="true">›</span></div>
			</div>`;
		}).join('');
		const hint = !one && this.meta.actions.some(a => a.action && this.val(a.card).total)
			? `<div class="cad-muted cad-panel-foot">${__('Pick one round in the Round filter to run these steps from here.')}</div>` : '';
		return `<div class="cad-panel">
			<div class="cad-panel-head"><div><div class="cad-panel-title">${__('Needs action')}</div>
				<div class="cad-panel-sub">${__('In process order · click a row for its list')}</div></div></div>
			${rows || `<div class="cad-ok">✓ ${__('Nothing needs action right now.')}</div>`}${hint}
		</div>`;
	}

	dates_html() {
		const d = this.data;
		const rows = (d.dates || []).map((x) => {
			const rel = x.passed ? __('done') : x.days === 0 ? __('today') : x.days === 1 ? __('tomorrow') : __('in {0} days', [x.days]);
			const cls = x.passed ? 'is-past' : x.days <= 2 ? 'is-soon' : '';
			return `<li class="${cls}"><span class="cad-tl-dot"></span>
				<div><b>${this.esc(x.label)}</b>${x.round ? `<small>${this.esc(x.round)}</small>` : ''}</div>
				<div class="cad-date">${this.esc(frappe.datetime.str_to_user(x.value).replace(/:\d{2}$/, ''))}<span>${this.esc(rel)}</span></div></li>`;
		}).join('');
		const pills = [d.phase ? `<span class="cad-pill" style="--c:#2b4f7e">${__('Now')}: ${this.esc(d.phase)}</span>` : ''].join('');
		return `<div class="cad-panel">
			<div class="cad-panel-head"><div><div class="cad-panel-title">${d.round ? __('Key dates') : __('Upcoming dates')}</div>
				<div class="cad-panel-sub">${d.round ? this.esc(d.round) : __('Active rounds in scope · pick one round for its full schedule')}</div></div>${pills}</div>
			<div class="cad-panel-body">${rows ? `<ul class="cad-dates">${rows}</ul>`
				: `<div class="cad-empty">${d.round ? __('No dates set. Open the round → Schedule → Fill Dates from D.') : __('No upcoming dates in Active rounds.')}</div>`}</div>
		</div>`;
	}

	rounds_snaps_html() {
		const rows = this.data.rounds || [];
		if (!rows.length) return '';
		const snaps = rows.map(r => {
			const g = { admission_round: r.name };
			return `<div class="cad-snap">
				<button class="cad-snap-head" data-focus-round="${this.esc(r.name)}" title="${__('Show only this round')}">
					<span class="cad-snap-ico">${cad_icon('round')}</span>
					<span class="cad-snap-name">${this.esc(r.name)}</span><span class="cad-snap-go" aria-hidden="true">›</span>
				</button>
				<div class="cad-snap-figs">
					<div class="cad-snap-fig is-click" ${this.click_attrs('total', g)}><b>${this.n(r.total)}</b><span>${__('Candidates')}</span></div>
					<div class="cad-snap-fig is-click" ${this.click_attrs('fee_paid', g)}><b>${this.n(r.fee_paid)}</b><span>${__('Fee paid')}</span></div>
				</div>
			</div>`;
		}).join('');
		return `<div class="cad-section">${this.section_title(__('Rounds'), __('click a number for its list, or a round name to focus on it'))}
			<div class="cad-snaps">${snaps}</div></div>`;
	}

	empty_html() {
		return this.val('total').total ? '' : `<div class="cad-panel cad-empty">${(this.filters.rounds || []).length
			? __('No candidates for these filters yet. Open the round and use Import Allotment List.')
			: __('No candidates for these filters. Create a round (Go to → New Round), then import the Consortium allotment list.')}</div>`;
	}

	overview_html() {
		const secs = this.meta.board.filter(s => s.key.startsWith('overview'));
		return `${this.empty_html()}
			<div class="cad-section">${this.section_title(secs[0].title)}<div class="cad-tiles is-ov">${secs[0].tiles.map(t => this.tile_html(t)).join('')}</div></div>
			<div class="cad-section">${this.section_title(secs[1].title)}${this.tiles_html(secs[1])}</div>
			${this.funnel_html()}
			<div class="cad-section cad-grid-2">${this.actions_html()}${this.dates_html()}</div>
			${this.rounds_snaps_html()}`;
	}

	stage_html(key) {
		const sec = this.meta.board.find(s => s.key === key);
		if (!sec) return '';
		const keys = new Set([].concat(...sec.tiles.map(t => t.cards)));
		const has_actions = this.meta.actions.some(a => keys.has(a.card));
		return `<div class="cad-section cad-mt0">${this.section_title(sec.title)}${this.tiles_html(sec)}</div>
			${has_actions ? `<div class="cad-section">${this.actions_html(keys)}</div>` : ''}`;
	}

	rounds_html() {
		const rows = this.data.rounds || [];
		const num = (v, key, r) => v ? `<a class="cad-st-num" ${this.click_attrs(key, { admission_round: r })}>${this.n(v)}</a>` : '<span class="cad-st-zero">0</span>';
		const date = (v) => v ? this.esc(this.fmt_date(v)) : '—';
		const body = rows.map(x => `<tr>
			<td class="cad-st-name"><button class="cad-cell-link" data-focus-round="${this.esc(x.name)}">${this.esc(x.name)}</button>
				<small class="cad-muted">${this.esc(x.clat_programme || '')} · ${this.esc(x.allotment_list || '')} ${__('list')}</small></td>
			<td>${this.status_pill(x.status === 'Active' ? '' : x.status) || `<span class="cad-pill" style="--c:${CAD_TONES.good}">${__('Active')}</span>`}</td>
			<td class="cad-st-n cad-st-tot">${num(x.total, 'total', x.name)}</td>
			<td class="cad-st-n">${num(x.form_submitted, 'form_submitted', x.name)}</td>
			<td class="cad-st-n">${num(x.verified, 'verified', x.name)}</td>
			<td class="cad-st-n">${num(x.fee_paid, 'fee_paid', x.name)}</td>
			<td class="cad-st-n">${num(x.student_created, 'student_created', x.name)}</td>
			<td class="cad-st-n">${num(x.closed, 'closed', x.name)}</td>
			<td class="cad-st-n">${this.esc(this.money(x.collected))}</td>
			<td>${date(x.fee_deadline)}</td><td>${date(x.reporting_date)}</td></tr>`).join('');
		return `<div class="cad-section cad-mt0">${this.section_title(__('All rounds') + ` (${rows.length})`, __('click a round to focus on it, or a number for its list'))}
			<div class="cad-st-panel cad-table-scroll">${rows.length ? `<table class="cad-st-table">
				<thead><tr><th class="cad-st-name">${__('Round')}</th><th>${__('Status')}</th><th class="cad-st-n cad-st-tot">${__('Candidates')}</th>
					<th class="cad-st-n">${__('Form submitted')}</th><th class="cad-st-n">${__('Verified')}</th><th class="cad-st-n">${__('Fee paid')}</th>
					<th class="cad-st-n">${__('Student created')}</th><th class="cad-st-n">${__('Closed')}</th><th class="cad-st-n">${__('Collected')}</th>
					<th>${__('Fee deadline')}</th><th>${__('Reporting')}</th></tr></thead>
				<tbody>${body}</tbody></table>` : `<div class="cad-empty">${__('No rounds for these filters.')}</div>`}</div></div>
			<div class="cad-section">${this.dates_html()}</div>`;
	}

	run_action(key) {
		const spec = CAD_ACTION[key];
		const round = (this.filters.rounds || []).length === 1 ? this.filters.rounds[0] : null;
		if (!spec || !round) return;
		frappe.confirm(spec.confirm, () => {
			const method = key === 'assign_slots' ? 'assign_interview_slots' : 'run_stage_action';
			const args = key === 'assign_slots' ? { send_mail: 1, reslot_missed: 1 } : { action: key };
			frappe.call({
				method: 'run_doc_method',
				args: { dt: 'CLAT Admission Round', dn: round, method, args: JSON.stringify(args) },
				freeze: true,
				freeze_message: __('Working...'),
			}).then((r) => {
				const m = r.message || {};
				if (m.queued) {
					frappe.msgprint(__('Running in the background for {0} candidates. You will get a notification when it is done.', [m.count]));
				} else if (m.message) {
					frappe.msgprint(this.esc(m.message));
				} else {
					const failed = (m.failed || []).map((x) => `<li><b>${this.esc(x.name)}</b>: ${this.esc(x.error)}</li>`).join('');
					const skipped = (m.skipped_slots || []).map((x) => `<li>${this.esc(x)}</li>`).join('');
					const done = key === 'assign_slots'
						? __('Assigned {0}. Waiting for a slot: {1}.', [m.assigned || 0, m.unassigned || 0])
							+ (skipped ? `<br><b>${__('Slots skipped')}:</b><ul>${skipped}</ul>` : '')
						: __('Done for {0}.', [m.done || 0]);
					frappe.msgprint({ title: __('Done'), indicator: failed ? 'orange' : 'green',
						message: done + (failed ? `<br>${__('Not done')}:<ul>${failed}</ul>` : '') });
				}
				this.load(this.filters);
			});
		});
	}

	// ── drilldown popup ────────────────────────────────────────────────────
	drill(key, group = null) {
		const c = this.card(key);
		if (!c) return;
		const scope = group ? Object.entries(group).map(([f, v]) => `${this.meta.groups[f] || f}: ${v || __('Not set')}`).join(' · ') : '';
		const d = new frappe.ui.Dialog({ title: c.label + (scope ? ` · ${scope}` : ''), size: 'extra-large' });
		d.$wrapper.find('.modal-dialog').addClass('cad-modal');
		d.$body.html(`<style>${CAD_CSS}</style><div class="cad-root cad-in-modal">
			<div class="cad-muted cad-dd-note">${this.esc(c.guide)} ${__('The filters above apply.')}</div>
			<div class="cad-dd-table"></div></div>`);
		this.server_table(d.$body.find('.cad-dd-table'), key, group ? { group } : {}, { export_name: c.label, dialog: d });
		d.show();
	}

	drill_money() {
		const d = new frappe.ui.Dialog({ title: __('University Fee, round-wise'), size: 'extra-large' });
		d.$wrapper.find('.modal-dialog').addClass('cad-modal');
		d.$body.html(`<style>${CAD_CSS}</style><div class="cad-root cad-in-modal"><div class="cad-empty">${__('Loading…')}</div></div>`);
		d.show();
		this.bind_cards(d.$body);
		frappe.xcall(CAD_API + 'get_money_by_round', { filters: JSON.stringify(this.filters) }, 'GET').then((rows) => {
			const cell = (r, key, money = true) => {
				const v = r[key];
				if (!v || !v.n) return '<span class="cad-st-zero">—</span>';
				return `<a class="cad-st-num" ${this.click_attrs(key, { admission_round: r.round })}>${money ? this.esc(this.money(v.amount)) : this.n(v.n)}</a>
					<small class="cad-muted"> · ${this.n(v.n)}</small>`;
			};
			const sum = (key) => rows.reduce((a, r) => a + ((r[key] || {}).amount || 0), 0);
			d.$body.find('.cad-root').html(rows.length ? `
				<div class="cad-mb-total">${__('Collected')} <b>${this.esc(this.money(sum('fee_paid')))}</b> · ${__('Still due')} <b>${this.esc(this.money(sum('fee_pending')))}</b> · ${__('Financial aid approved')} <b>${this.esc(this.money(sum('fa_approved')))}</b></div>
				<div class="cad-st-panel cad-table-scroll"><table class="cad-st-table">
					<thead><tr><th class="cad-st-name">${__('Round')}</th><th class="cad-st-n cad-st-tot">${__('Collected · payments')}</th>
						<th class="cad-st-n">${__('Still due · candidates')}</th><th class="cad-st-n">${__('Financial aid · candidates')}</th></tr></thead>
					<tbody>${rows.map(r => `<tr><td class="cad-st-name">${this.esc(r.round || __('Not set'))}</td>
						<td class="cad-st-n cad-st-tot">${cell(r, 'fee_paid')}</td><td class="cad-st-n">${cell(r, 'fee_pending')}</td>
						<td class="cad-st-n">${cell(r, 'fa_approved')}</td></tr>`).join('')}</tbody></table></div>`
				: `<div class="cad-empty">${__('No fee recorded for these filters.')}</div>`);
		}).catch(() => d.hide());
	}

	// Server-paged table: search, sort, page size, pager, export all, open in list.
	server_table($el, card, extra = {}, opts = {}) {
		const st = { search: '', sort: null, order: 'desc', page: 1, page_size: 50, route: null };
		$el.off();
		$el.html(`<div class="cad-tt">
			<div class="cad-tt-tools">
				<div class="cad-search"><input type="search" placeholder="${__('Search name, ID, email, admit card…')}"></div>
				<span class="cad-muted cad-tt-count"></span>
				<button class="btn btn-default btn-xs cad-tt-list">${__('Open in list')} ↗</button>
				<button class="btn btn-default btn-xs cad-tt-export">⬇ ${__('Export all (CSV)')}</button>
			</div>
			<div class="cad-table-scroll cad-tt-body"></div>
			<div class="cad-tt-pager"></div>
		</div>`);
		const $body = $el.find('.cad-tt-body');
		const args = () => ({ filters: JSON.stringify(this.filters), card, extra: JSON.stringify(extra), search: st.search,
			sort: st.sort || '', order: st.order, page: st.page, page_size: st.page_size });
		const fetch = () => {
			const req = (st.req = (st.req || 0) + 1);
			$body.addClass('cad-st-loading');
			frappe.xcall(CAD_API + 'get_table', args(), 'GET').then((r) => {
				if (req !== st.req) return;
				$body.removeClass('cad-st-loading');
				st.sort = r.sort; st.order = r.order; st.route = r.route;
				$el.find('.cad-tt-list').prop('hidden', !r.route);
				const from = r.total ? (r.page - 1) * r.page_size + 1 : 0;
				const to = Math.min(r.page * r.page_size, r.total);
				$el.find('.cad-tt-count').text(`${__('Rows')} ${this.n(from)}–${this.n(to)} ${__('of')} ${this.n(r.total)}`);
				$body.html(this.table_html(r));
				const pages = Math.max(1, Math.ceil(r.total / r.page_size));
				$el.find('.cad-tt-pager').html(`
					<label class="cad-muted">${__('Rows per page')} <select class="cad-ps">${[25, 50, 100, 250].map(n => `<option ${n === r.page_size ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
					<div class="cad-pages">
						<button class="cad-pg" data-g="1" ${r.page <= 1 ? 'disabled' : ''} aria-label="${__('First page')}">«</button>
						<button class="cad-pg" data-g="${r.page - 1}" ${r.page <= 1 ? 'disabled' : ''} aria-label="${__('Previous page')}">‹</button>
						<span class="cad-muted">${__('Page')} <b>${this.n(r.page)}</b> ${__('of')} ${this.n(pages)}</span>
						<button class="cad-pg" data-g="${r.page + 1}" ${r.page >= pages ? 'disabled' : ''} aria-label="${__('Next page')}">›</button>
						<button class="cad-pg" data-g="${pages}" ${r.page >= pages ? 'disabled' : ''} aria-label="${__('Last page')}">»</button>
					</div>`);
			}).catch(() => { if (req === st.req) $body.removeClass('cad-st-loading').html(`<div class="cad-empty">${__('Could not load the list.')}</div>`); });
		};
		let timer = null;
		$el.find('.cad-search input').on('input', (e) => {
			clearTimeout(timer);
			timer = setTimeout(() => { st.search = e.target.value; st.page = 1; fetch(); }, 300);
		});
		$el.on('click', 'th[data-sort]', (e) => {
			const f = String($(e.currentTarget).data('sort'));
			st.order = st.sort === f && st.order === 'desc' ? 'asc' : 'desc';
			st.sort = f; st.page = 1;
			fetch();
		});
		$el.on('click', '.cad-pg', (e) => { st.page = Number($(e.currentTarget).data('g')) || 1; fetch(); });
		$el.on('change', '.cad-ps', (e) => { st.page_size = Number(e.target.value) || 50; st.page = 1; fetch(); });
		$el.find('.cad-tt-export').on('click', () => {
			const q = $.param({ filters: JSON.stringify(this.filters), card, extra: JSON.stringify(extra), search: st.search, sort: st.sort || '', order: st.order });
			window.open(`/api/method/${CAD_API}export_table?${q}`);
		});
		$el.find('.cad-tt-list').on('click', () => {
			if (!st.route) return;
			if (opts.dialog) opts.dialog.hide();
			frappe.route_options = Object.assign({}, st.route);
			frappe.set_route('List', CAD_DT);
		});
		$el.on('click', '.cad-person', (e) => {
			if (e.ctrlKey || e.metaKey || e.button === 1) return;
			// Stop here too: Frappe's router follows any desk href that reaches the document.
			e.preventDefault();
			e.stopPropagation();
			this.open_timeline(String($(e.currentTarget).data('id')));
		});
		fetch();
	}

	table_html(r) {
		if (!r.rows.length) return `<div class="cad-empty">${__('Nothing here for these filters.')}</div>`;
		const head = r.columns.map(c => {
			const arrow = r.sort === c.field ? (r.order === 'asc' ? ' ▲' : ' ▼') : (c.sortable ? ' ↕' : '');
			return `<th ${c.sortable ? `data-sort="${c.field}"` : ''} class="${c.sortable ? 'is-sort' : ''}">${this.esc(c.label)}<span class="cad-arrow">${arrow}</span></th>`;
		}).join('');
		const cell = (row, c) => {
			const v = row[c.field];
			switch (c.type) {
				case 'id': return `<a class="cad-idlink" target="_blank" href="${this.desk_link(CAD_DT, v)}">${this.esc(v)} ↗</a>`;
				case 'person': return `<a class="cad-cand cad-person" data-id="${this.esc(row.name)}" href="${this.desk_link(CAD_DT, row.name)}">${this.esc(v || row.name)}</a>`;
				case 'status': return this.status_pill(v);
				case 'currency': return v ? `<span class="cad-num-cell">${this.esc(this.money(v))}</span>` : '';
				case 'int': return v ? `<span class="cad-num-cell">${this.n(v)}</span>` : '';
				case 'date': return this.esc(this.fmt_date(v));
				default: return `<span class="cad-trunc" title="${this.esc(v)}">${this.esc(v)}</span>`;
			}
		};
		const body = r.rows.map(row => `<tr>${r.columns.map(c => `<td>${cell(row, c)}</td>`).join('')}</tr>`).join('');
		return `<table class="cad-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
	}

	// ── timeline tab ───────────────────────────────────────────────────────
	render_timeline_tab() {
		this.server_table(this.$root.find('#cad-tl-list'), 'total', {}, { export_name: 'timeline' });
	}

	open_timeline(name) {
		const d = new frappe.ui.Dialog({ title: __('Timeline'), size: 'extra-large' });
		d.$wrapper.find('.modal-dialog').addClass('cad-modal');
		d.$body.html(`<style>${CAD_CSS}</style><div class="cad-root cad-in-modal"><div class="cad-empty">${__('Loading…')}</div></div>`);
		d.show();
		frappe.xcall(CAD_API + 'get_timeline', { name }, 'GET').then((t) => {
			d.$body.find('.cad-root').html(this.timeline_html(t));
			d.$body.on('click', '.cad-tlf', (e) => {
				const k = String($(e.currentTarget).data('k'));
				d.$body.find('.cad-tlf').removeClass('is-on');
				$(e.currentTarget).addClass('is-on');
				d.$body.find('.cad-tli').each((_i, el) => $(el).toggleClass('is-hidden', k !== 'all' && $(el).data('kind') !== k));
				d.$body.find('.cad-tlg').each((_i, el) => $(el).toggleClass('is-hidden', !$(el).find('.cad-tli:not(.is-hidden)').length));
			});
		}).catch(() => d.hide());
	}

	timeline_html(t) {
		const h = t.head || {};
		const c = CAD_STATUS_COLORS[h.status] || '#920c24';
		const initial = String(h.name || '?').trim().charAt(0).toUpperCase();
		const ids = [`<a class="cad-idlink" target="_blank" href="${this.desk_link(CAD_DT, h.id)}">${this.esc(h.id)} ↗</a>`,
			h.student ? `<a class="cad-idlink" target="_blank" href="${this.desk_link('Student Master', h.student)}">${this.esc(h.student)} ↗</a>` : ''].join(' ');
		const stats = [
			[__('CLAT rank'), h.rank ? this.n(h.rank) : '—', '#920c24'],
			[__('Days since allotment'), `${this.n(h.days)} ${__('days')}`, '#A16207'],
			[__('Verification'), h.verification || '—', h.verification === 'Verified' ? CAD_TONES.good : '#6B7A8A'],
			[__('University Fee'), h.fee_status || '—', h.fee_status === 'Paid' ? CAD_TONES.good : h.fee_status === 'Overdue' ? CAD_TONES.bad : '#6B7A8A'],
		].map(([l, v, col]) => `<div style="--c:${col}"><span>${l}</span><b>${this.esc(v)}</b></div>`).join('');
		const journey = (t.journey || []).map(s => `<div class="cad-step ${s.done ? 'is-done' : ''} ${s.bad ? 'is-bad' : ''}">
			<span class="cad-step-dot">${s.bad ? '✕' : s.done ? '✓' : ''}</span><span class="cad-step-l">${this.esc(s.label)}</span></div>`).join('');
		const kinds = {};
		(t.events || []).forEach(e => { kinds[e.kind] = (kinds[e.kind] || 0) + 1; });
		const filt = `<div class="cad-tlp-filter"><button class="cad-tlf is-on" data-k="all">${__('Everything')}<span>${(t.events || []).length}</span></button>
			${Object.keys(kinds).map(k => `<button class="cad-tlf" data-k="${this.esc(k)}"><span class="cad-dot" style="--c:${CAD_KIND_COLORS[k] || '#6B7A8A'}"></span>${this.esc(frappe.utils.to_title_case(k))}<span>${kinds[k]}</span></button>`).join('')}</div>`;
		const groups = {};
		(t.events || []).forEach(e => { (groups[e.when.slice(0, 10)] = groups[e.when.slice(0, 10)] || []).push(e); });
		const today = frappe.datetime.get_today();
		let today_drawn = false;
		const body = Object.keys(groups).sort().map(day => {
			let marker = '';
			if (!today_drawn && day > today) { marker = `<div class="cad-tl-today"><span>${__('Today')}</span></div>`; today_drawn = true; }
			const dt = frappe.datetime.str_to_obj(day);
			const items = groups[day].map(e => {
				const k = CAD_TONES[e.tone] || CAD_KIND_COLORS[e.kind] || '#6B7A8A';
				const time = e.when.slice(11, 16) !== '00:00' ? e.when.slice(11, 16) : '';
				return `<div class="cad-tli ${day > today ? 'is-future' : ''}" data-kind="${this.esc(e.kind)}" style="--k:${k}">
					<div class="cad-tli-time">${this.esc(time)}</div>
					<div class="cad-tli-card"><div class="cad-tli-top"><span class="cad-tli-kind">${this.esc(e.kind)}</span><span class="cad-tli-title">${this.esc(e.title)}</span></div>
						${e.meta ? `<div class="cad-tli-meta">${this.esc(e.meta)}</div>` : ''}</div></div>`;
			}).join('');
			return `${marker}<div class="cad-tlg"><div class="cad-tlg-date"><b>${dt.getDate()} ${dt.toLocaleString('en', { month: 'short' })}</b><span>${dt.getFullYear()}</span></div>
				<div class="cad-tlg-items">${items}</div></div>`;
		}).join('');
		return `<div class="cad-tlp-who"><div class="cad-tlp-avatar" style="--c:${c}">${this.esc(initial)}</div>
				<div><div class="cad-tlp-name">${this.esc(h.name || '—')} ${ids}</div>
				<div class="cad-tlp-pills">${this.status_pill(h.status)}<span class="cad-muted">${this.esc(h.round || '')}</span>
					${h.category ? `<span class="cad-muted">· ${this.esc(h.category)}</span>` : ''}${h.email ? `<span class="cad-muted">· ${this.esc(h.email)}</span>` : ''}</div></div>
			</div>
			<div class="cad-tlp-stats">${stats}</div>
			<div class="cad-journey">${journey}</div>
			${filt}
			<div class="cad-tlp-scroll">${body || `<div class="cad-empty">${__('No dated events recorded yet.')}</div>`}</div>`;
	}

	// ── funnel tab ─────────────────────────────────────────────────────────
	render_funnel_tab() {
		const $p = this.$root.find('[data-pane="funnel"]');
		if (this.funnel) { this.draw_funnel(); return; }
		$p.addClass('cad-st-loading');
		const req = this._req;
		frappe.xcall(CAD_API + 'get_funnel', { filters: JSON.stringify(this.filters) }, 'GET').then((f) => {
			if (req !== this._req) return;
			$p.removeClass('cad-st-loading');
			this.funnel = f;
			this.draw_funnel();
		}).catch(() => $p.removeClass('cad-st-loading'));
	}

	draw_funnel() {
		const f = this.funnel;
		const $c = this.$root;
		const total = this.val('total').total || 0;
		$c.find('#cad-funbars').html(f.steps.map(key => {
			const c = this.card(key);
			const v = this.val(key).total || 0;
			const w = total ? Math.max((100 * v) / total, v ? 1.5 : 0) : 0;
			return `<div class="cad-fun-row is-click" ${this.click_attrs(key)}>
				<span class="cad-fun-label">${this.esc(c.label)}</span>
				<span class="cad-fun-track"><i style="width:${w}%;${key === 'closed' ? `background:${CAD_TONES.bad}` : ''}"></i></span>
				<span class="cad-fun-n">${this.n(v)}</span><span class="cad-fun-pct">${this.pct_txt(v, total)}</span>
			</div>`;
		}).join(''));
		$c.find('#cad-by-round').html(this.split_table(f.by_round, 'admission_round', __('Round')));
		$c.find('#cad-by-category').html(this.split_table(f.by_category, 'allotted_category', __('Allotted category')));
		$c.find('#cad-by-gender').html(this.split_table(f.by_gender, 'gender', __('Gender')));
		const p = f.profile;
		$c.find('#cad-pr-status').html(this.bars(p.status, 'status', (v) => __(v)));
		$c.find('#cad-pr-category').html(
			`<div class="cad-bars-sub">${__('Category')}</div>${this.bars(p.category, 'category')}
			<div class="cad-bars-sub">${__('Gender')}</div>${this.bars(p.gender, 'gender')}
			<div class="cad-bars-sub">${__('Hostel required')}</div>${this.bars(p.hostel_required, 'hostel_required')}`);
		$c.find('#cad-pr-state').html(this.bars(p.state, 'state'));
	}

	split_table(data, field, label) {
		const steps = this.funnel.steps;
		const keys = Object.keys(data || {}).sort((a, b) => (data[b].total || 0) - (data[a].total || 0));
		if (!keys.length) return `<div class="cad-empty">${__('Nothing here for these filters.')}</div>`;
		const num = (k, step, prev) => {
			const v = data[k][step] || 0;
			const share = prev !== null && step !== 'closed' ? `<small class="cad-muted"> ${this.pct_txt(v, prev)}</small>` : '';
			return v ? `<a class="cad-st-num" ${this.click_attrs(step, { [field]: k })}>${this.n(v)}</a>${share}` : '<span class="cad-st-zero">0</span>';
		};
		const rows = keys.map(k => `<tr><td class="cad-st-name">${this.esc(k || __('Not set'))}</td>${steps.map((s, i) => {
			const prev = i && s !== 'closed' ? (data[k][steps[i - 1]] || 0) : null;
			return `<td class="cad-st-n${i === 0 ? ' cad-st-tot' : ''}">${num(k, s, prev)}</td>`;
		}).join('')}</tr>`).join('');
		return `<table class="cad-st-table"><thead><tr><th class="cad-st-name">${this.esc(label)}</th>
			${steps.map((s, i) => `<th class="cad-st-n${i === 0 ? ' cad-st-tot' : ''}">${this.esc(this.card(s).label)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>`;
	}

	bars(rows, field, label = null) {
		if (!rows || !rows.length) return `<div class="cad-empty">${__('No data')}</div>`;
		const max = Math.max(...rows.map(r => r.n), 1);
		return `<div class="cad-bars">${rows.map(r => `<div class="cad-bar-row is-click" ${this.click_attrs('total', { [field]: r.value })}>
			<span class="cad-bar-l" title="${this.esc(r.value)}">${this.esc(r.value ? (label ? label(r.value) : r.value) : __('Not set'))}</span>
			<span class="cad-bar-t"><i style="width:${(100 * r.n) / max}%;${field === 'status' ? `background:${CAD_STATUS_COLORS[r.value] || '#64748B'}` : ''}"></i></span>
			<span class="cad-bar-n">${this.n(r.n)}</span></div>`).join('')}</div>`;
	}

	// ── card guide ─────────────────────────────────────────────────────────
	open_guide() {
		if (!this.meta) return;
		const d = new frappe.ui.Dialog({ title: __('Card guide — what each number means'), size: 'extra-large' });
		const row = (k) => { const c = this.card(k); return c ? `<tr><th>${this.esc(c.label)}</th><td>${this.esc(c.guide)}</td></tr>` : ''; };
		const seen = new Set();
		const sections = [`<div class="cad-guide-sec">${__('CLAT admission funnel')}</div><table class="cad-guide">${this.meta.headline.map(k => { seen.add(k); return row(k); }).join('')}</table>`]
			.concat(this.meta.board.map(s => {
				const keys = [].concat(...s.tiles.map(t => t.cards)).filter(k => !seen.has(k) && seen.add(k));
				return keys.length ? `<div class="cad-guide-sec">${this.esc(s.title)}</div><table class="cad-guide">${keys.map(row).join('')}</table>` : '';
			}));
		d.$body.html(`<style>${CAD_CSS}</style><div class="cad-root cad-in-modal">
			<p class="cad-muted">${__('Every card counts CLAT candidates in that state right now, for the filters you applied, and only candidates you are allowed to see. The date range is the date the candidate was imported (allotted). Click any number for the list behind it; click a name for the candidate\'s timeline.')}</p>
			${sections.join('')}</div>`);
		d.show();
	}
}

// Same tokens and shapes as the Uniquad Overall Dashboard (UOD_CSS), prefixed cad-.
const CAD_CSS = `
.cad-root { --page:#f0f2f5; --bg:#ffffff; --bg-soft:#f8fafc; --border:#e2e8f0; --border-soft:#edf0f4; --text:#1f1a17;
	--text-2:#3b342f; --muted:#57504a; --head:#7a0a1e; --link:#920c24; --hover:#fbf1f3;
	--brand:#920c24; --brand-tint:#fbf1f3; --shadow:0 1px 2px rgba(31,26,23,.05), 0 2px 8px rgba(31,26,23,.04);
	--font:"Merriweather", Georgia, "Times New Roman", serif;
	color:var(--text); padding:18px 22px 48px; background:var(--page); min-height:100%; transition:opacity .15s; font-family:var(--font); }
:root[data-theme="dark"] .cad-root { --page:#151312; --bg:#1f1c1a; --bg-soft:#252220; --border:#35302d; --border-soft:#2c2826;
	--text:#f2eeea; --text-2:#d4cdc7; --muted:#a79f98; --head:#4d232b; --link:#f07a8e; --hover:#2a2220;
	--brand:#f07a8e; --brand-tint:#3a1c22; --shadow:none; }
.cad-root button, .cad-root input, .cad-root select, .cad-root table { font-family:var(--font); }
.modal-dialog.cad-modal .modal-title { font-family:"Merriweather", Georgia, serif; }
.cad-root.cad-in-modal { padding:0; background:transparent; min-height:0; }
.cad-root.cad-loading { opacity:.6; }
.cad-muted { color:var(--muted); font-size:12px; }
.cad-tabs { display:flex; gap:2px; margin-bottom:12px; border-bottom:1px solid var(--border); overflow-x:auto; }
.cad-tab { background:none; border:0; border-bottom:2px solid transparent; margin-bottom:-1px; padding:7px 16px; font-size:13px; font-weight:600; color:var(--muted); cursor:pointer; white-space:nowrap; }
.cad-tab:hover { color:var(--text); }
.cad-tab.is-on { color:var(--brand); border-bottom-color:var(--brand); }
.cad-pane[hidden] { display:none !important; }
.cad-filters { background:var(--bg); border:1px solid var(--border); border-radius:10px; padding:12px 16px 14px; margin-bottom:16px; box-shadow:var(--shadow); }
.cad-topbar { display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap; }
.cad-topbar-right { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.cad-topbar-right b { color:var(--text); }
.cad-presets { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; }
.cad-preset { border:1px solid var(--border); background:var(--bg-soft); color:var(--text-2); border-radius:20px; padding:3px 12px; font-size:12px; font-weight:600; cursor:pointer; }
.cad-preset:hover { border-color:var(--brand); color:var(--brand); }
.cad-preset.is-on { background:var(--brand); border-color:var(--brand); color:#fff; }
:root[data-theme="dark"] .cad-preset.is-on, :root[data-theme="dark"] #cad-apply { color:#1f1a17; }
.cad-filter-row { display:flex; flex-wrap:wrap; gap:10px; align-items:flex-end; }
.cad-f { display:flex; flex-direction:column; gap:3px; }
.cad-f label { font-size:10.5px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; margin:0; }
.cad-f input[type=date] { min-width:0; max-width:100%; box-sizing:border-box; height:32px; border:1px solid var(--border); border-radius:8px; padding:0 8px; font-size:12.5px; background:var(--bg); color:var(--text); }
.cad-f-btns { flex-direction:row; gap:6px; margin-left:auto; align-self:flex-end; }
#cad-apply { background:var(--brand); border-color:var(--brand); color:#fff; }
.cad-ms { position:relative; }
@media (min-width:1251px) { .cad-filter-row { flex-wrap:nowrap; } .cad-f:has(.cad-ms) { flex:1 1 0; min-width:0; } }
@media (max-width:1250px) { .cad-ms { width:160px; } }
@media (max-width:700px) { .cad-f:has(.cad-ms), .cad-f:has(input[type=date]) { flex:1 1 calc(50% - 10px); min-width:0; } .cad-ms, .cad-f input[type=date] { width:100%; } .cad-f-btns { margin-left:0; } }
.cad-ms-box { display:flex; flex-wrap:wrap; align-items:center; overflow:hidden; gap:4px; padding:3px 8px; border:1px solid var(--border); border-radius:8px; background:var(--bg); cursor:pointer; min-height:32px; }
.cad-ms-box:focus-visible, .cad-ms.open .cad-ms-box { outline:none; border-color:var(--brand); box-shadow:0 0 0 3px color-mix(in srgb, var(--brand) 18%, transparent); }
.cad-ms-ph { font-size:12.5px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; min-width:0; }
.cad-ms-chip { display:inline-flex; align-items:center; gap:4px; background:color-mix(in srgb, var(--brand) 12%, transparent); color:var(--text-2); border-radius:6px; padding:1px 5px 1px 7px; font-size:11px; font-weight:600; max-width:140px; }
.cad-ms-chip .txt { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.cad-ms-chip .x { cursor:pointer; opacity:.7; }
.cad-ms-more { font-size:11px; color:var(--muted); font-weight:600; }
.cad-ms-panel { display:none; position:absolute; top:calc(100% + 4px); left:0; z-index:60; background:var(--bg); border:1px solid var(--border); border-radius:10px;
	box-shadow:0 10px 24px -8px rgba(16,24,40,.25); width:max(100%,270px); max-width:min(360px,90vw); max-height:300px; overflow-y:auto; }
.cad-ms.open .cad-ms-panel { display:block; }
.cad-ms-search { position:sticky; top:0; background:var(--bg); padding:6px; border-bottom:1px solid var(--border-soft); }
.cad-ms-search input { width:100%; padding:5px 8px; border:1px solid var(--border); border-radius:6px; font-size:12px; background:var(--bg); color:var(--text); }
.cad-ms-actions { display:flex; justify-content:space-between; padding:5px 8px; border-bottom:1px solid var(--border-soft); font-size:11px; }
.cad-ms-actions a { color:var(--link); cursor:pointer; font-weight:600; }
.cad-f .cad-ms-opt { display:flex; gap:8px; padding:6px 10px; cursor:pointer; margin:0; text-transform:none; letter-spacing:0; font-size:12.5px; font-weight:400; color:var(--text); align-items:center; }
.cad-ms-opt:hover { background:var(--hover); }
.cad-empty { padding:14px; font-size:12px; color:var(--muted); text-align:center; }
/* stage tabs */
.cad-mnav { display:flex; gap:4px; overflow-x:auto; border-bottom:1px solid var(--border); margin-bottom:4px; scrollbar-width:thin; }
.cad-mtab { display:inline-flex; align-items:center; gap:7px; background:none; border:0; border-bottom:2px solid transparent; margin-bottom:-1px;
	padding:8px 12px; font-size:13px; font-weight:600; color:var(--text-2); cursor:pointer; white-space:nowrap; }
.cad-mtab svg { width:15px; height:15px; color:var(--muted); }
.cad-mtab:hover { color:var(--brand); }
.cad-mtab.is-on { color:var(--brand); border-bottom-color:var(--brand); background:linear-gradient(to top, var(--brand-tint), transparent); }
.cad-mtab.is-on svg { color:var(--brand); }
.cad-mtab:focus-visible { outline:2px solid var(--brand); outline-offset:-2px; }
/* cards */
.cad-section { margin-top:22px; }
.cad-section.cad-mt0 { margin-top:14px; }
.cad-section-title { display:flex; align-items:center; gap:10px; font-size:11px; font-weight:700; color:var(--text-2); text-transform:uppercase; letter-spacing:.06em; margin:0 2px 10px; }
.cad-section-title::after { content:''; flex:1; border-top:1px solid var(--border); }
.cad-section-note { text-transform:none; letter-spacing:0; font-weight:500; color:var(--muted); order:2; }
.cad-headline { display:grid; grid-template-columns:repeat(7, minmax(0,1fr)); column-gap:18px; row-gap:12px; }
.cad-headline .cad-kpi:not(:last-child)::after { content:'›'; position:absolute; right:-14px; top:30px; width:10px; text-align:center; font-size:20px; line-height:1; color:var(--muted); pointer-events:none; }
.cad-headline .cad-kpi:has(+ .is-aside)::after { display:none; }
.cad-kpi, .cad-tile { position:relative; background:var(--bg); border:1px solid var(--border); border-radius:12px; box-shadow:var(--shadow); min-width:0; transition:border-color .15s, box-shadow .15s, transform .15s; }
.cad-kpi { padding:14px 16px 12px; display:flex; flex-direction:column; gap:6px; }
.cad-root .is-click { cursor:pointer; }
.cad-kpi.is-click:hover, .cad-tile.is-click:hover, .cad-tile:has(.cad-half.is-click:hover) { border-color:color-mix(in srgb, var(--brand) 45%, var(--border)); box-shadow:0 4px 14px -6px rgba(31,26,23,.18); transform:translateY(-1px); }
@media (prefers-reduced-motion:reduce) { .cad-kpi, .cad-tile { transition:none; transform:none !important; } }
.cad-root [data-card]:focus-visible { outline:none; box-shadow:0 0 0 2px var(--brand); }
.cad-kpi-top, .cad-tile-head { display:flex; align-items:center; justify-content:space-between; gap:8px; min-width:0; }
.cad-kpi-label, .cad-tile-title { font-size:13.5px; font-weight:650; color:var(--text); display:flex; align-items:center; min-width:0; line-height:1.3; }
.cad-tile-title .cad-info { margin-left:8px; }
.cad-kpi-value { font-size:28px; font-weight:700; letter-spacing:-.02em; line-height:1.15; color:var(--text); font-variant-numeric:tabular-nums; display:flex; align-items:center; flex-wrap:wrap; }
.cad-share { font-size:11.5px; font-weight:600; color:var(--text-2); background:var(--bg-soft); border:1px solid var(--border); border-radius:20px; padding:1px 8px; margin-left:10px; letter-spacing:0; }
.cad-kpi-sub { font-size:12px; color:var(--muted); }
.cad-dot { display:inline-block; flex:none; width:8px; height:8px; border-radius:50%; background:var(--c); margin-right:7px; vertical-align:1px; }
.cad-info { flex:none; display:inline-grid; place-items:center; width:16px; height:16px; border-radius:50%; border:1px solid var(--border); color:var(--muted); font-size:10px; font-style:italic; font-family:Georgia, serif; cursor:help; }
.cad-tiles { display:grid; grid-template-columns:repeat(auto-fill, minmax(280px, 1fr)); gap:12px; }
.cad-tiles.cad-mt { margin-top:12px; }
.cad-tiles.is-ov { grid-template-columns:repeat(4, minmax(0,1fr)); }
.cad-tiles.is-wide { grid-template-columns:minmax(0,1fr); }
.cad-tile { padding:14px 16px 12px; display:flex; flex-direction:column; gap:6px; }
.cad-tile.is-money .cad-kpi-value { font-size:26px; }
.cad-halves { display:grid; grid-template-columns:repeat(var(--n, 2), minmax(0,1fr)); }
.cad-half { padding:2px 10px 2px 0; border-radius:6px; display:flex; flex-direction:column; gap:4px; min-width:0; }
.cad-half + .cad-half { border-left:1px solid var(--border-soft); padding-left:18px; }
.cad-half.is-click:hover .cad-kpi-value { color:var(--link) !important; }
.cad-half-label { font-size:12.5px; font-weight:600; color:var(--text); display:block; line-height:1.35; }
.cad-flag { display:inline-block; margin-left:6px; font-size:9.5px; font-weight:700; color:#B7651B; border:1px solid #B7651B; border-radius:3px; padding:0 4px; text-transform:uppercase; letter-spacing:.04em; vertical-align:1px; }
.cad-tile-tools { display:flex; align-items:center; gap:12px; flex-wrap:wrap; justify-content:flex-end; }
.cad-money-total { font-size:12px; color:var(--muted); }
.cad-money-total b { font-size:14px; color:var(--text); margin-left:4px; font-variant-numeric:tabular-nums; }
.cad-link-btn { border:1px solid color-mix(in srgb, var(--brand) 35%, var(--border)); background:var(--brand-tint); color:var(--brand); border-radius:20px; padding:3px 12px; font-size:12px; font-weight:600; cursor:pointer; }
.cad-link-btn:hover { background:var(--brand); color:#fff; }
:root[data-theme="dark"] .cad-link-btn:hover { color:#1f1a17; }
/* round snapshots */
.cad-snaps { display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:12px; }
.cad-snap { background:var(--bg); border:1px solid var(--border); border-radius:12px; box-shadow:var(--shadow); display:flex; flex-direction:column; min-width:0; }
.cad-snap-head { display:flex; align-items:center; gap:10px; width:100%; background:none; border:0; border-bottom:1px solid var(--border-soft); padding:11px 14px; cursor:pointer; text-align:left; color:var(--text); border-radius:12px 12px 0 0; }
.cad-snap-head:hover { background:var(--brand-tint); }
.cad-snap-head:hover .cad-snap-go { transform:translateX(3px); color:var(--brand); }
.cad-snap-head:focus-visible { outline:none; box-shadow:inset 0 0 0 2px var(--brand); }
.cad-snap-ico { flex:none; width:28px; height:28px; padding:6px; border-radius:8px; color:var(--brand); background:var(--brand-tint); display:inline-flex; }
.cad-snap-ico svg { width:100%; height:100%; }
.cad-snap-name { flex:1; font-size:13px; font-weight:700; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.cad-snap-go { font-size:18px; color:var(--muted); transition:transform .15s, color .15s; }
.cad-snap-figs { display:grid; grid-template-columns:1fr 1fr; }
.cad-snap-fig { display:flex; flex-direction:column; gap:2px; padding:10px 14px 12px; min-width:0; }
.cad-snap-fig + .cad-snap-fig { border-left:1px solid var(--border-soft); }
.cad-snap-fig b { font-size:20px; color:var(--text); font-variant-numeric:tabular-nums; line-height:1.2; }
.cad-snap-fig span { font-size:11.5px; color:var(--muted); }
.cad-snap-fig.is-click:hover b { color:var(--link); }
/* panels */
.cad-panel { background:var(--bg); border:1px solid var(--border); border-radius:10px; box-shadow:var(--shadow); margin-bottom:16px; min-width:0; }
.cad-panel-head { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; flex-wrap:wrap; padding:12px 14px; border-bottom:1px solid var(--border-soft); }
.cad-panel-title { font-size:14px; font-weight:700; color:var(--text); }
.cad-panel-sub { font-size:11.5px; color:var(--muted); margin-top:2px; }
.cad-panel-body { padding:14px; transition:opacity .15s; }
.cad-panel-foot { padding:10px 14px; border-top:1px solid var(--border-soft); background:var(--bg-soft); border-radius:0 0 10px 10px; }
.cad-grid-2 { display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:12px; align-items:start; }
.cad-grid-2 > .cad-panel { margin-bottom:0; }
.cad-pane[data-pane="funnel"] .cad-grid-2 { margin-bottom:16px; }
.cad-st-loading { opacity:.55; }
.cad-pill { display:inline-flex; align-items:center; font-size:11.5px; font-weight:600; border-radius:20px; padding:1px 9px; white-space:nowrap;
	color:var(--c); background:color-mix(in srgb, var(--c) 11%, transparent); border:1px solid color-mix(in srgb, var(--c) 28%, transparent); }
/* needs action */
.cad-action { display:grid; grid-template-columns:52px minmax(0,1fr) auto; gap:12px; align-items:center; padding:10px 14px; border-top:1px solid var(--border-soft); }
.cad-panel-head + .cad-action { border-top:0; }
.cad-action:hover { background:var(--hover); }
.cad-count { display:inline-flex; align-items:center; justify-content:center; min-width:44px; height:32px; border-radius:8px; background:var(--bg-soft); border:1px solid var(--border); font-weight:700; font-size:15px; font-variant-numeric:tabular-nums; }
.cad-action.is-urgent .cad-count { background:#B7651B; border-color:#B7651B; color:#fff; }
.cad-action-text b { display:block; font-weight:650; font-size:13px; }
.cad-action-text small { color:var(--muted); font-size:12px; }
.cad-action-btns { display:flex; gap:8px; align-items:center; }
.cad-act { background:var(--brand) !important; border-color:var(--brand) !important; color:#fff !important; }
.cad-go { font-size:18px; color:var(--muted); }
.cad-ok { padding:16px 14px; color:${CAD_TONES.good}; font-weight:600; }
/* dates */
.cad-dates { list-style:none; margin:0; padding:0; }
.cad-dates li { display:grid; grid-template-columns:14px minmax(0,1fr) auto; gap:10px; align-items:start; padding:7px 0; border-top:1px dashed var(--border); }
.cad-dates li:first-child { border-top:0; }
.cad-dates b { font-size:13px; font-weight:600; }
.cad-dates small { display:block; color:var(--muted); font-size:11.5px; }
.cad-tl-dot { width:10px; height:10px; border-radius:50%; margin-top:4px; background:color-mix(in srgb, var(--brand) 55%, #fff); }
.cad-dates li.is-past { color:var(--muted); }
.cad-dates li.is-past .cad-tl-dot { background:var(--border); }
.cad-dates li.is-soon .cad-tl-dot { background:var(--brand); }
.cad-date { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; font-size:12.5px; }
.cad-date span { display:block; font-size:11.5px; color:var(--muted); }
.cad-dates li.is-soon .cad-date span { color:var(--brand); font-weight:600; }
/* status-style tables */
.cad-table-scroll { overflow-x:auto; position:relative; }
.cad-st-panel { width:100%; background:var(--bg); border:1px solid var(--border); border-radius:12px; box-shadow:var(--shadow); }
.cad-st-table { width:100%; border-collapse:separate; border-spacing:0; font-size:13px; }
.cad-st-table th { background:var(--bg-soft); color:var(--muted); font-size:10.5px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; padding:11px 16px; border-bottom:1px solid var(--border); text-align:left; vertical-align:bottom; line-height:1.35; }
.cad-st-table td { padding:10px 16px; border-bottom:1px solid var(--border-soft); color:var(--text); white-space:nowrap; vertical-align:middle; }
.cad-st-table tbody tr:last-child td { border-bottom:0; }
.cad-st-table tbody tr:hover td { background:var(--hover); }
.cad-st-table .cad-st-name { position:sticky; left:0; z-index:1; background:var(--bg); min-width:200px; font-weight:600; }
.cad-st-table th.cad-st-name { background:var(--bg-soft); z-index:2; }
.cad-st-table td.cad-st-name small { display:block; font-weight:400; }
.cad-st-table .cad-st-n { text-align:right; font-variant-numeric:tabular-nums; }
.cad-st-table .cad-st-tot { background:color-mix(in srgb, var(--bg-soft) 70%, var(--bg)); font-weight:700; border-left:1px solid var(--border-soft); }
.cad-st-num { color:var(--text); font-weight:600; cursor:pointer; text-decoration:none; border-radius:6px; padding:2px 7px; margin:-2px -7px; }
.cad-st-num:hover, .cad-st-num:focus-visible { background:var(--brand-tint); color:var(--link); text-decoration:none; outline:none; }
.cad-st-zero { color:var(--muted); opacity:.45; }
.cad-cell-link { font:inherit; border:0; background:none; padding:0; font-weight:600; color:var(--text); cursor:pointer; text-align:left; }
.cad-cell-link:hover { color:var(--link); text-decoration:underline; }
.cad-mb-total { font-size:12.5px; color:var(--muted); margin-bottom:10px; }
.cad-mb-total b { color:var(--text); font-size:14px; }
/* funnel tab */
.cad-fun-row { display:grid; grid-template-columns:190px minmax(0,1fr) 60px 64px; gap:12px; align-items:center; padding:6px 4px; border-radius:6px; }
.cad-fun-row:hover { background:var(--hover); }
.cad-fun-label { font-size:13px; font-weight:600; }
.cad-fun-track { display:block; height:22px; border-radius:6px; background:var(--bg-soft); border:1px solid var(--border-soft); overflow:hidden; }
.cad-fun-track i { display:block; height:100%; background:var(--brand); opacity:.88; }
.cad-fun-n { text-align:right; font-weight:700; font-variant-numeric:tabular-nums; }
.cad-fun-pct { text-align:right; color:var(--muted); font-variant-numeric:tabular-nums; font-size:12px; }
.cad-bars { display:flex; flex-direction:column; gap:4px; }
.cad-bars-sub { font-size:10.5px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; color:var(--muted); margin:10px 0 4px; }
.cad-bars-sub:first-child { margin-top:0; }
.cad-bar-row { display:grid; grid-template-columns:150px minmax(0,1fr) 44px; gap:10px; align-items:center; padding:3px 4px; border-radius:6px; font-size:12.5px; }
.cad-bar-row:hover { background:var(--hover); }
.cad-bar-l { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.cad-bar-t { height:10px; border-radius:5px; background:var(--bg-soft); overflow:hidden; }
.cad-bar-t i { display:block; height:100%; background:var(--brand); border-radius:5px; }
.cad-bar-n { text-align:right; font-weight:600; font-variant-numeric:tabular-nums; }
/* drilldown table */
.cad-dd-note { margin-bottom:10px; }
.cad-tt-tools { display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:10px; }
.cad-tt-tools .cad-tt-count { margin-left:auto; }
.cad-search input { height:30px; width:280px; max-width:100%; border:1px solid var(--border); border-radius:8px; padding:0 10px; font-size:12.5px; background:var(--bg); color:var(--text); }
.cad-tt-list[hidden] { display:none; }
.cad-tt-body { max-height:60vh; overflow:auto; border:1px solid var(--border); border-radius:8px; }
.cad-table { width:100%; border-collapse:collapse; font-size:12.5px; }
.cad-table th { background:var(--head); color:#fff; font-weight:600; text-align:left; padding:8px 10px; white-space:nowrap; position:sticky; top:0; z-index:1; }
.cad-table th.is-sort { cursor:pointer; }
.cad-arrow { opacity:.7; font-size:10px; }
.cad-table td { padding:8px 10px; border-bottom:1px solid var(--border-soft); color:var(--text); vertical-align:middle; white-space:nowrap; }
.cad-table tbody tr:hover td { background:var(--hover); }
.cad-trunc { display:inline-block; max-width:240px; overflow:hidden; text-overflow:ellipsis; vertical-align:bottom; }
.cad-num-cell { font-variant-numeric:tabular-nums; }
.cad-idlink, .cad-cand { color:var(--link); font-weight:600; }
.cad-tt-pager { display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap; margin-top:10px; }
.cad-ps { border:1px solid var(--border); border-radius:6px; background:var(--bg); color:var(--text); }
.cad-pages { display:flex; align-items:center; gap:6px; }
.cad-pg { border:1px solid var(--border); background:var(--bg); color:var(--text); border-radius:6px; width:28px; height:26px; cursor:pointer; }
.cad-pg:disabled { opacity:.4; cursor:default; }
/* timeline popup */
.cad-tlp-who { display:flex; gap:14px; align-items:center; margin-bottom:14px; }
.cad-tlp-avatar { flex:none; width:46px; height:46px; border-radius:50%; display:grid; place-items:center; font-size:20px; font-weight:700; color:#fff; background:var(--c); }
.cad-tlp-name { font-size:17px; font-weight:700; display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
.cad-tlp-name .cad-idlink { font-size:12.5px; }
.cad-tlp-pills { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-top:4px; }
.cad-tlp-stats { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:10px; margin-bottom:14px; }
.cad-tlp-stats > div { border:1px solid var(--border); border-left:3px solid var(--c); border-radius:8px; padding:8px 12px; background:var(--bg); }
.cad-tlp-stats span { display:block; font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }
.cad-tlp-stats b { font-size:15px; }
.cad-journey { display:flex; gap:0; margin:4px 0 16px; overflow-x:auto; }
.cad-step { flex:1; min-width:100px; display:flex; flex-direction:column; align-items:center; gap:6px; position:relative; text-align:center; }
.cad-step::before { content:''; position:absolute; top:12px; left:-50%; right:50%; height:2px; background:var(--border); }
.cad-step:first-child::before { display:none; }
.cad-step.is-done::before { background:${CAD_TONES.good}; }
.cad-step-dot { width:26px; height:26px; border-radius:50%; display:grid; place-items:center; font-size:12px; font-weight:700; background:var(--bg); border:2px solid var(--border); color:#fff; position:relative; }
.cad-step.is-done .cad-step-dot { background:${CAD_TONES.good}; border-color:${CAD_TONES.good}; }
.cad-step.is-bad .cad-step-dot { background:${CAD_TONES.bad}; border-color:${CAD_TONES.bad}; }
.cad-step-l { font-size:11.5px; color:var(--text-2); }
.cad-tlp-filter { display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px; }
.cad-tlf { display:inline-flex; align-items:center; gap:6px; border:1px solid var(--border); background:var(--bg-soft); color:var(--text-2); border-radius:20px; padding:3px 10px; font-size:12px; font-weight:600; cursor:pointer; }
.cad-tlf span:last-child { color:var(--muted); font-weight:500; }
.cad-tlf.is-on { border-color:var(--brand); color:var(--brand); background:var(--brand-tint); }
.cad-tlp-scroll { max-height:52vh; overflow:auto; padding-right:6px; }
.cad-tlg { display:grid; grid-template-columns:70px minmax(0,1fr); gap:12px; margin-bottom:12px; }
.cad-tlg.is-hidden, .cad-tli.is-hidden { display:none; }
.cad-tlg-date b { display:block; font-size:13px; }
.cad-tlg-date span { font-size:11px; color:var(--muted); }
.cad-tlg-items { display:flex; flex-direction:column; gap:6px; border-left:2px solid var(--border); padding-left:12px; }
.cad-tli { display:grid; grid-template-columns:44px minmax(0,1fr); gap:8px; }
.cad-tli.is-future { opacity:.7; }
.cad-tli-time { font-size:11.5px; color:var(--muted); padding-top:8px; font-variant-numeric:tabular-nums; }
.cad-tli-card { border:1px solid var(--border); border-left:3px solid var(--k); border-radius:8px; padding:7px 10px; background:var(--bg); }
.cad-tli-top { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.cad-tli-kind { font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; color:var(--k); }
.cad-tli-title { font-size:13px; font-weight:600; }
.cad-tli-meta { font-size:12px; color:var(--muted); margin-top:2px; white-space:pre-wrap; }
.cad-tl-today { display:flex; align-items:center; gap:8px; margin:6px 0 12px; color:var(--brand); font-size:11px; font-weight:700; text-transform:uppercase; }
.cad-tl-today::after { content:''; flex:1; border-top:1px dashed var(--brand); }
/* card guide */
.cad-guide-sec { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.06em; color:var(--brand); margin:16px 0 6px; }
.cad-guide { width:100%; border-collapse:collapse; font-size:12.5px; }
.cad-guide th { width:240px; text-align:left; vertical-align:top; padding:6px 10px; border-bottom:1px solid var(--border-soft); }
.cad-guide td { padding:6px 10px; border-bottom:1px solid var(--border-soft); color:var(--text-2); }
/* skeleton */
.cad-skel-grid { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:12px; margin-top:20px; }
.cad-skel { height:110px; border-radius:12px; background:linear-gradient(90deg, var(--bg-soft), var(--border-soft), var(--bg-soft)); background-size:200% 100%; animation:cad-sh 1.2s infinite linear; }
@keyframes cad-sh { from { background-position:200% 0; } to { background-position:-200% 0; } }
@media (prefers-reduced-motion:reduce) { .cad-skel { animation:none; } }
/* responsive */
@media (max-width:1250px) { .cad-headline { grid-template-columns:repeat(4, minmax(0,1fr)); } .cad-headline .cad-kpi::after { display:none; }
	.cad-tiles.is-ov { grid-template-columns:repeat(2, minmax(0,1fr)); } }
@media (max-width:900px) { .cad-grid-2 { grid-template-columns:minmax(0,1fr); } .cad-grid-2 > .cad-panel + .cad-panel { margin-top:4px; }
	.cad-tlp-stats { grid-template-columns:repeat(2, minmax(0,1fr)); } }
@media (max-width:700px) { .cad-root { padding:12px 16px 40px; } .cad-headline { grid-template-columns:repeat(2, minmax(0,1fr)); }
	.cad-tiles.is-ov, .cad-skel-grid { grid-template-columns:minmax(0,1fr); }
	.cad-tile.is-money .cad-halves { grid-template-columns:minmax(0,1fr); }
	.cad-tile.is-money .cad-half + .cad-half { border-left:0; padding-left:0; border-top:1px solid var(--border-soft); padding-top:10px; margin-top:6px; }
	.cad-fun-row { grid-template-columns:110px minmax(0,1fr) 40px 50px; gap:8px; }
	.cad-bar-row { grid-template-columns:100px minmax(0,1fr) 36px; }
	.cad-action { grid-template-columns:52px minmax(0,1fr); } .cad-action-btns { grid-column:2; } .cad-action-btns:not(:has(.cad-act)) { display:none; }
	.cad-tt-tools .cad-tt-count { margin-left:0; width:100%; } .cad-search, .cad-search input { width:100%; } }
`;
