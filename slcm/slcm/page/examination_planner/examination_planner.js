// Exam Plan page: one exam plan as a workspace (see examination_planner.py).
// Overview and Courses show every course's status and next step; the other
// sections are the original five steps. Only the plan's team sees a plan when
// Examination Settings › Exam Planner Access is on.
frappe.pages['examination-planner'].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __('Exam Plan'), single_column: true });
	$(wrapper).addClass('er-theme');
	if (!document.getElementById('er-theme-font')) {
		$('head').append(
			'<link id="er-theme-font" rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Merriweather:opsz,wght@18..144,300..900&display=swap">'
		);
	}
	frappe.require('/assets/slcm/css/exam_results_theme.css');
	// the desk container triggers "hide" on the page being left
	$(wrapper).on('hide', () => xp_restore_sidebar());
	wrapper.planner = new ExamPlanner(page, wrapper);
};

frappe.pages['examination-planner'].on_page_show = function (wrapper) {
	// The page is also linked from other sidebars; keep the Examinations one
	setTimeout(() => {
		if (frappe.app.sidebar && frappe.app.sidebar.sidebar_title !== 'Examinations') frappe.app.sidebar.setup('Examinations');
		xp_collapse_sidebar();
	}, 200);
	// Coming back (e.g. after entering marks on Course Results) shows the latest state
	const planner = wrapper.planner, plan = frappe.get_route()[1];
	if (!planner || !planner.o) return;
	planner.take_step_option();
	if (plan && plan !== planner.plan) planner.open(plan);
	else planner.refresh();
};

// The planner needs the width: the workspace sidebar folds while it is open and
// comes back as the user had it when they leave.
// Frappe v16.61+ folds it for this page only (fold_for_page), never touching the
// user's saved choice, so a reload, a typed URL or a new tab can't leave every
// page without a sidebar. close()/open() save the choice in the browser, so they
// are only the fallback for older desks, with a marker saying the planner (not
// the user) collapsed it. sidebar_toggle.js clears a marker left behind.
const XP_SIDEBAR_KEY = 'xp-sidebar-collapsed-by-planner';
function xp_collapse_sidebar() {
	const sb = frappe.app && frappe.app.sidebar;
	if (!sb || frappe.is_mobile()) return;
	if (sb.fold_for_page) return sb.fold_for_page();
	if (!sb.sidebar_expanded) return;
	try { localStorage.setItem(XP_SIDEBAR_KEY, '1'); } catch (e) { /* storage blocked */ }
	sb.close();
}
function xp_restore_sidebar() {
	const sb = frappe.app && frappe.app.sidebar;
	if (sb && sb.unfold_after_leaving_page) return sb.unfold_after_leaving_page();
	let ours = false;
	try { ours = localStorage.getItem(XP_SIDEBAR_KEY) === '1'; localStorage.removeItem(XP_SIDEBAR_KEY); } catch (e) { /* storage blocked */ }
	if (ours && sb && !frappe.is_mobile() && !sb.sidebar_expanded) sb.open();
}

const API = 'slcm.slcm.page.examination_planner.examination_planner.';
const esc = (v) => frappe.utils.escape_html(v == null ? '' : String(v));
// Writes freeze the screen; reads (get_*) load in place, so opening a section doesn't flash the freeze overlay
const call = (method, args) => frappe.call({ method: API + method, args: args || {}, freeze: !method.startsWith('get_') }).then((r) => r.message);
// read-only endpoints declared methods=["GET"]
const get = (method, args) => frappe.call({ method: API + method, args: args || {}, type: 'GET' }).then((r) => r.message);

// Workspace sections. The original five steps keep their numbers for links from
// other pages (frappe.route_options = { step: 0-4 }).
const SECTIONS = [
	{ key: 'overview', label: __('Overview'), icon: 'layout-dashboard' },
	{ key: 'board', label: __('Courses'), icon: 'list' },
	{ key: 'plan', label: __('Schemas'), icon: 'map', step: 0, render: 'render_plan' },
	{ key: 'timetable', label: __('Timetable'), icon: 'calendar', step: 1, render: 'render_timetable' },
	{ key: 'courses', label: __('Students & marks'), icon: 'square-pen', step: 2, render: 'render_courses' },
	{ key: 'results', label: __('Results'), icon: 'star', step: 3, render: 'render_results' },
	{ key: 'after', label: __('After results'), icon: 'rotate-ccw', step: 4, render: 'render_after' },
	{ key: 'team', label: __('Team'), icon: 'users' },
];
const STEP_KEYS = SECTIONS.filter((s) => s.step !== undefined).map((s) => s.key);
const LAST = STEP_KEYS.length - 1;
// Course statuses (examination_planner.STATUSES), in order
const STATUS_TONE = { Setup: 'gray', Mapped: 'gray', Scheduled: 'blue', Marking: 'blue', Submitted: 'violet', Locked: 'green', Published: 'green' };
const NEXT_TEXT = { action: __('Needs action'), ready: __('Ready'), wait: __('Waiting'), done: __('Done') };
const GO_LABEL = { plan: __('Schemas'), timetable: __('Timetable'), students: __('Students & marks'), course: __('Open course'), results: __('Results') };
// Screens from the result pages, mounted inside steps 3 and 4 (see slcm/public/js/exam/)
const EXAM_UI = (mod) => new Promise((resolve) => frappe.require(['/assets/slcm/js/exam/common.js', `/assets/slcm/js/exam/${mod}.js`], () => resolve(slcm.exam_ui[mod])));

class ExamPlanner {
	constructor(page, wrapper) {
		this.page = page;
		this.section = null;   // open() lands on the section last shown, else Overview
		this.board = { tab: 'all', q: '', programme: '', status: '', group: 'status' };
		this.take_step_option();
		// a browser refresh reopens the course last open in Students & marks (unless a link asked for a section)
		this.restore_course = this.section === null;
		this.$root = $('<div class="xp-wrap"></div>').appendTo(page.main);
		this.add_styles();
		page.set_primary_action(__('New Exam Plan'), () => this.new_plan_dialog(), 'add');
		page.add_inner_button(__('Consolidated report'), () => {
			if (!this.plan) return;
			EXAM_UI('term_results').then(() => slcm.exam_ui.consolidated_report(this.plan));
		});
		page.add_inner_button(__('Examination Settings'), () => frappe.set_route('Form', 'Examination Settings'));
		this.load_plans().then(() => {
			// no plan in the URL (e.g. the Re Exam link): reopen the plan last worked on
			let last = null;
			try { last = localStorage.getItem('xp-last-plan'); } catch (e) { /* storage blocked */ }
			const known = (name) => name && this.plans.some((x) => x.name === name);
			const asked = frappe.get_route()[1];
			const plan = (known(asked) && asked) || (known(last) && last) || (this.plans[0] && this.plans[0].name);
			if (asked && !known(asked)) {
				frappe.show_alert({ message: __('You are not in the team of the exam plan {0}.', [esc(asked)]), indicator: 'orange' });
			}
			if (plan) this.open(plan);
			else this.render_empty();
		});
	}

	// Other pages open a given step with frappe.route_options = { step: <0-4> }
	// (frappe.flags.exam_planner_open is used by the redirecting Re Exam / Improvement routes)
	take_step_option() {
		const opt = frappe.flags.exam_planner_open || frappe.route_options;
		const want = opt && (opt.section || opt.step);
		if (want === undefined || want === null) return;
		this.section = SECTIONS.some((s) => s.key === want) ? want : STEP_KEYS[Math.min(LAST, Math.max(0, +want || 0))];
		if (opt.after_tab) this.after_tab = opt.after_tab;
		this.course = null;
		frappe.flags.exam_planner_open = null;
		frappe.route_options = null;
	}

	// ── plans ──────────────────────────────────────────────────────────
	load_plans() {
		return call('get_plans').then((r) => {
			this.plans = r.plans;
			this.terms = r.terms;
			this.plan_access = r.access || {};
		});
	}

	render_empty() {
		const a = this.plan_access || {};
		const only_team = a.restricted && !a.sees_all;
		this.$root.html(`<div class="xp-empty">
			<h3>${only_team ? __('You are not in any exam plan’s team yet') : __('No exam plans yet')}</h3>
			<p>${only_team
				? __('You see only the exam plans whose team lists you. Ask someone in a plan’s team, or a plan admin, to add you. You can also create a new plan; you join its team.')
				: __('Create one exam plan for the Academic Term. Its courses come from the Classes of that term.')}</p>
			${a.can_create === false ? '' : `<button class="btn btn-primary xp-new">${__('New Exam Plan')}</button>`}</div>`);
		this.$root.find('.xp-new').on('click', () => this.new_plan_dialog());
	}

	new_plan_dialog() {
		const d = new frappe.ui.Dialog({
			title: __('New Exam Plan'),
			fields: [
				{ fieldname: 'term', label: __('Academic Term'), fieldtype: 'Link', options: 'Academic Term', reqd: 1,
				  onchange: () => { const t = d.get_value('term'); if (t && !d.get_value('exam_name')) d.set_value('exam_name', `${t} Examinations`); } },
				{ fieldname: 'exam_name', label: __('Exam Name'), fieldtype: 'Data', reqd: 1,
				  description: __('One plan covers every assessment of the term (internal and end term).') },
			],
			primary_action_label: __('Create'),
			primary_action: (v) => {
				call('create_plan', { term: v.term, exam_name: v.exam_name }).then((r) => {
					d.hide();
					this.load_plans().then(() => this.open(r.name));
				});
			},
		});
		d.show();
	}

	open(plan) {
		this.plan = plan;
		try { localStorage.setItem('xp-last-plan', plan); } catch (e) { /* storage blocked */ }
		if (frappe.get_route()[1] !== plan) frappe.set_route('examination-planner', plan);
		return get('get_workspace', { exam_plan: plan }).then((ws) => {
			this.ws = ws;
			const o = this.o = ws.overview;
			// Students & marks covers the server's "students" and "marks" checks
			o.done = { plan: o.steps.plan, timetable: o.steps.timetable, courses: o.steps.students && o.steps.marks, results: o.steps.results };
			// a refresh reopens the section last shown for this plan, else Overview
			if (!this.section) {
				let saved = null;
				try { saved = localStorage.getItem(`xp-view:${plan}`); } catch (e) { /* storage blocked */ }
				this.section = SECTIONS.some((s) => s.key === saved) ? saved : 'overview';
			}
			if (this.restore_course) {
				this.restore_course = false;
				if (this.section === 'courses' && !this.course) this.course = this.saved_course();
			}
			this.render();
		});
	}

	refresh() { return this.open(this.plan); }

	// The course open in step 3, kept per plan so a refresh lands back on it
	saved_course() {
		try { return localStorage.getItem(`xp-course:${this.plan}`) || null; } catch (e) { return null; }
	}
	set_course(course) {
		this.course = course || null;
		try {
			if (course) localStorage.setItem(`xp-course:${this.plan}`, course);
			else localStorage.removeItem(`xp-course:${this.plan}`);
		} catch (e) { /* storage blocked */ }
	}


	// ── layout ─────────────────────────────────────────────────────────
	// Screens mounted from slcm/public/js/exam/ are torn down before the step re-renders
	unmount() {
		(this.mounted || []).forEach((m) => m && m.destroy());
		this.mounted = [];
	}

	// add: keep the screens already mounted (several on one step)
	mount(mod, el, opts, add) {
		if (!add) this.unmount();
		const token = add ? this.mount_token : (this.mount_token = (this.mount_token || 0) + 1);
		return EXAM_UI(mod).then((fn) => {
			if (token !== this.mount_token || !document.body.contains(el)) return;   // step changed meanwhile
			this.mounted = (this.mounted || []).concat([fn(el, Object.assign({ embedded: true, exam_plan: this.plan }, opts))]);
		});
	}

	render() {
		// keep the content area's height while the next section loads, so the page doesn't collapse and jump back
		const held = this.$body && this.$body[0] && document.body.contains(this.$body[0]) ? this.$body[0].offsetHeight : 0;
		this.unmount();
		const o = this.o, p = o.plan;
		const options = this.plans.map((x) => `<option value="${esc(x.name)}" ${x.name === p.name ? 'selected' : ''}>${esc(x.exam_name)}${x.term ? ` · ${esc(x.term)}` : ''}</option>`).join('');
		const sec = SECTIONS.find((s) => s.key === this.section) || SECTIONS[0];
		this.section = sec.key;
		this.$root.html(`<div class="xw">
			<aside class="xw-rail">
				<label class="xw-pick"><small>${__('Exam plan')}</small><select class="form-control xp-plan" aria-label="${__('Exam plan')}">${options}</select></label>
				<nav class="xw-nav" aria-label="${__('Exam plan sections')}">${SECTIONS.map((s) => `<button type="button" class="xw-nav-btn" data-sec="${s.key}" ${s.key === sec.key ? 'aria-current="page"' : ''}>
					${frappe.utils.icon(s.icon, 'sm')}<span>${s.label}</span>${this.nav_count(s.key)}</button>`).join('')}</nav>
			</aside>
			<div class="xw-main">${this.plan_head()}${this.access_bar()}<div class="xp-body"></div></div></div>`);
		this.$root.find('.xp-plan').on('change', (e) => {
			const want = $(e.target).val();
			$(e.target).val(p.name);   // stays until any unsaved team changes are settled
			this.leave_team(() => { this.section = null; this.course = null; this.open(want); });
		});
		this.$root.find('.xw-nav-btn').on('click', (e) => this.go($(e.currentTarget).data('sec')));
		this.$body = this.$root.find('.xp-body');
		this.hold_height(this.$body[0], held);
		try { localStorage.setItem(`xp-view:${p.name}`, sec.key); } catch (e) { /* storage blocked */ }
		if (sec.key === 'overview') this.render_overview();
		else if (sec.key === 'board') this.render_board();
		else if (sec.key === 'team') this.render_team();
		else this.render_section(sec);
	}

	// Hold el at height h until its new content has arrived (no change for 250 ms), at most 3 s
	hold_height(el, h) {
		if (!el || !h || !window.MutationObserver) return;
		el.style.minHeight = `${h}px`;
		let idle = null;
		const release = () => { clearTimeout(idle); clearTimeout(cap); mo.disconnect(); el.style.minHeight = ''; };
		const mo = new MutationObserver(() => { clearTimeout(idle); idle = setTimeout(release, 250); });
		const cap = setTimeout(release, 3000);
		mo.observe(el, { childList: true, subtree: true });
		if (el.childNodes.length) idle = setTimeout(release, 250);   // sections drawn straight away
	}

	// open a section; Students & marks can open one course
	go(key, course) {
		if (this.team_dirty) return this.leave_team(() => this.go(key, course));
		this.section = key;
		this.set_course(key === 'courses' ? course || null : null);
		// a new section starts at its top (the rail stays in place: it is sticky)
		const scroller = this.$root.closest('.main-section')[0] || document.scrollingElement;
		if (scroller && scroller.scrollTop) scroller.scrollTop = 0;
		this.render();
	}

	courses() { return (this.ws && this.ws.courses) || []; }

	nav_count(key) {
		const cs = this.courses();
		const n = (f) => cs.filter(f).length;
		const badge = (v, cls, title) => (v ? `<span class="xw-ct ${cls || ''}" title="${esc(title)}">${v}</span>` : '');
		if (key === 'board') return badge(n((c) => c.next.kind === 'action'), 'hot', __('Courses that need action')) || badge(cs.length, '', __('Courses'));
		if (key === 'plan') return badge(n((c) => c.status === 'Setup'), 'hot', __('Courses without schemas'));
		if (key === 'timetable') return badge(n((c) => c.status === 'Mapped'), 'hot', __('Courses not in the timetable'));
		if (key === 'courses') return badge(n((c) => c.status === 'Marking'), '', __('Courses in marking'));
		if (key === 'results') return badge(n((c) => c.next.kind === 'ready' && c.status === 'Locked'), '', __('Ready to generate or publish'));
		if (key === 'team') return badge(((this.ws && this.ws.team) || []).length, '', __('People in the team'));
		return '';
	}

	// One plain line about the plan: name, exam period, size, timetable and how many courses are finished
	plan_head() {
		const o = this.o, p = o.plan, ws = this.ws, cs = this.courses(), N = cs.length;
		const day = (d) => (d ? moment(d).format('D MMM YYYY') : '');
		const period = o.term ? `${day(o.term.term_start_date)} – ${day(o.term.term_end_date)}` : __('No academic term');
		const finished = cs.filter((c) => c.status === 'Locked' || c.status === 'Published').length;
		const pct = N ? Math.round(finished / N * 100) : 0;
		const fact = (icon, text, title) => `<span class="xw-fact" ${title ? `title="${esc(title)}"` : ''}>${frappe.utils.icon(icon, 'xs')}${text}</span>`;
		const term_note = p.term && !(p.exam_name || '').includes(p.term) ? fact('book-open', esc(p.term), __('Academic term')) : '';
		return `<header class="xw-head">
			<div class="xw-title">
				<h2>${esc(p.exam_name || p.name)}${p.status && p.status !== 'Active' ? ` <span class="xw-pill t-gray">${esc(__(p.status))}</span>` : ''}</h2>
				<div class="xw-facts">
					${term_note}
					${fact('calendar', esc(period), __('Academic term dates'))}
					${fact('book', __('{0} courses', [N]))}
					${fact('users', __('{0} students', [o.counts.students]))}
					<span class="xw-badge ${ws.timetable_published ? 'on' : ''}">${ws.timetable_published ? __('Timetable published') : __('Timetable not published')}</span>
				</div>
			</div>
			<div class="xw-head-side">
				${N ? `<div class="xw-done" title="${esc(__('A course is finished when its marks are locked.'))}">
					<span><b>${finished}</b> ${__('of {0} courses finished', [N])}</span>
					<span class="xw-done-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${N}" aria-valuenow="${finished}"><i style="width:${pct}%"></i></span></div>` : ''}
				<a class="btn btn-default btn-sm" href="/desk/exam-plan/${encodeURIComponent(p.name)}">${__('Exam Plan form')}</a>
			</div>
		</header>`;
	}

	// ── Team ─────────────────────────────────────────────────────────────
	// Who works on the plan (Members) and every change to that list (Change log).
	render_team() {
		const ws = this.ws, a = ws.access || {}, n = (ws.team || []).length;
		const tab = this.team_tab === 'log' ? 'log' : 'members';
		this.$body.html(`<div class="xp-card xw-teamsec">
			<div class="xw-teamsec-h">
				<div><h4>${__('Team')}</h4><p>${a.restricted
					? (n ? __('Only these people, System Managers and the roles in Examination Settings › Exam Planner Access can open this plan.') : __('No team yet: only plan admins can open this plan.'))
					: __('Exam Planner Access is off in Examination Settings, so everyone with Exam Planner access can open every plan. The team applies when it is switched on.')}</p></div>
				${a.can_edit_team ? '' : `<span class="xw-pill t-gray">${__('View only')}</span>`}
			</div>
			<div class="xp-rtabs" role="tablist">
				<button type="button" role="tab" class="xp-rtab ${tab === 'members' ? 'on' : ''}" data-tab="members" aria-selected="${tab === 'members'}">${__('Members')} <span class="xw-ct">${n}</span></button>
				<button type="button" role="tab" class="xp-rtab ${tab === 'log' ? 'on' : ''}" data-tab="log" aria-selected="${tab === 'log'}">${__('Change log')}</button>
			</div>
			<div class="xw-teampane"></div></div>`);
		this.$body.find('.xw-teamsec .xp-rtab').on('click', (e) => {
			const want = $(e.currentTarget).data('tab');
			if (want === tab) return;
			this.leave_team(() => { this.team_tab = want; this.render_team(); });
		});
		const $pane = this.$body.find('.xw-teampane');
		if (tab === 'log') this.team_log($pane); else this.team_members($pane);
	}

	// run next, asking first when the team has unsaved changes
	leave_team(next) {
		if (!this.team_dirty) return next();
		frappe.confirm(__('You have unsaved changes to the team. Leave without saving them?'), () => { this.team_dirty = false; next(); });
	}

	// Members: Read & write or Read only, for every programme or selected ones.
	// People are added several at a time; selected members can be changed or removed together.
	team_members($b) {
		const ws = this.ws, a = ws.access || {}, me = frappe.session.user, edit = !!a.can_edit_team;
		const options = ws.programme_options || [];
		const RW = 'Read & write', RO = 'Read only';
		const rows = (ws.team || []).map((t) => ({ user: t.user, full_name: t.full_name, access: t.access || RW,
			programmes: [...(t.programmes || [])], some: (t.programmes || []).length > 0 }));
		// people waiting to be added, and the access they will get
		const add = { picks: [], access: RW, some: false, programmes: [] };
		// selected members and the programmes to give them
		const bulk = { sel: new Set(), some: false, programmes: [] };
		const snapshot = () => JSON.stringify(rows.map((r) => [r.user, r.access, r.some, r.some ? [...r.programmes].sort() : []]));
		const initial = snapshot();
		this.team_dirty = false;
		$b.addClass('xw-tm').html(`${edit ? `<section class="xw-tm-add">
				<div class="xw-tm-addbar">
					<input type="text" class="form-control input-sm xw-tm-q" placeholder="${__('Search people to add, tick as many as you need')}" aria-label="${__('Search people')}" autocomplete="off">
					<div class="xw-tm-addset"></div>
				</div>
				<div class="xw-tm-res" role="listbox" aria-multiselectable="true"></div>
				<div class="xw-tm-picks"></div>
				<div class="xw-tm-addprogs"></div></section>` : ''}
			<div class="xw-tm-bulk"></div>
			<div class="xw-tm-wrap"><table class="xw-tm-table"><thead></thead><tbody></tbody></table></div>
			<p class="xw-tm-help"><b>${__('Read only')}</b> ${__('can look but not change anything.')}
				<b>${__('Selected programmes')}</b> ${__('limits a person to the courses of those programmes; results, re-exams and the timetable stay with people who have every programme.')}</p>
			<div class="xw-tm-err text-danger"></div>
			${edit ? `<div class="xw-tm-foot"><span class="xw-tm-state"></span>
				<button type="button" class="btn btn-default btn-sm xw-tm-discard">${__('Discard')}</button>
				<button type="button" class="btn btn-primary btn-sm xw-tm-save">${__('Save team')}</button></div>` : ''}`);
		const $thead = $b.find('.xw-tm-table thead'), $tbody = $b.find('.xw-tm-table tbody'), $err = $b.find('.xw-tm-err'), $res = $b.find('.xw-tm-res').hide();

		// unsaved changes: the footer says so, and leaving the section asks first
		const mark = () => {
			if (!edit) return;
			this.team_dirty = !!add.picks.length || snapshot() !== initial;
			$b.find('.xw-tm-foot').toggleClass('dirty', this.team_dirty);
			$b.find('.xw-tm-state').text(this.team_dirty ? __('Unsaved changes') : __('No changes'));
			$b.find('.xw-tm-save, .xw-tm-discard').prop('disabled', !this.team_dirty);
		};

		// the same two controls everywhere: access, then all / selected programmes (+ the programme ticks)
		const select = (scope, key, value, items, label) => `<select class="form-control input-xs xw-tm-sel" data-scope="${scope}" data-key="${key}" aria-label="${label}">
			${items.map(([v, l]) => `<option value="${esc(v)}" ${value === v ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
		const ACCESS = [[RW, __('Read & write')], [RO, __('Read only')]];
		const SOME = [['0', __('All programmes')], ['1', __('Selected programmes')]];
		const access_sel = (scope, v) => select(scope, 'access', v, ACCESS, __('Access'));
		const some_sel = (scope, v) => select(scope, 'some', v ? '1' : '0', SOME, __('Programmes'));
		const prog_ticks = (scope, picked, extra) => {
			const opts = [...new Set([...options, ...(extra || [])])];
			if (!opts.length) return `<div class="xw-tm-progs"><span class="text-muted">${__('No programmes have Classes in this term yet.')}</span></div>`;
			return `<div class="xw-tm-progs">${opts.map((pr) => `<label class="xw-tm-prog"><input type="checkbox" data-scope="${scope}" data-prog="${esc(pr)}" ${picked.includes(pr) ? 'checked' : ''}><span>${esc(pr)}</span></label>`).join('')}
				${opts.length > 1 ? `<span class="xw-tm-progact"><button type="button" class="btn btn-link btn-xs" data-scope="${scope}" data-allprogs="1">${__('Tick all')}</button><button type="button" class="btn btn-link btn-xs" data-scope="${scope}" data-allprogs="0">${__('Clear')}</button></span>` : ''}</div>`;
		};
		const tags = (progs) => progs.map((p) => `<span class="xw-tm-ptag">${esc(p)}</span>`).join('');
		const scope_of = (scope) => (scope === 'add' ? add : scope === 'bulk' ? bulk : rows[+scope]);
		const ticked = () => rows.filter((r) => bulk.sel.has(r.user));

		const draw_add = () => {
			if (!edit) return;
			$b.find('.xw-tm-picks').html(add.picks.map((p) => `<span class="xw-chip">${esc(p.full_name)}
				<button type="button" class="xw-chip-x" data-unpick="${esc(p.user)}" aria-label="${__('Remove {0}', [esc(p.full_name)])}">×</button></span>`).join('')).toggle(!!add.picks.length);
			$b.find('.xw-tm-addset').html(`${access_sel('add', add.access)}${some_sel('add', add.some)}
				<button type="button" class="btn btn-primary btn-sm xw-tm-addbtn" ${add.picks.length ? '' : 'disabled'}>${add.picks.length ? __('Add {0}', [add.picks.length]) : __('Add')}</button>`);
			$b.find('.xw-tm-addprogs').html(add.some ? prog_ticks('add', add.programmes) : '');
			mark();
		};
		const draw_bulk = () => {
			const n = ticked().length;
			$b.find('.xw-tm-bulk').html(edit && n ? `<div class="xw-tm-bulkbar"><b>${__('{0} selected', [n])}</b>
					${select('bulk', 'access', '', [['', __('Set access…')], ...ACCESS], __('Set access for the selected people'))}
					${select('bulk', 'some', bulk.some ? '1' : '', [['', __('Set programmes…')], ...SOME], __('Set programmes for the selected people'))}
					<button type="button" class="btn btn-default btn-xs xw-tm-bulkdel">${__('Remove {0}', [n])}</button>
					<button type="button" class="btn btn-link btn-xs xw-tm-unsel">${__('Clear selection')}</button></div>
				${bulk.some ? `<div class="xw-tm-bulkprogs">${prog_ticks('bulk', bulk.programmes)}
					<button type="button" class="btn btn-primary btn-xs xw-tm-bulkapply" ${bulk.programmes.length ? '' : 'disabled'}>${__('Give these programmes to {0}', [n])}</button></div>` : ''}` : '');
		};
		const draw = () => {
			const n = ticked().length;
			$thead.html(`<tr>${edit ? `<th class="xw-tm-c"><input type="checkbox" class="xw-tm-selall" ${n && n === rows.length ? 'checked' : ''} ${rows.length ? '' : 'disabled'} aria-label="${__('Select everyone')}"></th>` : ''}
				<th>${__('Person')} <span class="xw-ct">${rows.length}</span></th><th>${__('Access')}</th><th>${__('Programmes')}</th>${edit ? '<th class="xw-tm-c"></th>' : ''}</tr>`);
			$tbody.html(rows.length ? rows.map((r, i) => `<tr class="${r.user === me ? 'me' : ''} ${bulk.sel.has(r.user) ? 'sel' : ''}">
				${edit ? `<td class="xw-tm-c tick"><input type="checkbox" class="xw-tm-tick" data-user="${esc(r.user)}" ${bulk.sel.has(r.user) ? 'checked' : ''} aria-label="${__('Select {0}', [esc(r.full_name || r.user)])}"></td>` : ''}
				<td class="who"><div class="xw-tm-who">${frappe.avatar(r.user, 'avatar-small')}<span><b>${esc(r.full_name || r.user)}${r.user === me ? ` <em>${__('you')}</em>` : ''}</b><small>${esc(r.user)}</small></span></div></td>
				<td class="acc">${edit ? access_sel(i, r.access) : `<span class="xw-tm-acc ${r.access === RO ? 'ro' : ''}">${__(r.access)}</span>`}</td>
				<td class="prog">${edit ? some_sel(i, r.some) + (!r.some ? '' : r.open ? prog_ticks(i, r.programmes, r.programmes)
					: `<div class="xw-tm-psum">${r.programmes.length ? tags(r.programmes) : `<span class="text-danger">${__('None ticked')}</span>`}
						<button type="button" class="btn btn-link btn-xs xw-tm-pedit" data-i="${i}">${__('Change')}</button></div>`)
					: r.some ? tags(r.programmes) : `<span class="text-muted">${__('All programmes')}</span>`}</td>
				${edit ? `<td class="xw-tm-c x"><button type="button" class="btn btn-xs btn-default xw-tm-remove" data-i="${i}" aria-label="${__('Remove {0}', [esc(r.full_name || r.user)])}" title="${__('Remove from team')}">${frappe.utils.icon('x', 'xs')}</button></td>` : ''}</tr>`).join('')
				: `<tr><td colspan="${edit ? 5 : 3}"><div class="xw-empty"><b>${__('No one in the team yet')}</b><span>${__('Add the people who work on this plan.')}</span></div></td></tr>`);
			draw_bulk();
			draw_add();
			$err.text('');
		};
		draw();
		if (!edit) return;

		// people search: tick several; the list stays open while picking
		let req = 0, results = [];
		const draw_results = () => {
			$res.html(results.length ? results.map((u) => {
				const on = add.picks.some((p) => p.user === u.name);
				return `<label class="xw-tm-opt"><input type="checkbox" data-pick="${esc(u.name)}" data-name="${esc(u.full_name || u.name)}" ${on ? 'checked' : ''}>
					<span><b>${esc(u.full_name || u.name)}</b><small>${esc(u.name)}</small></span></label>`;
			}).join('') : `<span class="text-muted">${__('No one found')}</span>`).show();
		};
		const search = frappe.utils.debounce(() => {
			const my = ++req, txt = $b.find('.xw-tm-q').val().trim();
			frappe.call({ method: API + 'search_users', type: 'GET', args: { exam_plan: this.plan, txt } }).then((r) => {
				if (my !== req) return;   // an older answer
				results = (r.message || []).filter((u) => !rows.some((x) => x.user === u.name));
				draw_results();
			});
		}, 250);
		$b.on('input focus', '.xw-tm-q', search);
		$res.on('mousedown', (e) => e.preventDefault());   // keep focus in the search box while ticking
		$res.on('click', 'label', (e) => {
			e.preventDefault();
			const $c = $(e.currentTarget).find('input'), user = $c.attr('data-pick');
			if (add.picks.some((p) => p.user === user)) add.picks = add.picks.filter((p) => p.user !== user);
			else add.picks.push({ user, full_name: $c.attr('data-name') });
			draw_results();
			draw_add();
		});
		$b.on('blur', '.xw-tm-q', () => setTimeout(() => $res.hide(), 150));
		$b.on('keydown', '.xw-tm-q', (e) => { if (e.key === 'Escape') { e.stopPropagation(); $res.hide(); } });
		$b.on('click', '[data-unpick]', (e) => { const u = $(e.currentTarget).attr('data-unpick'); add.picks = add.picks.filter((p) => p.user !== u); draw_add(); });
		$b.on('click', '.xw-tm-addbtn', () => {
			if (!add.picks.length) return;
			if (add.some && !add.programmes.length) { $err.text(__('Tick at least one programme for the people you are adding, or choose All programmes.')); return; }
			add.picks.forEach((p) => {
				if (!rows.some((r) => r.user === p.user)) rows.push({ user: p.user, full_name: p.full_name, access: add.access, programmes: add.some ? [...add.programmes] : [], some: add.some });
			});
			add.picks = [];
			results = [];
			$b.find('.xw-tm-q').val('');
			$res.hide();
			draw();
		});

		// access / all-or-selected, for one member ("0", "1", ...), the people being added ("add") or the selected ones ("bulk")
		$b.on('change', 'select[data-key]', (e) => {
			const scope = $(e.currentTarget).attr('data-scope'), key = $(e.currentTarget).attr('data-key'), val = e.currentTarget.value;
			if (scope === 'bulk') {
				if (!val) return;
				if (key === 'access') ticked().forEach((r) => { r.access = val; });
				else if (val === '0') { ticked().forEach((r) => { r.some = false; r.programmes = []; }); bulk.some = false; }
				else bulk.some = true;   // pick the programmes, then apply
				draw();
				return;
			}
			const t = scope_of(scope);
			if (key === 'access') t.access = val;
			else { t.some = val === '1'; t.open = t.some; if (!t.some) t.programmes = []; }
			if (scope === 'add') draw_add(); else draw();
		});
		$b.on('change', 'input[data-prog]', (e) => {
			const t = scope_of($(e.currentTarget).attr('data-scope')), pr = $(e.currentTarget).attr('data-prog');
			t.programmes = e.currentTarget.checked ? [...new Set([...t.programmes, pr])] : t.programmes.filter((x) => x !== pr);
			$err.text('');
			if ($(e.currentTarget).attr('data-scope') === 'bulk') draw_bulk();
			mark();
		});
		$b.on('click', '[data-allprogs]', (e) => {
			const scope = $(e.currentTarget).attr('data-scope'), t = scope_of(scope);
			t.programmes = $(e.currentTarget).attr('data-allprogs') === '1' ? [...new Set([...options, ...t.programmes])] : [];
			if (scope === 'add') draw_add(); else if (scope === 'bulk') draw_bulk(); else draw();
		});
		$b.on('change', '.xw-tm-tick', (e) => {
			const u = $(e.currentTarget).attr('data-user');
			if (e.currentTarget.checked) bulk.sel.add(u); else bulk.sel.delete(u);
			draw();
		});
		$b.on('change', '.xw-tm-selall', (e) => {
			bulk.sel = new Set(e.currentTarget.checked ? rows.map((r) => r.user) : []);
			draw();
		});
		$b.on('click', '.xw-tm-unsel', () => { bulk.sel.clear(); bulk.some = false; bulk.programmes = []; draw(); });
		$b.on('click', '.xw-tm-bulkapply', () => {
			if (!bulk.programmes.length) return;
			ticked().forEach((r) => { r.some = true; r.programmes = [...bulk.programmes]; });
			bulk.some = false;
			bulk.programmes = [];
			draw();
		});
		$b.on('click', '.xw-tm-bulkdel', () => {
			for (let i = rows.length - 1; i >= 0; i--) if (bulk.sel.has(rows[i].user)) rows.splice(i, 1);
			bulk.sel.clear();
			bulk.some = false;
			draw();
		});
		$b.on('click', '.xw-tm-pedit', (e) => { rows[+$(e.currentTarget).data('i')].open = true; draw(); });
		$b.on('click', '.xw-tm-remove', (e) => { const r = rows.splice(+$(e.currentTarget).data('i'), 1)[0]; if (r) bulk.sel.delete(r.user); draw(); });
		$b.on('click', '.xw-tm-discard', () => { this.team_dirty = false; this.render_team(); });

		$b.on('click', '.xw-tm-save', () => {
			if (add.picks.length) { $err.text(__('{0} picked but not added yet: click Add, or remove them.', [add.picks.map((p) => p.full_name).join(', ')])); return; }
			const bad = rows.find((r) => r.some && !r.programmes.length);
			if (bad) { $err.text(__('Tick at least one programme for {0}, or choose All programmes.', [bad.full_name || bad.user])); return; }
			const members = rows.map((r) => ({ user: r.user, access: r.access, programmes: r.some ? r.programmes : [] }));
			const mine = members.find((m) => m.user === me);
			// a non-admin who drops out, or limits themselves, can no longer see or manage the plan the same way
			const losing = a.restricted && !a.plan_admin && (!mine ? 'out' : (mine.access === RO || mine.programmes.length) ? 'limit' : '');
			const save = () => frappe.call({ method: API + 'save_team', args: { exam_plan: this.plan, members: JSON.stringify(members) }, freeze: true })
				.then(() => {
					this.team_dirty = false;
					frappe.show_alert({ message: __('Team saved'), indicator: 'green' });
					if (losing === 'out') {
						try { localStorage.removeItem('xp-last-plan'); } catch (err) { /* storage blocked */ }
						this.plan = null;
						this.section = null;
						this.load_plans().then(() => (this.plans.length ? this.open(this.plans[0].name) : this.render_empty()));
					} else this.refresh();
				});
			if (losing === 'out') frappe.confirm(__('You are not in this list, so you will no longer see this plan. Save anyway?'), save);
			else if (losing === 'limit') frappe.confirm(__('You are giving yourself limited access, so you will no longer be able to change this team. Save anyway?'), save);
			else save();
		});
	}

	// Change log: who added, removed or changed whom, newest first (from the Exam Plan's version history)
	team_log($p) {
		const RO = 'Read only';
		let entries = [], created = null, more = false, next = 0, kind = 'all', loading = false;
		const what = (access, progs) => `${access === RO ? __('Read only') : __('Read & write')} · ${progs && progs.length ? progs.map(esc).join(', ') : __('All programmes')}`;
		const KIND = { added: __('Added'), changed: __('Changed'), removed: __('Removed') };
		const line = (c) => {
			let detail = `<span class="xw-log-what">${what(c.access, c.programmes)}</span>`;
			if (c.kind === 'changed') {
				const parts = [];
				if (c.old_access !== c.access) parts.push(`${__('Access')}: <s>${__(c.old_access)}</s> → <b>${__(c.access)}</b>`);
				const before = (c.old_programmes || []).join(', '), after = (c.programmes || []).join(', ');
				if (before !== after) parts.push(`${__('Programmes')}: <s>${esc(before) || __('All programmes')}</s> → <b>${esc(after) || __('All programmes')}</b>`);
				detail = `<span class="xw-log-what">${parts.join('<br>')}</span>`;
			}
			return `<li class="k-${c.kind}"><span class="xw-log-tag k-${c.kind}">${KIND[c.kind]}</span>
				<span class="xw-log-who"><b>${esc(c.full_name || c.user)}</b><small>${esc(c.user)}</small></span>${detail}</li>`;
		};
		const day = (d) => {
			const m = moment(d);
			if (m.isSame(moment(), 'day')) return __('Today');
			if (m.isSame(moment().subtract(1, 'day'), 'day')) return __('Yesterday');
			return m.format('D MMM YYYY');
		};
		const draw = () => {
			const counts = { all: 0, added: 0, changed: 0, removed: 0 };
			entries.forEach((e) => e.changes.forEach((c) => { counts.all++; counts[c.kind]++; }));
			const shown = entries.map((e) => Object.assign({}, e, { changes: e.changes.filter((c) => kind === 'all' || c.kind === kind) })).filter((e) => e.changes.length);
			let last = '', html = '';
			shown.forEach((e) => {
				const d = day(e.on);
				if (d !== last) { html += `<li class="xw-log-day">${d}</li>`; last = d; }
				html += `<li class="xw-log-item">
					<div class="xw-log-head">${frappe.avatar(e.by, 'avatar-small')}<span class="xw-log-text"><b>${esc(e.by_name)}</b> ${__('changed the team')}</span>
						<time datetime="${esc(e.on)}" title="${esc(moment(e.on).format('D MMM YYYY, h:mm a'))}">${moment(e.on).format('h:mm a')}</time></div>
					<ul class="xw-log-lines">${e.changes.map(line).join('')}</ul></li>`;
			});
			if (created && kind === 'all' && !more) {
				if (day(created.on) !== last) html += `<li class="xw-log-day">${day(created.on)}</li>`;
				html += `<li class="xw-log-item xw-log-created">
					<div class="xw-log-head">${frappe.avatar(created.by, 'avatar-small')}<span class="xw-log-text"><b>${esc(created.by_name)}</b> ${__('created the plan')}</span>
						<time datetime="${esc(created.on)}" title="${esc(moment(created.on).format('D MMM YYYY, h:mm a'))}">${moment(created.on).format('h:mm a')}</time></div></li>`;
			}
			const chip = (k, label) => `<button type="button" class="xw-log-f ${kind === k ? 'on' : ''}" data-kind="${k}">${label} <span class="xw-ct">${counts[k]}</span></button>`;
			$p.html(`<div class="xw-log">
				<div class="xw-log-bar">${chip('all', __('All'))}${chip('added', __('Added'))}${chip('changed', __('Changed'))}${chip('removed', __('Removed'))}</div>
				${html ? `<ol class="xw-log-list">${html}</ol>` : `<div class="xw-empty"><b>${counts.all ? __('No changes of this kind') : __('No team changes recorded yet')}</b>
					<span>${counts.all ? __('Choose another filter.') : __('Every change to the team is listed here from now on: who made it, when, and what changed.')}</span></div>`}
				${more ? `<button type="button" class="btn btn-default btn-sm xw-log-more" ${loading ? 'disabled' : ''}>${loading ? __('Loading…') : __('Show older changes')}</button>` : ''}
			</div>`);
			$p.find('.xw-log-f').on('click', (e) => { kind = $(e.currentTarget).data('kind'); draw(); });
			$p.find('.xw-log-more').on('click', load);
		};
		const load = () => {
			loading = true;
			if (entries.length) draw(); else $p.html(`<div class="xw-empty"><span>${__('Loading…')}</span></div>`);
			return get('get_team_log', { exam_plan: this.plan, start: next }).then((r) => {
				if (!document.body.contains($p[0])) return;   // left the section meanwhile
				entries = entries.concat(r.entries || []);
				created = r.created || created;
				more = !!r.has_more;
				next = r.next_start;
				loading = false;
				draw();
			});
		};
		load();
	}

	// One line under the header when the signed-in person has limited access
	access_bar() {
		const a = this.ws.access || {};
		if (a.write && a.all_programmes) return '';
		const parts = [];
		if (!a.write) parts.push(__('You have <b>read-only</b> access to this plan: you can look at everything you can open, but changes are not saved.'));
		if (!a.all_programmes) parts.push(__('You work on the courses of <b>{0}</b>. Results, re-exams and timetable changes are handled by people with every programme.', [esc((a.programmes || []).join(', '))]));
		return `<div class="xw-access">${frappe.utils.icon('lock', 'sm')}<span>${parts.join(' ')}</span></div>`;
	}

	// Sections that need more access than the person has
	render_section(sec) {
		const a = this.ws.access || {};
		if ((sec.key === 'results' || sec.key === 'after') && !a.all_programmes) {
			this.$body.html(`<div class="xp-card"><div class="xw-empty"><b>${sec.key === 'results' ? __('Results cover the whole plan') : __('Re-exams cover the whole plan')}</b>
				<span>${__('Your access is limited to {0}, so this section is with the people who have every programme.', [esc((a.programmes || []).join(', '))])}</span></div></div>`);
			return;
		}
		if (sec.key === 'timetable' && !(a.write && a.all_programmes)) return this.render_timetable_view();
		if (sec.key === 'plan' && !a.write) return this.render_plan_view();
		this[sec.render]();
	}

	// Schemas, read only
	render_plan_view() {
		call('get_mapping', { exam_plan: this.plan }).then((m) => {
			const rows = m.courses || [];
			this.$body.html(`${this.card(__('Schemas'), __('The Evaluation and Grading Schema of each course.'), '')}`);
			this.$body.find('.xp-card-body').html(rows.length ? `<div class="xp-table"><table class="table table-sm xw-table"><thead><tr>
				<th>${__('Course')}</th><th>${__('Evaluation Schema')}</th><th>${__('Grading Schema')}</th></tr></thead><tbody>
				${rows.map((c) => `<tr><td><b>${esc(c.course_name || c.course)}</b><small>${esc(c.course_code || c.course)}</small></td>
					<td>${c.source === 'saved' ? esc(c.evaluation_schema) : `<span class="text-muted">${__('Not set')}</span>`}</td>
					<td>${c.source === 'saved' ? esc(c.grade_schema) : `<span class="text-muted">${__('Not set')}</span>`}</td></tr>`).join('')}
				</tbody></table></div>` : `<div class="xw-empty"><b>${__('No courses')}</b></div>`);
		});
	}

	// Exam timetable, read only (only the person's courses when limited to some programmes)
	render_timetable_view() {
		call('get_timetable', { exam_plan: this.plan }).then((t) => {
			const day = (d) => (d ? moment(d).format('ddd D MMM YYYY') : '');
			const rows = (t.rows || []).filter((r) => r.course || r.paper)
				.sort((x, y) => `${x.exam_date || '9'}${x.start_time}`.localeCompare(`${y.exam_date || '9'}${y.start_time}`));
			this.$body.html(this.card(__('Exam timetable'), t.published ? __('Published to students.') : __('Not published to students yet.'), ''));
			this.$body.find('.xp-card-body').html(rows.length ? `<div class="xp-table"><table class="table table-sm xw-table"><thead><tr>
				<th>${__('Date')}</th><th>${__('Time')}</th><th>${__('Course')}</th><th>${__('Room')}</th><th>${__('Invigilator')}</th><th class="num">${__('Students')}</th></tr></thead><tbody>
				${rows.map((r) => `<tr><td>${r.exam_date ? esc(day(r.exam_date)) : `<span class="text-muted">${__('No date yet')}</span>`}<small>${esc(r.session || '')}</small></td>
					<td>${r.start_time ? `${esc(r.start_time)} – ${esc(r.end_time)}` : '—'}</td>
					<td><b>${esc(r.course_name || r.paper || r.course)}</b><small>${esc(r.course || '')}</small></td>
					<td>${esc(r.venue || r.hall || '—')}</td><td>${esc(r.invigilator_name || '—')}</td><td class="num">${r.students || 0}</td></tr>`).join('')}
				</tbody></table></div>` : `<div class="xw-empty"><b>${__('No exam lines yet')}</b><span>${__('The exam office builds the timetable.')}</span></div>`);
		});
	}

	// ── Overview ─────────────────────────────────────────────────────────
	render_overview() {
		const cs = this.courses(), o = this.o, ws = this.ws, N = cs.length;
		if (!N) {
			this.$body.html(`<div class="xp-card"><div class="xw-empty"><b>${__('No courses in this plan yet')}</b>
				<span>${o.plan.term ? __('Courses come from the Classes of {0}. Create the Classes, then map their schemas.', [esc(o.plan.term)]) : __('Set the Academic Term on the Exam Plan first.')}</span>
				<button class="btn btn-primary btn-sm xw-go" data-sec="plan">${__('Open Schemas')}</button></div></div>`);
			this.$body.find('.xw-go').on('click', (e) => this.go($(e.currentTarget).data('sec')));
			return;
		}
		const stu = cs.reduce((a, c) => a + c.marks.students, 0), entered = cs.reduce((a, c) => a + Math.min(c.marks.entered, c.marks.students), 0);
		const locked = cs.filter((c) => c.status === 'Locked' || c.status === 'Published').length;
		const act = cs.filter((c) => c.next.kind === 'action').length;
		const stat = (sec, label, value, sub, cls) => `<button type="button" class="xw-stat" data-sec="${sec}"><span class="l">${label}</span><span class="v ${cls || ''}">${value}</span><span class="s">${sub}</span></button>`;
		const stats = `<div class="xw-stats">
			${stat('board', __('Courses'), N, __('{0} need action', [act]), act ? 'bad' : '')}
			${stat('courses', __('Students'), o.counts.students, __('{0} detained or absent', [cs.reduce((a, c) => a + c.marks.detained + c.marks.absent, 0)]))}
			${stat('courses', __('Marks entered'), stu ? `${(entered / stu * 100).toFixed(1)}<small>%</small>` : '—', stu ? __('{0} of {1} students', [entered, stu]) : __('No students yet'))}
			${stat('results', __('Courses locked'), `${locked}<small> / ${N}</small>`, !this.ws.access.all_programmes ? __('of your courses') : o.counts.results ? __('{0} of {1} results published', [o.counts.published, o.counts.results]) : __('Term results not generated'))}
		</div>`;
		const items = this.attention();
		const att = `<section class="xw-sec"><div class="xw-sec-h"><h4>${__('Needs attention')}</h4><span>${items.length ? __('{0} items', [items.length]) : ''}</span></div>
			${items.length ? `<ul class="xw-att">${items.map((it, i) => `<li><span class="xw-sev ${it.sev}" aria-hidden="true"></span>
				<div><b>${esc(it.title)}</b><small>${esc(it.sub)}</small></div>
				<button type="button" class="btn btn-default btn-sm" data-i="${i}">${esc(it.button)}</button></li>`).join('')}</ul>`
				: `<p class="xw-quiet">${__('Nothing needs attention. Every course has what its next step needs.')}</p>`}</section>`;
		this.$body.html(`${stats}<div class="xw-ov">${att}</div>`);
		this.$body.find('.xw-stat').on('click', (e) => this.go($(e.currentTarget).data('sec')));
		this.$body.find('.xw-att button').on('click', (e) => { const it = items[+$(e.currentTarget).data('i')]; it.run(); });
	}

	// What to do next, most urgent first; each item opens where it is done
	attention() {
		const cs = this.courses(), out = [];
		const names = (list) => list.slice(0, 4).map((c) => c.course_name).join(', ') + (list.length > 4 ? ` ${__('and {0} more', [list.length - 4])}` : '');
		const board = (tab) => () => { this.board = Object.assign(this.board, { tab, status: '', q: '' }); this.go('board'); };
		const add = (sev, list, title, button, run) => { if (list.length) out.push({ sev, title, sub: names(list), button, run }); };
		add('r', cs.filter((c) => c.status === 'Setup'), __('{0} course(s) have no Evaluation or Grading Schema', [cs.filter((c) => c.status === 'Setup').length]), __('Map schemas'), () => this.go('plan'));
		add('r', cs.filter((c) => c.status === 'Mapped'), __('{0} course(s) are not in the exam timetable', [cs.filter((c) => c.status === 'Mapped').length]), __('Open timetable'), () => this.go('timetable'));
		const nostu = cs.filter((c) => c.status === 'Scheduled' && !c.marks.students);
		add('a', nostu, __('{0} course(s) have no students yet', [nostu.length]), __('Students & marks'), () => this.go('courses'));
		const closed = cs.filter((c) => c.status === 'Scheduled' && c.marks.students);
		add('a', closed, __('Marks entry is not open for {0} course(s)', [closed.length]), __('Students & marks'), () => this.go('courses'));
		const late = cs.filter((c) => c.status === 'Marking' && c.next.kind === 'action');
		add('r', late, __('The marks deadline has passed for {0} course(s)', [late.length]), __('Show courses'), board('action'));
		const ready = cs.filter((c) => c.next.kind === 'ready' && (c.status === 'Marking' || c.status === 'Submitted'));
		add('g', ready, __('{0} course(s) are ready to submit or lock', [ready.length]), __('Show courses'), board('ready'));
		const gen = cs.filter((c) => c.status === 'Locked' && c.next.kind === 'ready');
		if (gen.length) out.push({ sev: 'g', title: gen[0].next.label, sub: __('Every course is locked.'), button: __('Open results'), run: () => this.go('results') });
		const wait = cs.filter((c) => c.status === 'Marking' && c.next.kind === 'wait');
		add('b', wait, __('Evaluators are entering marks in {0} course(s)', [wait.length]), __('Students & marks'), () => this.go('courses'));
		if (!this.ws.timetable_published && cs.some((c) => this.ws.statuses.indexOf(c.status) >= 2)) {
			out.push({ sev: 'a', title: __('The exam timetable is hidden from students'), sub: __('Publish it from the Timetable section when it is final.'), button: __('Open timetable'), run: () => this.go('timetable') });
		}
		return out;
	}

	// ── Courses: every course, its status and next step ──────────────────
	render_board() {
		const cs = this.courses(), b = this.board, ws = this.ws;
		const TABS = [
			['all', __('All courses'), __('Every course in the plan')],
			['action', NEXT_TEXT.action, __('Someone in the exam office has to do something')],
			['ready', NEXT_TEXT.ready, __('The next step can be done now')],
			['wait', NEXT_TEXT.wait, __('Waiting for evaluators or for other courses')],
			['done', NEXT_TEXT.done, __('Results published')],
		];
		const programmes = [...new Set(cs.flatMap((c) => c.programmes || []))].sort();
		if (b.programme && !programmes.includes(b.programme)) b.programme = '';
		const shown = () => {
			const q = (b.q || '').trim().toLowerCase();
			return cs.filter((c) => (b.tab === 'all' || c.next.kind === b.tab)
				&& (!b.status || c.status === b.status)
				&& (!b.programme || (c.programmes || []).includes(b.programme))
				&& (!q || `${c.course} ${c.course_name} ${c.course_code} ${(c.programmes || []).join(' ')}`.toLowerCase().includes(q)));
		};
		const filter_chip = b.status ? __('Status: {0}', [__(b.status)]) : '';
		this.$body.html(`<div class="xp-card xw-board">
			<div class="xp-rtabs xw-tabs" role="tablist" aria-label="${__('Show courses')}">${TABS.map(([k, l, hint]) => {
				const n = k === 'all' ? cs.length : cs.filter((c) => c.next.kind === k).length;
				return `<button type="button" role="tab" class="xp-rtab ${b.tab === k ? 'on' : ''}" data-tab="${k}" aria-selected="${b.tab === k}" title="${esc(hint)}">${l}<span class="xw-n k-${k} ${n ? '' : 'zero'}">${n}</span></button>`;
			}).join('')}</div>
			<div class="xp-bar">
				<input type="search" class="form-control input-sm xw-q" placeholder="${__('Search course or code')}" value="${esc(b.q)}" aria-label="${__('Search courses')}">
				<select class="form-control input-sm xw-prog" aria-label="${__('Programme')}"><option value="">${__('All programmes')}</option>
					${programmes.map((x) => `<option ${x === b.programme ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select>
				${filter_chip ? `<span class="xw-chip">${esc(filter_chip)}<button type="button" class="xw-chip-x" aria-label="${__('Clear')}">×</button></span>` : ''}
				<span class="xp-grow"></span>
				<label class="xw-grp">${__('Group by')}<select class="form-control input-sm xw-group">
					${[['status', __('Status')], ['programme', __('Programme')], ['none', __('None')]].map(([k, l]) => `<option value="${k}" ${b.group === k ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
			</div>
			<div class="xw-rows"></div></div>`);
		const draw = () => {
			const rows = shown();
			const groups = new Map();
			rows.forEach((c) => {
				const g = b.group === 'status' ? __(c.status) : b.group === 'programme' ? ((c.programmes || []).join(' · ') || __('No programme')) : '';
				if (!groups.has(g)) groups.set(g, []);
				groups.get(g).push(c);
			});
			const keys = [...groups.keys()];
			if (b.group === 'status') keys.sort((x, y) => ws.statuses.map((s) => __(s)).indexOf(x) - ws.statuses.map((s) => __(s)).indexOf(y));
			else keys.sort();
			const exam = (c) => {
				const e = c.exam;
				if (!e || !e.date) return `<span class="text-muted">${__('Not scheduled')}</span>`;
				return `${frappe.datetime.str_to_user(e.date)}${e.start ? ` · ${esc(e.start)}` : ''}<small>${esc(e.rooms.join(', ') || __('No room'))}${e.complete ? '' : ` · ${__('incomplete')}`}</small>`;
			};
			const marks = (c) => {
				const m = c.marks;
				if (!m.students) return '<span class="text-muted">—</span>';
				const pct = Math.min(100, m.entered / m.students * 100);
				return `<div class="xw-mini"><span><i class="${pct >= 100 ? 'full' : ''}" style="width:${pct.toFixed(1)}%"></i></span><em>${m.entered}/${m.students}</em></div>`;
			};
			const body = keys.map((g) => `${b.group === 'none' ? '' : `<tr class="xw-grp-row"><td colspan="8">${esc(g)} <span>${groups.get(g).length}</span></td></tr>`}
				${groups.get(g).map((c) => `<tr class="xw-row" data-course="${esc(c.course)}" tabindex="0">
					<td><b>${esc(c.course_name)}</b><small>${esc(c.course_code || c.course)}${c.taught ? '' : ` · ${__('not taught this term')}`}</small></td>
					<td><small class="xw-prog-cell">${esc((c.programmes || []).join(' · ') || '—')}</small></td>
					<td class="num">${c.marks.students || c.enrolled || 0}</td>
					<td>${c.evaluation_schema ? `${esc(c.evaluation_schema)}<small>${esc(c.grade_schema || __('No Grading Schema'))}</small>` : `<span class="text-muted">${__('Not set')}</span>`}</td>
					<td>${exam(c)}</td>
					<td>${marks(c)}</td>
					<td><span class="xw-pill t-${STATUS_TONE[c.status]}">${__(c.status)}</span></td>
					<td><span class="xw-next k-${c.next.kind}"><i aria-hidden="true"></i>${NEXT_TEXT[c.next.kind]}</span><small>${esc(c.next.label)}</small>
						${c.next.kind === 'done' ? '' : `<button type="button" class="btn btn-default btn-xs xw-act">${GO_LABEL[c.next.go] || __('Open')} ›</button>`}</td>
				</tr>`).join('')}`).join('');
			this.$body.find('.xw-rows').html(rows.length
				? `<div class="xp-table"><table class="table table-sm xw-table"><thead><tr><th>${__('Course')}</th><th>${__('Programme')}</th><th class="num">${__('Students')}</th><th>${__('Schemas')}</th><th>${__('Exam')}</th><th>${__('Marks')}</th><th>${__('Status')}</th><th>${__('Next step')}</th></tr></thead><tbody>${body}</tbody></table></div>`
				: `<div class="xw-empty"><b>${__('No courses match')}</b><span>${__('Change the tab, search or filters.')}</span></div>`);
		};
		const open = (course) => {
			const c = cs.find((x) => x.course === course);
			if (!c) return;
			this.go(c.next.go === 'course' ? 'courses' : (c.next.go || 'courses'), c.next.go === 'course' ? c.course : null);
		};
		this.$body.find('.xw-tabs .xp-rtab').on('click', (e) => { b.tab = $(e.currentTarget).data('tab'); this.render_board(); });
		this.$body.find('.xw-q').on('input', frappe.utils.debounce((e) => { b.q = e.target.value; draw(); }, 200));
		this.$body.find('.xw-prog').on('change', (e) => { b.programme = e.target.value; draw(); });
		this.$body.find('.xw-group').on('change', (e) => { b.group = e.target.value; draw(); });
		this.$body.find('.xw-chip-x').on('click', () => { b.status = ''; this.render_board(); });
		this.$body.on('click', '.xw-row', (e) => open($(e.currentTarget).data('course')));
		this.$body.on('keydown', '.xw-row', (e) => { if (e.key === 'Enter') open($(e.currentTarget).data('course')); });
		draw();
	}

	card(title, sub, saves) {
		return `<div class="xp-card"><div class="xp-card-head"><div><h4>${title}</h4>${sub ? `<p>${sub}</p>` : ''}</div>
			${saves ? `<span class="xp-saves">${__('Saves to')} <b>${saves}</b></span>` : ''}</div><div class="xp-card-body"></div></div>`;
	}

	// ── 1. Plan & courses ──────────────────────────────────────────────
	render_plan() {
		call('get_mapping', { exam_plan: this.plan }).then((m) => {
			this.$body.html(this.card(__('Map each course to its schemas'),
				__('Every course taught this term needs an Evaluation Schema (how it is marked) and a Grading Schema (how marks become grades).'),
				''));
			const $c = this.$body.find('.xp-card-body');
			const evs = m.evaluation_schemas.map((e) => e.name), gss = m.grade_schemas.map((g) => g.name);
			const NEW = '__new__';
			const sel = (list, val, cls, doctype) => `<select class="form-control input-sm xp-select ${cls}" data-doctype="${doctype}">
				<option value="">${list.length ? __('Select…') : __('None yet')}</option>
				${(val && !list.includes(val) ? [val, ...list] : list).map((x) => `<option ${x === val ? 'selected' : ''}>${esc(x)}</option>`).join('')}
				<option value="${NEW}">+ ${__('Create new {0}…', [__(doctype)])}</option></select>`;
			const missing = [!evs.length && 'Evaluation Schema', !gss.length && 'Grading Schema'].filter(Boolean);
			const su = m.setup || {};
			const setup_todo = !su.components || !su.assessment_types || missing.length;
			const by_course = {};
			m.courses.forEach((c) => { by_course[c.course] = c; });
			const mapped = m.courses.filter((c) => c.source === 'saved');
			const unmapped = m.courses.filter((c) => c.source !== 'saved');
			const why = (c) => (c.source || '').startsWith('last plan') ? __('Suggested from the last exam plan of this course')
				: c.source === 'settings default' ? __('Suggested from the defaults in Examination Settings') : '';
			const head = (c) => `<div class="xp-cr-name"><b>${esc(c.course_name || c.course)}</b>
				<small>${esc(c.course_code || c.course)} · ${esc(c.programme || '')} · ${__('{0} students', [c.enrolled_students || 0])}</small></div>`;

			const mapped_row = (c) => `<div class="xp-cr" data-course="${esc(c.course)}">
				${head(c)}
				<div class="xp-cr-view">
					<span><small>${__('Evaluation')}</small><button class="xp-schema-link" data-doctype="Evaluation Schema" data-name="${esc(c.evaluation_schema)}" title="${__('View schema')}">${esc(c.evaluation_schema)}</button></span>
					<span><small>${__('Grading')}</small><button class="xp-schema-link" data-doctype="Grading Schema" data-name="${esc(c.grade_schema)}" title="${__('View schema')}">${esc(c.grade_schema)}</button></span>
					<span class="xp-pill ok">✓ ${__('Mapped')}</span>
				</div>
				<div class="xp-cr-edit" style="display:none">${sel(evs, c.evaluation_schema, 'xp-ev', 'Evaluation Schema')}${sel(gss, c.grade_schema, 'xp-gs', 'Grading Schema')}</div>
				<div class="xp-cr-act">
					<button class="btn btn-default btn-sm xp-change">${__('Change')}</button>
					<button class="btn btn-default btn-sm xp-remove">${__('Remove')}</button>
					<button class="btn btn-primary btn-sm xp-save-one" style="display:none">${__('Save')}</button>
					<button class="btn btn-default btn-sm xp-cancel" style="display:none">${__('Cancel')}</button>
				</div></div>`;
			const unmapped_row = (c) => {
				const ev = c.suggest_evaluation_schema || '', gs = c.suggest_grade_schema || '';
				return `<div class="xp-cr todo" data-course="${esc(c.course)}">
					${head(c)}
					<div class="xp-cr-edit">${sel(evs, ev, 'xp-ev', 'Evaluation Schema')}${sel(gss, gs, 'xp-gs', 'Grading Schema')}
						<button class="xp-schema-link xp-peek" data-for="xp-ev">${__('View')}</button><button class="xp-schema-link xp-peek" data-for="xp-gs">${__('View')}</button>
						${why(c) ? `<small class="xp-why">${why(c)}</small>` : ''}</div>
					<div class="xp-cr-act"><button class="btn btn-primary btn-sm xp-save-one">${__('Map')}</button></div></div>`;
			};

			const item = (n, done, title, hint, btn, cls, blocked) => `<li class="${done ? 'done' : ''}"><span class="xp-dot">${done ? '✓' : n}</span>
				<div><b>${title}</b><p>${hint}</p></div><div class="xp-actions">${done ? `<span class="xp-pill ok">${done}</span>`
					: `<button class="btn btn-sm btn-primary ${cls}" ${blocked ? `disabled title="${esc(blocked)}"` : ''}>${btn}</button>`}</div></li>`;
			const guide = setup_todo
				? `<div class="xp-guide warn"><b>${__('First, the one-time setup (in this order)')}</b>
					<span>${__('Every exam plan reuses these. Once they exist this checklist goes away.')}</span></div>
					<ol class="xp-check">
					${item(1, su.components && __('{0} created', [su.components]), __('Exam Components'), __('The parts of a course, e.g. Internal, End Term, Re-Exam.'), __('Add components'), 'xp-add-comp')}
					${item(2, su.assessment_types && __('{0} created', [su.assessment_types]), __('Assessment Types'), __('What is marked, e.g. Quiz, Project, End Term Paper.'), __('Add assessment types'), 'xp-add-atype')}
					${item(3, evs.length && __('{0} created', [evs.length]), __('Evaluation Schema'), __('How a course is marked: its components and assessments.'), __('Create Evaluation Schema'), 'xp-new-es',
						!(su.components && su.assessment_types) && __('Add components and assessment types first'))}
					${item(4, gss.length && __('{0} created', [gss.length]), __('Grading Schema'), __('How marks become grades and grade points.'), __('Create Grading Schema'), 'xp-new-gs')}
					</ol>` : '';
			const total = m.courses.length;
			const progress = total ? `<div class="xp-map-progress"><b>${__('{0} of {1} courses mapped', [mapped.length, total])}</b>
				<div class="xp-bar-track"><i style="width:${Math.round(mapped.length * 100 / total)}%"></i></div></div>` : '';
			const suggested = unmapped.filter((c) => c.suggest_evaluation_schema && c.suggest_grade_schema).length;

			$c.html(guide + (total ? `
				<div class="xp-bar">${progress}<span class="xp-grow"></span>
					${missing.length ? '' : `<button class="btn btn-default btn-sm xp-new-es">+ ${__('Evaluation Schema')}</button>
					<button class="btn btn-default btn-sm xp-new-gs">+ ${__('Grading Schema')}</button>`}</div>
				${unmapped.length ? `<div class="xp-cr-group"><div class="xp-cr-title"><h5>${__('Not mapped yet')} <span class="xp-count">${unmapped.length}</span></h5>
					${suggested > 1 ? `<button class="btn btn-primary btn-sm xp-map-all">${__('Map all {0} as suggested', [suggested])}</button>` : ''}</div>
					${unmapped.map(unmapped_row).join('')}</div>` : ''}
				${mapped.length ? `<div class="xp-cr-group"><div class="xp-cr-title"><h5>${__('Mapped')} <span class="xp-count">${mapped.length}</span></h5></div>
					${mapped.map(mapped_row).join('')}</div>` : ''}
				${!unmapped.length ? `<div class="xp-next"><span>✓ ${__('Every course is mapped.')}</span>
					<button class="btn btn-primary xp-go-next">${__('Continue to the exam timetable')} →</button></div>` : ''}`
				: `<div class="xp-guide">${__('No Classes in this term yet. Create Classes first (Programme Management).')}</div>`));

			$c.find('.xp-new-es').on('click', () => this.schema_dialog('Evaluation Schema'));
			$c.find('.xp-new-gs').on('click', () => this.schema_dialog('Grading Schema'));
			$c.find('.xp-add-comp').on('click', () => this.masters_dialog('Exam Component'));
			$c.find('.xp-add-atype').on('click', () => this.masters_dialog('Exam Assessment Type'));
			$c.find('.xp-go-next').on('click', () => this.go('timetable'));
			$c.on('click', '.xp-schema-link', (e) => {
				const $b = $(e.currentTarget);
				if (!$b.data('for')) { this.schema_view($b.data('doctype'), $b.data('name')); return; }
				const $sel = $b.closest('.xp-cr').find('.' + $b.data('for'));
				const name = $sel.val();
				if (!name || name === NEW) { frappe.show_alert({ message: __('Pick a schema first.'), indicator: 'orange' }); return; }
				this.schema_view($sel.data('doctype'), name);
			});
			// A schema just made in the panel goes to every course still without one
			Object.entries(this.prefill || {}).forEach(([doctype, name]) => {
				$c.find(`.xp-cr.todo .xp-select[data-doctype="${doctype}"]`).filter((_, el) => !el.value).val(name);
			});
			this.prefill = {};
			// "+ Create new…" in a dropdown opens the panel; the new schema comes back pre-selected
			$c.on('change', '.xp-select', (e) => {
				if (e.target.value !== NEW) return;
				e.target.value = '';
				this.schema_dialog($(e.target).data('doctype'));
			});

			const save = (rows, changed) => {
				const go = (reason) => call('save_mapping', { exam_plan: this.plan, assignments: JSON.stringify(rows), reason: reason || '' })
					.then(() => {
						frappe.show_alert({ message: rows.length === 1 ? __('{0} mapped', [by_course[rows[0].course].course_name || rows[0].course]) : __('{0} courses mapped', [rows.length]), indicator: 'green' });
						this.refresh();
					});
				if (changed && this.o.settings.require_change_reason) {
					frappe.prompt({ fieldname: 'reason', fieldtype: 'Small Text', label: __('Why are you changing the schemas?'), reqd: 1 },
						(v) => go(v.reason), __('Reason for change'), __('Save'));
				} else go();
			};
			const row_values = ($r) => ({ course: $r.data('course'), evaluation_schema: $r.find('.xp-ev').val(), grade_schema: $r.find('.xp-gs').val() });

			$c.find('.xp-save-one').on('click', (e) => {
				const $r = $(e.currentTarget).closest('.xp-cr'), v = row_values($r);
				if (!v.evaluation_schema || !v.grade_schema) {
					frappe.show_alert({ message: __('Pick both an Evaluation Schema and a Grading Schema.'), indicator: 'orange' });
					return;
				}
				const c = by_course[v.course];
				const changed = c.source === 'saved' && (c.evaluation_schema !== v.evaluation_schema || c.grade_schema !== v.grade_schema);
				if (c.source === 'saved' && !changed) { $r.find('.xp-cancel').trigger('click'); return; }
				save([v], changed);
			});
			$c.find('.xp-map-all').on('click', () => {
				const rows = $c.find('.xp-cr.todo').map((_, r) => row_values($(r))).get().filter((v) => v.evaluation_schema && v.grade_schema);
				frappe.confirm(__('Map {0} courses with the schemas shown?', [rows.length]), () => save(rows, false));
			});
			$c.find('.xp-change').on('click', (e) => {
				const $r = $(e.currentTarget).closest('.xp-cr');
				$r.addClass('editing').find('.xp-cr-view, .xp-change, .xp-remove').hide();
				$r.find('.xp-cr-edit, .xp-save-one, .xp-cancel').show();
			});
			$c.find('.xp-cancel').on('click', (e) => {
				const $r = $(e.currentTarget).closest('.xp-cr'), c = by_course[$r.data('course')];
				$r.find('.xp-ev').val(c.evaluation_schema);
				$r.find('.xp-gs').val(c.grade_schema);
				$r.removeClass('editing').find('.xp-cr-edit, .xp-save-one, .xp-cancel').hide();
				$r.find('.xp-cr-view, .xp-change, .xp-remove').show();
			});
			$c.find('.xp-remove').on('click', (e) => {
				const c = by_course[$(e.currentTarget).closest('.xp-cr').data('course')];
				const warn = this.o.counts.students ? `<br><br>${__('Marks already entered for this course are kept, but they will not be graded until the course is mapped again.')}` : '';
				frappe.confirm(`${__('Remove the schemas from <b>{0}</b>?', [esc(c.course_name || c.course)])}<br>${__('The course moves back to "Not mapped yet" and you can map it again at any time.')}${warn}`,
					() => call('unmap', { exam_plan: this.plan, courses: JSON.stringify([c.course]) }).then(() => {
						frappe.show_alert({ message: __('{0} removed', [c.course_name || c.course]), indicator: 'orange' });
						this.refresh();
					}));
			});
		});
	}

	// Read-only view of a schema, from the mapping step
	schema_view(doctype, name) {
		const grading = doctype === 'Grading Schema';
		const method = 'slcm.slcm.page.examination_result.examination_result.' + (grading ? 'get_grading_schema_details' : 'get_evaluation_schema_details');
		frappe.call({ method, args: { name } }).then((r) => {
			const x = r.message || {};
			const n = (v) => (v === null || v === undefined || v === '' ? '—' : esc(String(+v === +v ? +v : v)));
			const yes = (v) => (v ? `<span class="xp-pill bad">${__('Must pass')}</span>` : '');
			let body;
			if (grading) {
				body = `<div class="xp-sv-stats">
						<span><small>${__('Grading type')}</small><b>${esc(x.grading_type || '—')}</b></span>
						<span><small>${__('Out of')}</small><b>${n(x.maximum_marks)}</b></span>
						<span><small>${__('Grades')}</small><b>${(x.grades || []).length}</b></span></div>
					<table class="xp-sv-table"><thead><tr><th>${__('Grade')}</th><th>${__('Marks')}</th><th class="num">${__('Grade point')}</th><th></th></tr></thead><tbody>
					${(x.grades || []).map((g) => `<tr class="${g.failed ? 'fail' : ''}"><td><b>${esc(g.grade)}</b>${g.qualitative_meaning ? ` <small>${esc(g.qualitative_meaning)}</small>` : ''}</td>
						<td>${n(g.marks_from)} ${g.to_operator === '<' ? __('to under') : __('to')} ${n(g.marks_to)}</td>
						<td class="num">${n(g.grade_point)}</td><td>${g.failed ? `<span class="xp-pill bad">${__('Fail')}</span>` : ''}</td></tr>`).join('')}
					</tbody></table>`;
			} else {
				const comps = x.components || [], asmts = x.assessments || [];
				body = `<div class="xp-sv-stats">
						<span><small>${__('Total marks')}</small><b>${n(x.total_marks)}</b></span>
						<span><small>${__('Pass mark')}</small><b>${n(x.passing_marks)}</b></span>
						<span><small>${__('Components')}</small><b>${comps.length}</b></span></div>
					${comps.map((c) => {
						const rows = asmts.filter((a) => a.component === c.component);
						return `<div class="xp-sv-comp"><div class="xp-sv-comp-head"><b>${esc(c.component_name || c.component)}</b>
							<span>${__('{0} marks', [n(c.effective_max_marks)])}${c.passing_marks ? ' · ' + __('pass {0}', [n(c.passing_marks)]) : ''} ${yes(c.consider_for_pass_fail)}</span></div>
							${rows.length ? `<table class="xp-sv-table"><thead><tr><th>${__('Assessment')}</th><th class="num">${__('Marked out of')}</th><th class="num">${__('Counts as')}</th><th class="num">${__('Pass')}</th></tr></thead><tbody>
							${rows.map((a) => `<tr><td>${esc(a.label || a.type_name || a.assessment_type)} ${yes(a.consider_for_pass_fail)}</td><td class="num">${n(a.maximum_marks)}</td>
								<td class="num">${n(a.effective_marks)}</td><td class="num">${a.passing_marks ? n(a.passing_marks) : '—'}</td></tr>`).join('')}
							</tbody></table>` : `<p class="xp-muted">${__('No assessments')}</p>`}</div>`;
					}).join('')}
					<p class="xp-muted">${__('"Counts as" is what the assessment adds to the total; "Must pass" means a student fails the course if they fail that part.')}</p>`;
			}
			const d = new frappe.ui.Dialog({
				title: `${__(doctype)}: ${name}`,
				size: 'large',
				fields: [{ fieldtype: 'HTML', fieldname: 'body' }],
				primary_action_label: __('Close'),
				primary_action: () => d.hide(),
				secondary_action_label: __('Open full {0}', [__(doctype)]),
				secondary_action: () => { d.hide(); frappe.set_route('Form', doctype, name); },
			});
			d.fields_dict.body.$wrapper.html(`<div class="xp-sv">${x.description ? `<p>${esc(x.description)}</p>` : ''}${body}</div>`);
			d.show();
		});
	}

	// Add several Exam Components / Assessment Types at once, on this page
	masters_dialog(doctype) {
		const comp = doctype === 'Exam Component';
		const [name_f, type_f] = comp ? ['component_name', 'component_type'] : ['type_name', 'assessment_type'];
		const types = comp ? ['Custom', 'Re Exam', 'Makeup'] : ['Default Assessment', 'Assessment', 'ReExam/Makeup Assessment'];
		const data = comp
			? [['Internal', 'Custom'], ['End Term', 'Custom'], ['Re-Exam', 'Re Exam']]
			: [['Quiz', 'Assessment'], ['Project', 'Assessment'], ['End Term Paper', 'Default Assessment'], ['Re-Exam Paper', 'ReExam/Makeup Assessment']];
		const d = new frappe.ui.Dialog({
			title: comp ? __('Add Exam Components') : __('Add Assessment Types'), size: 'large',
			fields: [
				{ fieldtype: 'HTML', options: `<p class="text-muted">${comp
					? __('Custom = a regular part of the course. Re Exam / Makeup = a paper written later that can replace a part. Example rows are filled in; change or delete them.')
					: __('Assessment = internal work. Default Assessment = the main paper. ReExam/Makeup Assessment = the re-exam paper. Example rows are filled in; change or delete them.')}</p>` },
				{ fieldname: 'rows', fieldtype: 'Table', in_place_edit: 1, data: data.map(([n, t]) => ({ [name_f]: n, [type_f]: t })), fields: [
					{ fieldname: name_f, label: __('Name'), fieldtype: 'Data', reqd: 1, in_list_view: 1, columns: 6 },
					{ fieldname: type_f, label: __('Type'), fieldtype: 'Select', options: types.join('\n'), reqd: 1, in_list_view: 1, columns: 4 },
				] },
			],
			primary_action_label: __('Add'),
			primary_action: (v) => {
				const docs = (v.rows || []).filter((r) => r[name_f]).map((r) => ({ doctype, [name_f]: r[name_f], [type_f]: r[type_f], is_active: 1 }));
				if (!docs.length) { frappe.msgprint(__('Add at least one row.')); return; }
				frappe.call({ method: 'frappe.client.insert_many', args: { docs }, freeze: true }).then(() => {
					d.hide();
					frappe.show_alert({ message: __('{0} added', [docs.length]), indicator: 'green' });
					this.refresh();
				});
			},
		});
		d.show();
	}

	// Create a schema in a panel on this page (no leaving the plan)
	schema_dialog(doctype) {
		const evaluation = doctype === 'Evaluation Schema';
		const num = (fieldname, label, extra) => Object.assign({ fieldname, label, fieldtype: 'Float', in_list_view: 1 }, extra || {});
		const fields = evaluation ? [
			{ fieldname: 'schema_name', label: __('Schema Name'), fieldtype: 'Data', reqd: 1, description: __('For example Theory 100 (40 internal + 60 end term)') },
			{ fieldtype: 'Column Break' },
			num('total_marks', __('Total Marks'), { default: 100, in_list_view: 0, description: __('Worked out from the component marks on save') }),
			{ fieldtype: 'Column Break' },
			num('passing_marks', __('Passing Marks'), { default: 40, in_list_view: 0 }),
			{ fieldtype: 'Section Break', label: __('Components'), description: __('The parts of the course, e.g. Internal 40 and End Term 60.') },
			{ fieldname: 'schema_components', fieldtype: 'Table', cannot_add_rows: 0, in_place_edit: 1, data: [], fields: [
				{ fieldname: 'component', label: __('Component'), fieldtype: 'Link', options: 'Exam Component', reqd: 1, in_list_view: 1, columns: 3 },
				num('effective_max_marks', __('Max Marks'), { columns: 2 }), num('weightage', __('Weightage'), { columns: 1 }),
				num('passing_marks', __('Passing Marks'), { columns: 2 }),
				{ fieldname: 'consider_for_pass_fail', label: __('Must pass'), fieldtype: 'Check', in_list_view: 1, columns: 1 },
			] },
			{ fieldtype: 'Section Break', label: __('Assessments'), description: __('What is marked inside each component, e.g. Quiz 20 and Project 20 under Internal.') },
			{ fieldname: 'assessment_configs', fieldtype: 'Table', in_place_edit: 1, data: [], fields: [
				{ fieldname: 'component', label: __('Component'), fieldtype: 'Link', options: 'Exam Component', reqd: 1, in_list_view: 1, columns: 2 },
				{ fieldname: 'assessment_type', label: __('Assessment Type'), fieldtype: 'Link', options: 'Exam Assessment Type', reqd: 1, in_list_view: 1, columns: 2 },
				{ fieldname: 'label', label: __('Label'), fieldtype: 'Data', in_list_view: 1, columns: 1 },
				num('maximum_marks', __('Max Marks'), { columns: 1 }), num('effective_marks', __('Effective'), { columns: 1 }),
				num('passing_marks', __('Pass'), { columns: 1 }),
				{ fieldname: 'consider_for_pass_fail', label: __('Must pass'), fieldtype: 'Check', in_list_view: 1, columns: 1 },
			] },
			{ fieldtype: 'HTML', options: `<p class="text-muted small">${__('Re-exam papers and calculation settings can be added later on the full Evaluation Schema form.')}</p>` },
		] : [
			{ fieldname: 'grading_schema_name', label: __('Schema Code'), fieldtype: 'Data', reqd: 1, description: __('For example G10-100') },
			{ fieldtype: 'Column Break' },
			{ fieldname: 'schema_name', label: __('Name'), fieldtype: 'Data' },
			{ fieldtype: 'Column Break' },
			num('maximum_marks', __('Maximum Marks'), { default: 100, reqd: 1, in_list_view: 0 }),
			{ fieldname: 'grading_type', label: __('Grading Type'), fieldtype: 'Select', options: 'Absolute\nRelative-Manual\nRelative-Auto', default: 'Absolute' },
			{ fieldtype: 'Section Break', label: __('Grades'), description: __('An example 10-point scale is filled in; change it to your rules. Tick Failed on fail grades.') },
			{ fieldname: 'grades', fieldtype: 'Table', in_place_edit: 1, fields: [
				{ fieldname: 'grade', label: __('Grade'), fieldtype: 'Data', reqd: 1, in_list_view: 1, columns: 1 },
				{ fieldname: 'from_operator', label: __('From'), fieldtype: 'Select', options: '>=\n>', default: '>=', in_list_view: 1, columns: 1 },
				num('marks_from', __('Marks From'), { reqd: 1, columns: 2 }),
				{ fieldname: 'to_operator', label: __('To'), fieldtype: 'Select', options: '<=\n<', default: '<', in_list_view: 1, columns: 1 },
				num('marks_to', __('Marks To'), { reqd: 1, columns: 2 }),
				num('grade_point', __('Grade Point'), { reqd: 1, columns: 1 }),
				{ fieldname: 'failed', label: __('Failed'), fieldtype: 'Check', in_list_view: 1, columns: 1 },
			], data: [['O', 90, 100, 10], ['A+', 80, 90, 9], ['A', 70, 80, 8], ['B+', 60, 70, 7], ['B', 50, 60, 6], ['C', 40, 50, 5], ['F', 0, 40, 0]]
				.map(([grade, a, b, gp]) => ({ grade, from_operator: '>=', marks_from: a, to_operator: b === 100 ? '<=' : '<', marks_to: b, grade_point: gp, failed: grade === 'F' ? 1 : 0 })) },
		];
		const d = new frappe.ui.Dialog({
			title: __('New {0}', [__(doctype)]), size: 'extra-large', fields,
			secondary_action_label: __('Open full form instead'),
			secondary_action: () => { d.hide(); frappe.new_doc(doctype); },
			primary_action_label: __('Create'),
			primary_action: (v) => {
				const doc = Object.assign({ doctype }, v);
				const clean = (rows, keys) => (rows || []).filter((r) => keys.every((k) => r[k] !== undefined && r[k] !== null && r[k] !== ''))
					.map(({ name, idx, __islocal, __checked, ...r }) => r);
				if (evaluation) {
					doc.schema_components = clean(v.schema_components, ['component']);
					doc.assessment_configs = clean(v.assessment_configs, ['component', 'assessment_type']);
					if (!doc.schema_components.length) { frappe.msgprint(__('Add at least one component.')); return; }
				} else {
					doc.grades = clean(v.grades, ['grade']);
					if (!doc.grades.length) { frappe.msgprint(__('Add at least one grade.')); return; }
				}
				frappe.call({ method: 'frappe.client.insert', args: { doc }, freeze: true }).then((r) => {
					d.hide();
					frappe.show_alert({ message: __('{0} {1} created and picked for unmapped courses — check and Save mapping', [__(doctype), r.message.name]), indicator: 'green' });
					this.prefill = Object.assign(this.prefill || {}, { [doctype]: r.message.name });
					this.refresh();
				});
			},
		});
		d.show();
	}

	// ── 2. Exam timetable ──────────────────────────────────────────────
	// Two tabs laid out like the office's Excel sheets: the classroom allocation
	// sheet and the Continuing Evaluation Schedule
	render_timetable() {
		call('get_timetable', { exam_plan: this.plan }).then((t) => {
			this.tt = t;
			if (!this.tt_tab) {
				try { this.tt_tab = localStorage.getItem('xp-tt-tab'); } catch (e) { /* storage blocked */ }
				this.tt_tab = ['evaluation', 'barcodes'].includes(this.tt_tab) ? this.tt_tab : 'timetable';
			}
			this.$body.html(`<div class="xp-card">
				<div class="xp-rtabs">
					<button class="xp-rtab" data-tab="timetable">${__('Exam timetable')}</button>
					<button class="xp-rtab" data-tab="evaluation">${__('Continuing Evaluation Schedule')}</button>
					<button class="xp-rtab" data-tab="barcodes">${__('Barcodes')}</button>
				</div>
				<div class="xp-tab" data-tab="timetable"></div><div class="xp-tab" data-tab="evaluation"></div><div class="xp-tab" data-tab="barcodes"></div></div>`);
			// only this step's own tab buttons/panes, never .xp-tab/.xp-rtab nested in their content
			const $card = this.$body.children('.xp-card');
			const $btns = $card.children('.xp-rtabs').children('.xp-rtab');
			const $panes = $card.children('.xp-tab');
			const show = () => {
				$btns.each((_, el) => $(el).toggleClass('on', $(el).data('tab') === this.tt_tab));
				$panes.each((_, el) => { const on = $(el).data('tab') === this.tt_tab; $(el).toggleClass('on', on).toggle(on); });
			};
			$btns.on('click', (e) => {
				this.tt_tab = $(e.currentTarget).data('tab');
				try { localStorage.setItem('xp-tt-tab', this.tt_tab); } catch (err) { /* storage blocked */ }
				show();
			});
			// like a spreadsheet: a click anywhere in a cell edits it (cursor at the end)
			this.$body.on('click', '.xp-sheet td', (e) => {
				if ($(e.target).closest('.xp-in, button, select, a, input').length) return;
				const el = $(e.currentTarget).find('.xp-in')[0];
				if (!el) return;
				el.focus();
				el.setSelectionRange(el.value.length, el.value.length);
			});
			show();
			this.allocation_sheet(this.$body.find('.xp-tab[data-tab="timetable"]'), t);
			this.render_evaluation_schedule(this.$body.find('.xp-tab[data-tab="evaluation"]'), t);
			this.render_barcodes(this.$body.find('.xp-tab[data-tab="barcodes"]'));
		});
	}

	open_import_log(sheet) {
		frappe.set_route('List', 'Exam Sheet Import Log', { exam_plan: this.plan, sheet });
	}

	download(method, args) {
		const q = $.param({ exam_plan: this.plan, ...(args || {}) });
		window.open(`/api/method/${API}${method}?${q}`);
	}

	// Sheet import: Check sheet previews (problems listed, downloadable); the second click
	// imports the lines that pass and skips the rest. Every import goes to Exam Sheet Import Log.
	sheet_import_dialog(o) {
		let checked = null;
		const d = new frappe.ui.Dialog({
			title: o.title, size: 'large',
			fields: [
				{ fieldtype: 'HTML', options: `<p class="text-muted small">${o.help}</p>` },
				{ fieldname: 'file_url', fieldtype: 'Attach', label: __('Excel sheet (.xlsx)'), reqd: 1,
				  onchange: () => { checked = null; d.fields_dict.preview.$wrapper.html(''); d.set_primary_action(__('Check sheet'), run); d.get_primary_btn().removeClass('hide'); } },
				...(o.fields || []),
				{ fieldname: 'preview', fieldtype: 'HTML' },
			],
			secondary_action_label: __('Close'),
			secondary_action: () => d.hide(),
		});
		const args = () => ({ exam_plan: this.plan, ...d.get_values(), ...(o.args ? o.args(d) : {}) });
		const run = () => {
			if (!d.get_values()) return;
			const apply = checked ? 1 : 0;
			call(o.method, { ...args(), apply }).then((r) => {
				if (apply) {
					d.hide();
					const log = r.log ? ` <a href="/desk/exam-sheet-import-log/${encodeURIComponent(r.log)}">${__('Import log')}</a>` : '';
					frappe.show_alert({ message: (r.skipped ? __('{0} imported, {1} skipped.', [r.imported, r.skipped]) : __('{0} imported.', [r.imported])) + log,
						indicator: r.skipped ? 'orange' : 'green' }, 10);
					o.done(r);
					return;
				}
				checked = r;
				const $p = d.fields_dict.preview.$wrapper.html(o.preview(r));
				$p.find('.xp-dl-issues').on('click', () => this.download('download_import_issues', { ...args(), sheet: o.sheet }));
				const label = o.apply_label(r);
				if (label) d.set_primary_action(label, run);
				else d.get_primary_btn().addClass('hide');
			});
		};
		d.set_primary_action(__('Check sheet'), run);
		d.$wrapper.find('.modal-footer').prepend(`<a class="btn btn-link btn-sm xp-log-link" href="/desk/exam-sheet-import-log?exam_plan=${encodeURIComponent(this.plan)}" target="_blank">${__('Import log')}</a>`);
		d.show();
	}

	import_timetable_dialog(reexam) {
		const level = { error: 'bad', warning: 'warn', info: 'info' };
		this.sheet_import_dialog({
			title: reexam ? __('Import re-exam timetable') : __('Import exam timetable'), method: 'import_timetable', sheet: reexam ? 'reexam' : 'timetable',
			args: () => (reexam ? { reexam: 1 } : {}),
			help: __('The classroom allocation sheet (same format as Download sheet). It replaces this plan\'s {0} timetable. Papers, rooms and invigilators that are not Course / Venue Master / Faculty records are kept as written.', [reexam ? __('re-exam') : __('exam')]),
			fields: [{ fieldname: 'duration_hours', fieldtype: 'Float', label: __('Exam length (hours)'), default: 3,
			           description: __('Start times come from the session headers; end time = start + this.') }],
			apply_label: (r) => (!r.valid_lines ? null : r.error_lines
				? __('Import {0} valid line(s), skip {1}', [r.valid_lines, r.error_lines]) : __('Replace timetable')),
			preview: (r) => `<div class="xp-alert ${r.error_lines ? 'bad' : 'ok'}">${__('{0} line(s) over {1} day(s): {2} course(s), {3} paper(s) kept as text.', [r.lines, r.days, r.courses, r.text_only])}
				${r.error_lines ? ' ' + __('{0} line(s) have a problem and will be skipped; {1} line(s) are ready.', [r.error_lines, r.valid_lines]) : ' ' + __('All lines are ready.')}</div>
				${r.issues.length ? `<div class="xp-bar" style="margin-top:8px"><span class="xp-muted">${__('{0} note(s)', [r.issues.length])}</span><span class="xp-grow"></span>
					<button class="btn btn-default btn-xs xp-dl-issues">${__('Download problems')}</button></div>
				<div class="xp-table" style="max-height:300px;overflow:auto;margin-top:6px"><table class="table table-sm"><thead><tr><th>${__('Sheet rows')}</th><th></th><th>${__('Note')}</th></tr></thead><tbody>
				${r.issues.map((x) => `<tr><td>${esc(x.sheet_rows.length > 6 ? x.sheet_rows.slice(0, 6).join(', ') + ' … (' + x.sheet_rows.length + ')' : x.sheet_rows.join(', '))}</td><td><span class="xp-pill ${level[x.level]}">${esc(x.level)}</span></td><td>${esc(x.message)}</td></tr>`).join('')}</tbody></table></div>` : ''}`,
			done: () => this.refresh(),
		});
	}

	// Whether students can see the (re-)exam timetable, with the switch
	publish_bar($el, published, reexam, show_invigilator) {
		const what = reexam ? __('re-exam timetable') : __('timetable');
		const $bar = $(`<div class="xp-pub-bar ${published ? 'on' : ''}">
			<span><b>${published ? '● ' + (show_invigilator ? __('Published with invigilators') : __('Published without invigilators')) : '○ ' + __('Not published')}</b>
			${published ? __('Students can see this {0} on the portal.', [what]) : __('Students cannot see this {0} yet. Publish it when the dates are final.', [what])}</span>
			<span class="xp-grow"></span>
			${published ? `<button class="btn btn-sm btn-default xp-pub-change">${__('Change')}</button>
				<button class="btn btn-sm btn-default xp-pub-hide">${__('Hide from students')}</button>`
				: `<button class="btn btn-sm btn-primary xp-pub-open">${__('Publish to students')}</button>`}</div>`).appendTo($el);
		const save = (pub, invig) => call('set_timetable_published', {
			exam_plan: this.plan, published: pub, reexam: reexam ? 1 : 0, show_invigilator: invig ? 1 : 0,
		}).then(() => {
			frappe.show_alert({ message: !pub ? __('Hidden from students') : invig ? __('Published with invigilator names') : __('Published without invigilator names'), indicator: 'green' });
			this.render();
		});
		const ask = () => {
			const d = new frappe.ui.Dialog({
				title: published ? __('Change what students see') : __('Publish the {0}', [what]),
				fields: [
					{ fieldtype: 'HTML', options: `<p>${__('Students will see their exam date, time and room on the portal. Save your changes to the timetable first.')}</p>` },
					{ fieldname: 'invigilator', fieldtype: 'Select', label: __('Invigilator names'), reqd: 1,
					  options: [__('Without invigilator'), __('With invigilator')].join('\n'),
					  default: show_invigilator ? __('With invigilator') : __('Without invigilator'),
					  description: __('With invigilator: each student also sees who invigilates their room.') },
				],
				primary_action_label: published ? __('Save') : __('Publish'),
				primary_action: (v) => { d.hide(); save(1, v.invigilator === __('With invigilator')); },
			});
			d.show();
		};
		$bar.find('.xp-pub-open, .xp-pub-change').on('click', ask);
		$bar.find('.xp-pub-hide').on('click', () => save(0, 0));
	}

	// Exam timetable as the classroom allocation sheet: a grey row per day, then
	// Sl. No. | Date | Venue | Year | Forenoon Session | ID Nos. From | To | Invigilator
	// | Date | the same for the Afternoon. Each line is one room (Exam Course Schedule row).
	// o.reexam: the re-exam timetable (Exam Plan › Re-exam Schedules), students = those registered
	allocation_sheet($el, t, o = {}) {
		const rx = !!o.reexam;
		const SESS = ['Forenoon', 'Afternoon'];
		const DEF = { Forenoon: ['10:00', '13:00'], Afternoon: ['14:30', '17:30'] };
		const key = (v) => String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
		let seq = 0;
		const lines = t.rows.map((r, i) => ({
			...r, _k: ++seq, _src: i,
			session: r.session || (r.exam_date ? (r.start_time && r.start_time >= '12:00' ? 'Afternoon' : 'Forenoon') : ''),
		}));
		const find = (k) => lines.find((l) => l._k === +k);
		// session times: the most used start / end of each session's lines
		const times = {};
		SESS.forEach((s) => {
			const own = lines.filter((l) => l.exam_date && l.session === s);
			const top = (fld) => {
				const c = {};
				own.forEach((l) => { if (l[fld]) c[l[fld]] = (c[l[fld]] || 0) + 1; });
				return Object.keys(c).sort((a, b) => c[b] - c[a])[0];
			};
			times[s] = [top('start_time') || DEF[s][0], top('end_time') || DEF[s][1]];
		});
		const course_name = {}, by_course = {}, by_venue = {};
		(t.courses || []).forEach((c) => { course_name[c.name] = c.course_name; });
		lines.forEach((l) => { if (l.course && l.course_name) course_name[l.course] = l.course_name; });
		Object.entries(course_name).forEach(([n, label]) => { by_course[label.toLowerCase()] = n; by_course[n.toLowerCase()] = n; });
		t.venues.forEach((v) => { by_venue[key(v.name)] = v; });
		const fac_label = (id) => (t.faculty.find((x) => String(x.name) === String(id)) || {}).label || id;
		const paper_of = (l) => l.paper || course_name[l.course] || l.course || '';
		const venue_of = (l) => l.venue || l.hall || '';
		const inv_of = (l) => (l.invigilator ? fac_label(l.invigilator) : l.invigilator_name || '');
		const uniq = (a) => [...new Set(a.filter(Boolean))].sort();
		const years = () => uniq([...lines.map((l) => l.programme_year), ...(t.programmes || [])]);
		const extra_days = new Set();
		const f = { day: '', session: '', venue: '', year: '', q: '' };
		let issues = {}, summary = null;

		$el.addClass('xp-alloc').html(`
			<div class="xp-bar xp-tools">
				<button class="btn btn-default btn-sm xp-dl">${__('Download sheet')}</button>
				<button class="btn btn-default btn-sm xp-im">${__('Import sheet')}</button>
				<button class="btn btn-default btn-sm xp-log">${__('Import log')}</button>
				<button class="btn btn-default btn-sm xp-day-add">+ ${__('Exam day')}</button>
				<button class="btn btn-default btn-sm xp-clear-tt">${__('Clear timetable')}</button>
				${frappe.model.can_create('Faculty') ? `<button class="btn btn-default btn-sm xp-new-inv">+ ${__('Invigilator')}</button>` : ''}
				<span class="xp-grow"></span>
				<button class="btn btn-default btn-sm xp-run-check">${__('Check')}</button>
				<button class="btn btn-primary btn-sm xp-save-tt">${rx ? __('Save re-exam timetable') : __('Save timetable')}</button>
			</div>
			<div class="xp-pub"></div>
			<div class="xp-bar xp-filters">
				<label>${__('Day')}<select class="form-control input-sm" data-f="day"></select></label>
				<label>${__('Session')}<select class="form-control input-sm" data-f="session"><option value="">${__('Both')}</option>${SESS.map((s) => `<option value="${s}">${__(s)}</option>`).join('')}</select></label>
				<label>${__('Venue')}<select class="form-control input-sm" data-f="venue"></select></label>
				<label>${__('Year')}<select class="form-control input-sm" data-f="year"></select></label>
				<label>${__('Course / paper')}<input class="form-control input-sm" data-f="q" placeholder="${__('Search')}"></label>
				<span class="xp-count-lines xp-muted"></span>
				<button class="btn btn-default btn-xs xp-clear-f">${__('Clear filters')}</button>
			</div>
			<div class="xp-unsched"></div>
			<div class="xp-sheet"></div>
			<div class="xp-issues"></div>`);
		this.publish_bar($el.find('.xp-pub'), t.published, rx, t.show_invigilator);

		// ── one styled dropdown for Venue / Year / Course / Invigilator cells ──
		$('.xp-pick').remove();
		const $pick = $('<div class="xp-pick"></div>').appendTo(document.body).hide();
		let pick_el = null, pick_items = [], pick_i = 0;
		const SOURCES = {
			venue: () => t.venues.map((v) => ({ value: v.name, hint: __('{0} seats', [v.capacity || 0]) })),
			programme_year: () => years().map((y) => ({ value: y })),
			paper: () => Object.entries(course_name).map(([n, label]) => ({ value: label, hint: n })),
			invigilator: () => t.faculty.map((x) => ({ value: x.label })),
		};
		const hide_pick = () => { $pick.hide(); pick_el = null; };
		const show_pick = (el, typed) => {
			const src = SOURCES[$(el).data('f')];
			if (!src) return hide_pick();
			const q = typed ? el.value.trim().toLowerCase() : '';
			pick_items = src().filter((x) => !q || `${x.value} ${x.hint || ''}`.toLowerCase().includes(q)).slice(0, 60);
			if (!pick_items.length) return hide_pick();
			pick_el = el;
			pick_i = Math.max(0, pick_items.findIndex((x) => x.value === el.value.trim()));
			const r = el.getBoundingClientRect();
			$pick.html(pick_items.map((x, i) => `<div class="xp-pick-i ${i === pick_i ? 'on' : ''}" data-i="${i}"><span>${esc(x.value)}</span>${x.hint ? `<small>${esc(x.hint)}</small>` : ''}</div>`).join(''))
				.css({ top: r.bottom + window.scrollY + 2, left: r.left + window.scrollX, minWidth: Math.max(r.width, 220) }).show();
		};
		const choose = (i) => {
			const el = pick_el, x = pick_items[i];
			if (!el || !x) return;
			el.value = x.value;
			hide_pick();
			$(el).trigger('change');
		};
		$pick.on('mousedown', '.xp-pick-i', (e) => { e.preventDefault(); choose(+$(e.currentTarget).data('i')); });
		$el.on('focus', '.xp-sheet .xp-in', (e) => show_pick(e.target, false));
		$el.on('input', '.xp-sheet .xp-in', (e) => show_pick(e.target, true));
		$el.on('blur', '.xp-sheet .xp-in', () => setTimeout(() => { if (!$(document.activeElement).is('.xp-in[data-f]')) hide_pick(); }, 120));
		$el.on('keydown', '.xp-sheet .xp-in', (e) => {
			const open = pick_el === e.target && $pick.is(':visible');
			if (open && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
				e.preventDefault();
				pick_i = (pick_i + (e.key === 'ArrowDown' ? 1 : -1) + pick_items.length) % pick_items.length;
				$pick.find('.xp-pick-i').removeClass('on').eq(pick_i).addClass('on')[0].scrollIntoView({ block: 'nearest' });
			} else if (open && e.key === 'Enter') {
				e.preventDefault();
				choose(pick_i);
			} else if (e.key === 'Escape') {
				hide_pick();
			} else if (e.key === 'Enter' && ['venue', 'invigilator', 'programme_year'].includes($(e.target).data('f'))) {
				e.preventDefault();
				e.target.blur();
			}
		});

		const fill_filters = () => {
			const opt = (all, values, cur, label) => `<option value="">${all}</option>` + values.map((v) => `<option value="${esc(v)}" ${v === cur ? 'selected' : ''}>${esc(label ? label(v) : v)}</option>`).join('');
			$el.find('[data-f="day"]').html(opt(__('All days'), days(), f.day, (d) => moment(d).format('DD.MM.YYYY, ddd')));
			$el.find('[data-f="venue"]').html(opt(__('All venues'), uniq(lines.filter((l) => l.exam_date).map(venue_of)), f.venue));
			$el.find('[data-f="year"]').html(opt(__('All years'), uniq(lines.filter((l) => l.exam_date).map((l) => l.programme_year)), f.year));
		};
		const days = () => [...new Set([...lines.filter((l) => l.exam_date).map((l) => l.exam_date), ...extra_days])].sort();
		const match = (l) => (!f.venue || venue_of(l) === f.venue)
			&& (!f.year || l.programme_year === f.year)
			&& (!f.q || `${paper_of(l)} ${l.course || ''}`.toLowerCase().includes(f.q.toLowerCase()));
		const line_filter = () => f.venue || f.year || f.q;

		const cell_cls = (l) => ((issues[l._k] || []).some((x) => x.bad) ? 'xp-bad' : (issues[l._k] || []).length ? 'xp-warn' : '');
		const area = (l, fld, value, ph) => `<textarea class="xp-in" rows="1" data-k="${l._k}" data-f="${fld}" placeholder="${ph || ''}">${esc(value)}</textarea>`;
		const side = (l) => {
			const cls = cell_cls(l);
			const tag = l.course
				? `<span class="xp-ctag" title="${__('Linked course')}">${esc(course_name[l.course] || l.course)} · ${rx ? __('{0} registered', [l.students || 0]) : __('{0} students', [l.students || 0])}<button class="xp-unlink" data-k="${l._k}" title="${__('Unlink course')}">×</button></span>`
				: '';
			return `<td class="${cls} ${l.hall && !l.venue ? 'xp-txt' : ''}" title="${l.hall && !l.venue ? esc(__('Not a Venue Master room: not checked for clashes or seats')) : ''}">${area(l, 'venue', venue_of(l))}</td>
				<td class="${cls}">${area(l, 'programme_year', l.programme_year)}</td>
				<td class="${cls} xp-paper-c ${!l.course && paper_of(l) ? 'xp-txt' : ''}" title="${!l.course && paper_of(l) ? esc(__('Not a Course: kept as text. Pick a course from the list to link it.')) : ''}">
					${area(l, 'paper', paper_of(l), __('Course / paper'))}
					${tag ? `<div class="xp-sub">${tag}</div>` : ''}<span class="xp-ln-act"><button class="xp-dup" data-k="${l._k}" title="${__('Another room for this paper')}">+ ${__('Room')}</button><button class="xp-del" data-k="${l._k}" title="${__('Remove')}">×</button></span></td>
				<td class="${cls}">${area(l, 'id_from', l.id_from, __('All students'))}</td>
				<td class="${cls}">${area(l, 'id_to', l.id_to)}</td>
				<td class="${cls} ${l.invigilator_name && !l.invigilator ? 'xp-txt' : ''}">${area(l, 'invigilator', inv_of(l))}</td>`;
		};

		const draw = () => {
			hide_pick();
			fill_filters();
			const all_days = days();
			const sides = f.session ? [f.session] : SESS;
			const N = 2 + sides.length * 6 + (sides.length - 1);
			const head = sides.map((s, j) => `${j ? `<th>${__('Date')}</th>` : ''}<th>${__('Venue')}</th><th>${__('Year')}</th>
				<th class="xp-sess">${__(s + ' Session')}<span><input type="time" class="xp-st" data-s="${s}" data-j="0" value="${times[s][0]}"> – <input type="time" class="xp-st" data-s="${s}" data-j="1" value="${times[s][1]}"></span></th>
				<th>${__('ID Nos.')}<br>${__('From')}</th><th>${__('ID Nos.')}<br>${__('To')}</th><th>${__('Invigilator')}</th>`).join('');
			const cols = sides.map((s, j) => `${j ? '<col style="width:100px">' : ''}<col style="width:150px"><col style="width:150px"><col style="width:260px"><col style="width:105px"><col style="width:105px"><col style="width:150px">`).join('');
			let body = '', shown = 0, total = 0;
			all_days.forEach((d, n) => {
				const per = sides.map((s) => lines.filter((l) => l.exam_date === d && l.session === s));
				total += per.reduce((a, p) => a + p.length, 0);
				if (f.day && d !== f.day) return;
				const vis = per.map((p) => p.filter(match));
				if (line_filter() && !vis.some((p) => p.length)) return;
				shown += vis.reduce((a, p) => a + p.length, 0);
				const k = Math.max(1, ...vis.map((p) => p.length));
				const date_cell = `<td class="xp-dt" rowspan="${k}">${moment(d).format('DD.MM.YYYY')}<br>${moment(d).format('dddd')}</td>`;
				body += `<tr class="xp-day"><td colspan="${N}"><div class="xp-day-in"><b>${moment(d).format('dddd, Do MMMM YYYY')}</b>
					${sides.map((s) => `<button class="btn btn-default btn-xs xp-add" data-d="${d}" data-s="${s}">+ ${__('{0} line', [__(s)])}</button>`).join('')}
					<button class="btn btn-default btn-xs xp-day-del" data-d="${d}">${__('Remove day')}</button></div></td></tr>`;
				for (let i = 0; i < k; i++) {
					body += '<tr>' + (i ? '' : `<td class="xp-sl" rowspan="${k}">${n + 1}</td>${date_cell}`);
					vis.forEach((p, j) => {
						if (j && !i) body += date_cell;
						if (p[i]) body += side(p[i]);
						else if (i === p.length) body += `<td class="xp-blank" colspan="6" rowspan="${k - i}">${p.length ? '' : `<span class="xp-muted">${__('No {0} papers', [__(sides[j]).toLowerCase()])}</span>`}</td>`;
					});
					body += '</tr>';
				}
			});
			$el.find('.xp-sheet').html(`<table><colgroup><col style="width:50px"><col style="width:100px">${cols}</colgroup>
				<thead><tr><th class="xp-sl">${__('Sl. No.')}</th><th class="xp-dt">${__('Date')}</th>${head}</tr></thead>
				<tbody>${body || `<tr><td colspan="${N}" class="xp-none">${all_days.length ? __('Nothing matches the filters.') : __('No exam days yet. Add an exam day, or import the sheet.')}</td></tr>`}</tbody></table>`);
			const filtered = f.day || f.session || line_filter();
			$el.find('.xp-count-lines').text(filtered ? __('Showing {0} of {1} lines', [shown, total]) : __('{0} lines', [total]));
			$el.find('.xp-clear-f').toggle(!!filtered);

			const todo = lines.filter((l) => !l.exam_date && (l.course || l.paper));
			$el.find('.xp-unsched').html(todo.length ? `<div class="xp-soft"><span class="xp-muted">${rx ? __('Needs a re-exam date') : __('Not in the timetable yet')}:</span>
				${todo.map((l) => `<button class="btn btn-default btn-xs xp-place" data-k="${l._k}">${esc(paper_of(l))}${rx ? ` <small>(${__('{0} failed, {1} registered', [l.failed || 0, l.students || 0])})</small>` : ''} +</button>`).join(' ')}</div>` : '');

			const list = lines.flatMap((l) => (issues[l._k] || []).map((x) => ({ ...x, l })));
			$el.find('.xp-issues').html(summary === null ? '' : list.length
				? `<div class="xp-alert ${summary ? 'bad' : 'ok'}">${summary ? __('{0} problem(s) to fix before saving.', [summary]) : __('No clashes.')}
					<ul>${list.map((x) => `<li class="${x.bad ? 'bad' : ''}">${moment(x.l.exam_date).format('DD.MM.YYYY')} · ${__(x.l.session)} · ${esc(venue_of(x.l))} · <b>${esc(paper_of(x.l))}</b>: ${esc(x.message)}</li>`).join('')}</ul></div>`
				: `<div class="xp-alert ok">${__('No clashes.')}</div>`);
		};

		// rows in sheet order (date, Forenoon before Afternoon), with the session times
		const payload = () => {
			const order = [...lines].sort((a, b) => (a.exam_date ? 0 : 1) - (b.exam_date ? 0 : 1)
				|| String(a.exam_date || '').localeCompare(String(b.exam_date || ''))
				|| SESS.indexOf(a.session) - SESS.indexOf(b.session) || lines.indexOf(a) - lines.indexOf(b));
			return { order, rows: order.map((l) => ({
				course: l.course || '', paper: l.paper || '', programme_year: l.programme_year || '',
				exam_date: l.exam_date || '', session: l.exam_date ? l.session : '',
				start_time: l.exam_date ? times[l.session][0] : '', end_time: l.exam_date ? times[l.session][1] : '',
				venue: l.venue || '', hall: l.hall || '', seat_capacity: l.seat_capacity || '',
				invigilator: l.invigilator || '', invigilator_name: l.invigilator_name || '',
				id_from: l.id_from || '', id_to: l.id_to || '',
			})) };
		};
		const take_check = (res, line_of) => {
			issues = {};
			[...res.errors.map((x) => ({ ...x, bad: 1 })), ...res.warnings].forEach((x) => {
				const l = line_of(x.row - 1);
				if (l) (issues[l._k] = issues[l._k] || []).push(x);
			});
			summary = res.errors.length;
		};
		if (t.rows.some((r) => r.exam_date)) take_check(t.check, (i) => lines.find((l) => l._src === i));

		$el.on('change', '.xp-sheet .xp-in', (e) => {
			const l = find($(e.target).data('k')), fld = $(e.target).data('f'), v = e.target.value.trim();
			if (!l) return;
			if (fld === 'paper') {
				// a course's name links the course; other text keeps the current link
				const c = by_course[v.toLowerCase()];
				if (c) l.course = c;
				if (!v) l.course = '';
				l.paper = l.course && course_name[l.course] === v ? '' : v;
			} else if (fld === 'venue') {
				const m = by_venue[key(v)];
				Object.assign(l, { venue: m ? m.name : '', hall: m ? '' : v, seat_capacity: m ? m.capacity : '' });
			} else if (fld === 'invigilator') {
				const x = t.faculty.find((y) => y.label.toLowerCase() === v.toLowerCase() || String(y.name) === v);
				Object.assign(l, { invigilator: x ? x.name : '', invigilator_name: x ? '' : v });
			} else {
				l[fld] = v;
			}
			if (['paper', 'venue', 'invigilator'].includes(fld)) draw();
		});
		$el.on('click', '.xp-unlink', (e) => {
			const l = find($(e.currentTarget).data('k'));
			l.paper = paper_of(l);
			l.course = '';
			draw();
		});
		$el.on('change', '.xp-st', (e) => { times[$(e.target).data('s')][+$(e.target).data('j')] = e.target.value; });
		$el.on('change input', '.xp-filters [data-f]', (e) => {
			const fld = $(e.target).data('f');
			if (f[fld] === e.target.value) return;
			f[fld] = e.target.value;
			draw();
		});
		$el.find('.xp-clear-f').on('click', () => {
			Object.keys(f).forEach((x) => { f[x] = ''; });
			$el.find('.xp-filters [data-f]').val('');
			draw();
		});
		const new_line = (d, s, from) => ({ _k: ++seq, course: '', paper: '', programme_year: '', venue: '', hall: '', id_from: '', id_to: '',
			invigilator: '', invigilator_name: '', seat_capacity: '', students: 0, ...(from || {}), exam_date: d, session: s });
		$el.on('click', '.xp-add', (e) => {
			const l = new_line($(e.currentTarget).data('d'), $(e.currentTarget).data('s'));
			lines.push(l);
			Object.assign(f, { venue: '', year: '', q: '' });   // so the new line shows
			$el.find('.xp-filters input[data-f]').val('');
			draw();
			$el.find(`.xp-in[data-k="${l._k}"][data-f="venue"]`).trigger('focus');
		});
		$el.on('click', '.xp-dup', (e) => {
			const src = find($(e.currentTarget).data('k'));
			const l = new_line(src.exam_date, src.session, { course: src.course, paper: src.paper, programme_year: src.programme_year });
			lines.splice(lines.indexOf(src) + 1, 0, l);
			draw();
			$el.find(`.xp-in[data-k="${l._k}"][data-f="venue"]`).trigger('focus');
		});
		$el.on('click', '.xp-del', (e) => {
			const l = find($(e.currentTarget).data('k'));
			// a course's last line goes back to "Not in the timetable yet"
			if (l.course && !lines.some((x) => x !== l && x.course === l.course)) l.exam_date = '';
			else lines.splice(lines.indexOf(l), 1);
			delete issues[l._k];
			draw();
		});
		// Lines leave the timetable; a course keeps one undated line ("Not in the timetable yet")
		const unschedule = (gone) => {
			const left = lines.filter((l) => !gone.includes(l));
			gone.forEach((l) => {
				if (l.course && !left.some((x) => x.course === l.course)) {
					Object.assign(l, { exam_date: '', session: '' });
					left.push(l);
				}
				delete issues[l._k];
			});
			lines.splice(0, lines.length, ...lines.filter((l) => left.includes(l)));
		};
		$el.on('click', '.xp-day-del', (e) => {
			const d = $(e.currentTarget).data('d');
			const gone = lines.filter((l) => l.exam_date === d);
			const go = () => { unschedule(gone); extra_days.delete(d); draw(); };
			if (!gone.length) return go();
			frappe.confirm(__('Remove {0} and its {1} line(s)? Its courses go back to "Not in the timetable yet". Click Save timetable to keep the change.',
				[moment(d).format('DD.MM.YYYY'), gone.length]), go);
		});
		$el.find('.xp-clear-tt').on('click', () => frappe.confirm(
			(rx ? __('Clear the whole re-exam timetable?') + ' ' : '') + __('Clear the whole exam timetable? Every line is removed and the courses go back to "Not in the timetable yet". Nothing is saved until you click Save timetable.'),
			() => { unschedule(lines.filter((l) => l.exam_date)); extra_days.clear(); summary = null; draw(); }));
		$el.on('click', '.xp-place', (e) => {
			const l = find($(e.currentTarget).data('k'));
			frappe.prompt([
				{ fieldname: 'exam_date', fieldtype: 'Date', label: __('Date'), reqd: 1, default: days()[0] },
				{ fieldname: 'session', fieldtype: 'Select', label: __('Session'), options: SESS.join('\n'), default: 'Forenoon' },
			], (v) => { Object.assign(l, v); draw(); }, __('Add {0} to the timetable', [paper_of(l)]), __('Add'));
		});
		$el.find('.xp-day-add').on('click', () => frappe.prompt(
			[{ fieldname: 'd', fieldtype: 'Date', label: __('Exam day'), reqd: 1 }],
			(v) => { extra_days.add(v.d); draw(); }, __('Add exam day'), __('Add')));
		$el.find('.xp-new-inv').on('click', () => this.invigilator_dialog((x) => { t.faculty.push(x); }));
		$el.find('.xp-dl').on('click', () => this.download('download_timetable', rx ? { reexam: 1 } : {}));
		$el.find('.xp-im').on('click', () => this.import_timetable_dialog(rx));
		$el.find('.xp-log').on('click', () => this.open_import_log(rx ? 'Re-exam Timetable' : 'Exam Timetable'));
		$el.find('.xp-sheet').on('scroll', hide_pick);
		$el.find('.xp-run-check').on('click', () => {
			const p = payload();
			call(rx ? 'check_reexam_timetable' : 'check_timetable', { exam_plan: this.plan, rows: JSON.stringify(p.rows) }).then((res) => {
				p.order.forEach((l, i) => { l.students = res.students[i]; });
				take_check(res, (i) => p.order[i]);
				draw();
			});
		});
		$el.find('.xp-save-tt').on('click', () => call(rx ? 'save_reexam_timetable' : 'save_timetable', { exam_plan: this.plan, rows: JSON.stringify(payload().rows) })
			.then(() => {
				frappe.show_alert({ message: rx ? __('Re-exam timetable saved') : __('Timetable saved'), indicator: 'green' });
				(o.after_save || (() => this.refresh()))();
			}));
		draw();
	}

	// Continuing Evaluation Schedule, as the sheet: Subject | Evaluation n/Assessment n, Marks, Date | SGD | remarks
	// Continuing Evaluation Schedule, laid out like the office's sheet: per subject its
	// Course Faculty, then one row per component (Marks, Due Date for Submission, Date for
	// activities / Mid-Term Exam / Class Test, Extension Applicable) and the plan's extra columns.
	render_evaluation_schedule($el, t) {
		call('get_assessment_grid', { exam_plan: this.plan }).then((data) => {
			const blank_eval = () => ({ label: '', marks: '', due: '', date: '', extension: '', extra: {} });
			const lines = (data.lines || []).map((l) => ({ ...l, evaluations: (l.evaluations || []).map((e) => ({ ...blank_eval(), ...e, extra: { ...(e.extra || {}) } })) }));
			const columns = (data.columns || []).map((c) => ({ ...c }));
			const FIXED = [
				['label', __('Component'), 260], ['marks', __('Marks'), 100], ['due', __('Due Date for Submission'), 230],
				['date', __('Date for activities/ Mid-Term Exam/Class Test'), 180], ['extension', __('Extension Applicable'), 230],
			];
			const f = { q: '', programme: '' };
			let dirty = false;
			const programmes = [...new Set(lines.flatMap((l) => l.programmes || []))].sort();
			$el.html(`
				<div class="xp-bar xp-tools">
					<button class="btn btn-default btn-sm xp-dl">${__('Download sheet')}</button>
					<button class="btn btn-default btn-sm xp-dl-blank">${__('Download blank sheet')}</button>
					<button class="btn btn-default btn-sm xp-im">${__('Import sheet')}</button>
					<button class="btn btn-default btn-sm xp-log">${__('Import log')}</button>
					<button class="btn btn-default btn-sm xp-ce-col-add" title="${__('Add a column of your own after Extension Applicable; you can rename or remove it')}">+ ${__('Column')}</button>
					<span class="xp-grow"></span>
					<span class="xp-pill warn xp-ce-dirty" style="display:none">${__('Unsaved changes')}</span>
					<button class="btn btn-primary btn-sm xp-ce-save" ${lines.length ? '' : 'disabled'}>${__('Save evaluation schedule')}</button>
				</div>
				<div class="xp-bar xp-filters">
					<input class="form-control input-sm" data-f="q" placeholder="${__('Search subject or faculty')}">
					<select class="form-control input-sm" data-f="programme"><option value="">${__('All programmes')}</option>${programmes.map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join('')}</select>
					<span class="xp-muted">${t.assessment_schedules.length ? __('Saved in') + ': ' + t.assessment_schedules.map((a) => `<a href="/desk/exam-assessment-schedule/${encodeURIComponent(a.name)}">${esc(a.name)}</a> (${esc(a.programme)})`).join(', ') : ''}</span>
				</div>
				<div class="xp-sheet xp-ce-sheet"></div>`);
			const mark_dirty = () => { dirty = true; $el.find('.xp-ce-dirty').show(); };
			const area = (attrs, v, ph) => `<textarea class="xp-in" rows="1" ${attrs} ${ph ? `placeholder="${esc(ph)}"` : ''}>${esc(v)}</textarea>`;
			const TRASH = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>';
			const ncols = () => 2 + FIXED.length + columns.length + 1;
			const draw = (focus) => {
				const q = f.q.toLowerCase();
				const shown = lines.map((l, i) => ({ l, i })).filter(({ l }) => (!q || `${l.course_name} ${l.faculty || ''} ${l.faculty_default || ''}`.toLowerCase().includes(q))
					&& (!f.programme || (l.programmes || []).includes(f.programme)));
				const colgroup = `<col style="width:190px"><col style="width:170px">${FIXED.map((c) => `<col style="width:${c[2]}px">`).join('')}${columns.map(() => '<col style="width:200px">').join('')}<col style="width:44px">`;
				const head = `<th>${__('Course Faculty')}</th><th>${__('Subject')}</th>${FIXED.map((c) => `<th>${esc(c[1])}</th>`).join('')}
					${columns.map((c, k) => `<th class="xp-ce-xh"><div><input class="xp-ce-colname" data-k="${k}" value="${esc(c.label)}" placeholder="${__('Column name')}" aria-label="${__('Column name')}">
						<button type="button" class="xp-ce-icon xp-ce-col-del" data-k="${k}" title="${__('Remove this column')}" aria-label="${__('Remove this column')}">${TRASH}</button></div></th>`).join('')}<th></th>`;
				const body = shown.map(({ l, i }) => {
					const evs = l.evaluations.length ? l.evaluations : [null];
					const span = evs.length;
					return evs.map((e, n) => {
						const lead = n === 0 ? `
							<td rowspan="${span}" class="xp-ce-fac">${area(`data-i="${i}" data-f="faculty"`, l.faculty, l.faculty_default || __('Faculty names'))}
								${l.faculty_default && (l.faculty || '') !== l.faculty_default ? `<button type="button" class="xp-ce-link xp-ce-fac-reset" data-i="${i}">${__('Use faculty from Classes')}</button>` : ''}</td>
							<td rowspan="${span}" class="xp-subj"><b>${esc(l.course_name)}</b>
								<small>${l.suggested ? __('From the Evaluation Schema, not saved yet') : esc((l.programmes || []).join(', '))}</small>
								<button type="button" class="xp-ce-link xp-ce-row-add" data-i="${i}">+ ${__('Component')}</button></td>` : '';
						if (!e) return `<tr class="xp-ce-first">${lead}<td colspan="${FIXED.length + columns.length + 1}" class="xp-none">${__('No components yet. Use + Component.')}</td></tr>`;
						return `<tr class="${n === 0 ? 'xp-ce-first' : ''}">${lead}
							${FIXED.map((c) => `<td class="${c[0] === 'marks' ? 'xp-ce-marks' : ''}">${area(`data-i="${i}" data-n="${n}" data-f="${c[0]}"`, e[c[0]])}</td>`).join('')}
							${columns.map((c) => `<td>${area(`data-i="${i}" data-n="${n}" data-x="${esc(c.key)}"`, (e.extra || {})[c.key])}</td>`).join('')}
							<td class="xp-ce-act"><button type="button" class="xp-ce-icon xp-ce-row-del" data-i="${i}" data-n="${n}" title="${__('Remove this component')}" aria-label="${__('Remove this component')}">${TRASH}</button></td></tr>`;
					}).join('');
				}).join('') || `<tr><td colspan="${ncols()}" class="xp-none">${lines.length ? __('Nothing matches the filters.') : __('Map courses first, or import the sheet.')}</td></tr>`;
				const min_w = 190 + 170 + FIXED.reduce((a, c) => a + c[2], 0) + columns.length * 200 + 44;
				$el.find('.xp-ce-sheet').html(`<table style="width:100%;min-width:${min_w}px"><colgroup>${colgroup}</colgroup><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`);
				if (focus) $el.find(focus).first().trigger('focus');
			};

			// typing
			$el.on('input', '.xp-ce-sheet textarea.xp-in', (e) => {
				const d = $(e.target).data(), l = lines[d.i];
				if (!l) return;
				mark_dirty();
				if (d.f === 'faculty') { l.faculty = e.target.value; return; }
				const ev = l.evaluations[d.n];
				if (!ev) return;
				if (d.x !== undefined) ev.extra[d.x] = e.target.value; else ev[d.f] = e.target.value;
				$(e.target).closest('td').removeClass('xp-bad');
			});
			$el.on('click', '.xp-ce-fac-reset', (e) => { const l = lines[$(e.currentTarget).data('i')]; l.faculty = l.faculty_default; mark_dirty(); draw(); });
			// components (rows)
			$el.on('click', '.xp-ce-row-add', (e) => {
				const i = +$(e.currentTarget).data('i');
				lines[i].evaluations.push(blank_eval());
				mark_dirty();
				draw(`textarea[data-i="${i}"][data-n="${lines[i].evaluations.length - 1}"][data-f="label"]`);
			});
			$el.on('click', '.xp-ce-row-del', (e) => {
				const i = +$(e.currentTarget).data('i'), n = +$(e.currentTarget).data('n'), l = lines[i], ev = l.evaluations[n];
				const remove = () => { l.evaluations.splice(n, 1); mark_dirty(); draw(); };
				const filled = ev && [ev.label, ev.marks, ev.due, ev.date, ev.extension, ...Object.values(ev.extra || {})].some((v) => (v || '').trim());
				if (!filled) return remove();
				frappe.confirm(__('Remove <b>{0}</b> from {1}?<br><small>Marks already entered for it are never deleted: such a component is kept when you save.</small>',
					[esc(ev.label || __('this component')), esc(l.course_name)]), remove);
			});
			// extra columns
			$el.find('.xp-ce-col-add').on('click', () => {
				columns.push({ key: 'c' + Math.random().toString(36).slice(2, 10), label: '' });
				mark_dirty();
				draw(`.xp-ce-colname[data-k="${columns.length - 1}"]`);
			});
			$el.on('input', '.xp-ce-colname', (e) => {
				columns[+$(e.target).data('k')].label = e.target.value;
				$(e.target).removeClass('xp-bad-in');
				mark_dirty();
			});
			$el.on('click', '.xp-ce-col-del', (e) => {
				const k = +$(e.currentTarget).data('k'), c = columns[k];
				const used = lines.reduce((a, l) => a + l.evaluations.filter((ev) => ((ev.extra || {})[c.key] || '').trim()).length, 0);
				const remove = () => { columns.splice(k, 1); lines.forEach((l) => l.evaluations.forEach((ev) => { delete ev.extra[c.key]; })); mark_dirty(); draw(); };
				if (!used) return remove();
				frappe.confirm(__('Remove the column <b>{0}</b>? Its {1} filled cell(s) are deleted when you save.', [esc(c.label || __('(no name)')), used]), remove);
			});
			$el.on('change input', '.xp-filters [data-f]', (e) => { f[$(e.target).data('f')] = e.target.value; draw(); });
			$el.find('.xp-dl').on('click', () => this.download('download_assessment_sheet'));
			$el.find('.xp-dl-blank').on('click', () => this.download('download_assessment_sheet', { blank: 1 }));
			$el.find('.xp-im').on('click', () => this.import_evaluation_dialog());
			$el.find('.xp-log').on('click', () => this.open_import_log('Continuing Evaluation Schedule'));

			// checks before saving: clear messages, the cell is marked and shown
			const problems = () => {
				const out = [], seen = new Set(), norm = (v) => (v || '').trim().toLowerCase();
				const fixed = new Set([__('Course Faculty'), __('Subject'), ...FIXED.map((c) => c[1])].map(norm));
				columns.forEach((c, k) => {
					const name = norm(c.label);
					if (!name) out.push({ sel: `.xp-ce-colname[data-k="${k}"]`, msg: __('Extra column {0} has no name. Type a name in its header, or remove it with the bin icon.', [k + 1]) });
					else if (seen.has(name) || fixed.has(name)) out.push({ sel: `.xp-ce-colname[data-k="${k}"]`, msg: __('Two columns are called <b>{0}</b>. Give each column a different name.', [esc(c.label)]) });
					seen.add(name);
				});
				lines.forEach((l, i) => {
					// the Assessment Schedule lists each component name once per subject
					const names = {};
					l.evaluations.forEach((ev, n) => {
						const name = norm(ev.label);
						if (!name) return;
						if (name in names) out.push({ sel: `textarea[data-i="${i}"][data-n="${n}"][data-f="label"]`,
							msg: __('<b>{0}</b>: the component <b>{1}</b> is listed twice (rows {2} and {3}). Give each component of a subject a different name, e.g. "Project – Viva".', [esc(l.course_name), esc(ev.label.trim()), names[name] + 1, n + 1]) });
						else names[name] = n;
					});
				});
				lines.forEach((l, i) => l.evaluations.forEach((ev, n) => {
					const rest = [ev.marks, ev.due, ev.date, ev.extension, ...Object.values(ev.extra || {})].some((v) => (v || '').trim());
					if (!(ev.label || '').trim() && rest) {
						out.push({ sel: `textarea[data-i="${i}"][data-n="${n}"][data-f="label"]`, msg: __('<b>{0}</b>, row {1}: the component has details but no name. Name it, or remove the row.', [esc(l.course_name), n + 1]) });
					}
				}));
				return out;
			};
			$el.find('.xp-ce-save').on('click', () => {
				const bad = problems();
				if (bad.length) {
					// show every row (filters could hide the problem)
					f.q = ''; f.programme = ''; $el.find('.xp-filters [data-f]').val('');
					draw();
					bad.forEach((b) => { const $x = $el.find(b.sel); $x.is('input') ? $x.addClass('xp-bad-in') : $x.closest('td').addClass('xp-bad'); });
					frappe.msgprint({ title: __('Fix these before saving'), indicator: 'red',
						message: `<ul style="padding-left:18px;margin:0">${bad.map((b) => `<li style="margin-bottom:4px">${b.msg}</li>`).join('')}</ul>` });
					const $first = $el.find(bad[0].sel).first();
					if ($first.length) $first[0].scrollIntoView({ behavior: 'smooth', block: 'center' });
					return;
				}
				const out = lines.map((l) => ({ course: l.course, faculty: l.faculty || '',
					evaluations: l.evaluations.filter((e) => (e.label || '').trim()).map((e) => ({
						label: e.label, marks: e.marks, due: e.due, date: e.date, extension: e.extension,
						component: e.component || undefined, assessment_type: e.assessment_type || undefined,
						extra: Object.fromEntries(columns.map((c) => [c.key, (e.extra || {})[c.key] || '']).filter((x) => x[1].trim())),
					})) }));
				call('save_assessment_grid', { exam_plan: this.plan, lines: JSON.stringify(out),
					columns: JSON.stringify(columns.map((c) => ({ key: c.key, label: c.label.trim() }))) }).then((r) => {
					dirty = false;
					frappe.show_alert({ message: __('Evaluation schedule saved for {0} course(s)', [r.courses]), indicator: 'green' });
					if (r.warnings.length) frappe.msgprint({ title: __('Saved, please note'), message: r.warnings.map(esc).join('<br>'), indicator: 'orange' });
					this.render();
				});
			});
			draw();
		});
	}

	// Barcodes for the exam timetable's papers: choose the dates and courses, generate, download one or many
	render_barcodes($el) {
		const BC = 'slcm.slcm.page.exam_barcode_sheet.exam_barcode_sheet.';
		const bc = (method, args) => frappe.call({ method: BC + method, args: { exam_plan: this.plan, ...args }, freeze: true }).then((r) => r.message);
		Promise.all([bc('get_exam_courses'), call('get_students', { exam_plan: this.plan })]).then(([papers, students]) => {
			papers = papers || [];
			const count = {};
			(students || []).forEach((x) => { count[x.course] = x.synced; });
			const dates = [...new Set(papers.map((p) => p.exam_date).filter(Boolean))].sort();
			const f = { dates: new Set(), q: '' };
			const picked = new Set(papers.map((p) => p.course));
			const day = (d) => (d ? moment(d).format('DD.MM.YYYY ddd') : __('No date'));
			$el.html(`
				<div class="xp-bar xp-tools">
					<label class="xp-muted">${__('Copies of each barcode')} <input type="number" min="1" value="1" class="form-control input-sm xp-bc-copies" style="width:70px;display:inline-block"></label>
					<button class="btn btn-default btn-sm xp-bc-gen">${__('Generate barcodes')}</button>
					<span class="xp-grow"></span>
					<select class="form-control input-sm xp-bc-mode" style="width:200px"><option value="by_date">${__('One sheet per date')}</option><option value="by_course">${__('One sheet per course')}</option></select>
					<button class="btn btn-primary btn-sm xp-bc-dl">${__('Download selected')}</button>
				</div>
				<div class="xp-bar xp-filters">
					<span class="xp-muted">${__('Exam dates')}:</span>
					${dates.map((d) => `<button class="btn btn-default btn-xs xp-bc-day" data-d="${d}">${day(d)}</button>`).join('') || `<span class="xp-muted">${__('No dates in the exam timetable yet')}</span>`}
					<label>${__('Course')}<input class="form-control input-sm xp-bc-q" placeholder="${__('Search')}"></label>
					<span class="xp-count-lines xp-muted xp-bc-sel"></span>
				</div>
				<div class="xp-table"><table class="table table-sm xp-bc"><thead><tr>
					<th><input type="checkbox" class="xp-bc-all"></th><th>${__('Date')}</th><th>${__('Time')}</th><th>${__('Course')}</th><th>${__('Rooms')}</th>
					<th class="num">${__('Students')}</th><th class="num">${__('Barcodes')}</th><th></th></tr></thead><tbody></tbody></table></div>`);
			const shown = () => papers.filter((p) => (!f.dates.size || f.dates.has(p.exam_date))
				&& (!f.q || `${p.course_name} ${p.course} ${p.course_code}`.toLowerCase().includes(f.q.toLowerCase())));
			const draw = () => {
				const rows = shown();
				$el.find('.xp-bc-day').each((_, b) => $(b).toggleClass('btn-primary', f.dates.has($(b).data('d'))).toggleClass('btn-default', !f.dates.has($(b).data('d'))));
				$el.find('tbody').html(rows.map((p) => {
					const n = count[p.course] || 0, done = p.barcode_count || 0;
					return `<tr><td><input type="checkbox" class="xp-bc-cb" data-c="${esc(p.course)}" ${picked.has(p.course) ? 'checked' : ''}></td>
						<td>${day(p.exam_date)}</td><td>${p.start_time ? `${String(p.start_time).slice(0, 5)}–${String(p.end_time || '').slice(0, 5)}` : '—'}</td>
						<td><b>${esc(p.course_name)}</b><br><small class="xp-muted">${esc(p.course)}</small></td><td>${esc(p.venue || p.hall || '—')}</td>
						<td class="num">${n}</td><td class="num"><span class="xp-pill ${n && done >= n ? 'ok' : done ? 'warn' : 'bad'}">${done}</span></td>
						<td class="act"><button class="btn btn-default btn-xs xp-bc-one" data-c="${esc(p.course)}">${__('Download')}</button></td></tr>`;
				}).join('') || `<tr><td colspan="8" class="xp-muted">${papers.length ? __('Nothing matches the filters.') : __('Put the courses in the exam timetable first.')}</td></tr>`);
				const sel = rows.filter((p) => picked.has(p.course));
				$el.find('.xp-bc-sel').text(__('{0} of {1} course(s) selected', [sel.length, rows.length]));
				$el.find('.xp-bc-all').prop('checked', rows.length && sel.length === rows.length);
			};
			const selected = () => shown().filter((p) => picked.has(p.course)).map((p) => p.course);
			const save_file = (r) => {
				if (!r) return;
				const a = document.createElement('a');
				a.href = 'data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,' + r.file_content;
				a.download = r.filename;
				document.body.appendChild(a); a.click(); a.remove();
			};
			$el.on('click', '.xp-bc-day', (e) => { const d = $(e.currentTarget).data('d'); f.dates.has(d) ? f.dates.delete(d) : f.dates.add(d); draw(); });
			$el.find('.xp-bc-q').on('input', (e) => { f.q = e.target.value; draw(); });
			$el.on('change', '.xp-bc-cb', (e) => { const c = $(e.target).data('c'); e.target.checked ? picked.add(c) : picked.delete(c); draw(); });
			$el.find('.xp-bc-all').on('change', (e) => { shown().forEach((p) => (e.target.checked ? picked.add(p.course) : picked.delete(p.course))); draw(); });
			$el.on('click', '.xp-bc-one', (e) => bc('export_attendance_excel', { course: $(e.currentTarget).data('c'), mode: 'by_course' }).then(save_file));
			$el.find('.xp-bc-dl').on('click', () => {
				const courses = selected();
				if (!courses.length) { frappe.show_alert({ message: __('Select at least one course.'), indicator: 'orange' }); return; }
				bc('export_attendance_excel', { mode: $el.find('.xp-bc-mode').val(), selected_courses: JSON.stringify(courses),
					selected_dates: f.dates.size ? JSON.stringify([...f.dates]) : '' }).then(save_file);
			});
			$el.find('.xp-bc-gen').on('click', () => {
				const courses = selected();
				if (!courses.length) { frappe.show_alert({ message: __('Select at least one course.'), indicator: 'orange' }); return; }
				bc('generate_barcodes', { courses: JSON.stringify(courses), copies: +$el.find('.xp-bc-copies').val() || 1 }).then(() => {
					frappe.show_alert({ message: __('Barcodes ready for {0} course(s)', [courses.length]), indicator: 'green' });
					this.render_barcodes($el.empty().off());
				});
			});
			draw();
		});
	}

	import_evaluation_dialog() {
		this.sheet_import_dialog({
			title: __('Import Continuing Evaluation Schedule'), method: 'import_assessment_sheet', sheet: 'evaluation',
			help: __('The Continuing Evaluation Schedule sheet (same layout as Download sheet: Course Faculty, Subject, Component, Marks, Due Date for Submission, Date for activities, Extension Applicable, then any extra columns). Every programme tab of the file is read. Each Subject is matched to a Course by name or code; pick the course for any that are not. The sheet\'s courses replace their components; other courses are not touched. Older one-row-per-subject sheets still import.'),
			args: (d) => {
				const mapping = {};
				d.$wrapper.find('.xp-map-subject').each((_, sel) => { if (sel.value) mapping[$(sel).data('subject')] = sel.value; });
				return { mapping: JSON.stringify(mapping) };
			},
			apply_label: (r) => (!r.lines ? null : r.unmatched.length
				? __('Import matched subjects, skip the rest') : __('Save evaluation schedule')),
			preview: (r) => `<div class="xp-alert ${r.unmatched.length ? 'bad' : 'ok'}">${__('{0} subject(s): {1} matched to a course.', [r.lines, r.matched])}
				${r.unmatched.length ? ' ' + __('Pick the course for the others below; left empty, they are skipped.') : ''}</div>
				${r.unmatched.length ? `<div class="xp-bar" style="margin-top:8px"><span class="xp-grow"></span><button class="btn btn-default btn-xs xp-dl-issues">${__('Download problems')}</button></div>
				<div class="xp-table" style="margin-top:6px"><table class="table table-sm"><thead><tr><th>${__('Sheet row')}</th><th>${__('Subject')}</th><th>${__('Course')}</th></tr></thead><tbody>
				${r.unmatched.map((x) => `<tr><td class="num">${x.sheet_row}</td><td>${esc(x.subject)}</td><td><select class="form-control input-sm xp-map-subject" data-subject="${esc(x.subject)}">
					<option value=""></option>${r.courses.map((c) => `<option value="${esc(c.name)}">${esc(c.course_name)} (${esc(c.name)})</option>`).join('')}</select></td></tr>`).join('')}
				</tbody></table></div>` : ''}`,
			done: (r) => {
				if (r.warnings.length) frappe.msgprint({ title: __('Imported, please note'), message: r.warnings.map(esc).join('<br>'), indicator: 'orange' });
				this.render();
			},
		});
	}

	// Students who failed the re-exam of an earlier plan write it again here, until they pass
	render_carry_forward($el) {
		call('get_carry_forward', { exam_plan: this.plan }).then((rows) => {
			if (!rows.length) { $el.empty(); return; }
			$el.html(`<div class="xp-guide warn"><span><b>${__('{0} student(s) still failing a course from an earlier exam plan.', [rows.length])}</b>
				${__('They write the re-exam again until they pass. Bring them into this plan\'s re-exam; their regular marks (internals, end term) come with them.')}</span>
				<div class="xp-guide-actions"><button class="btn btn-primary btn-sm xp-cf-all">${__('Bring all into this re-exam')}</button>
				<button class="btn btn-default btn-sm xp-cf-list">${__('See the list')}</button></div></div>`);
			$el.find('.xp-cf-list').on('click', () => {
				const d = new frappe.ui.Dialog({ title: __('Still failing from earlier exam plans'), size: 'large' });
				$(d.body).html(`<div class="xp-table"><table class="table table-sm"><thead><tr><th>${__('Student')}</th><th>${__('Course')}</th><th>${__('Last attempt in')}</th></tr></thead><tbody>
					${rows.map((r) => `<tr><td>${esc(r.student_name)} <small class="xp-muted">${esc(r.registration_id)}</small></td><td>${esc(r.course_name)}</td><td>${esc(r.from_plan)}</td></tr>`).join('')}</tbody></table></div>`);
				d.show();
			});
			$el.find('.xp-cf-all').on('click', () => frappe.confirm(
				__('Bring {0} student(s) into this plan\'s re-exam? Each gets a marks record here with their regular marks; then open the re-exam window for the course so they can register.', [rows.length]),
				() => call('carry_forward_all', { exam_plan: this.plan }).then((r) => {
					frappe.show_alert({ message: __('{0} student(s) added to this re-exam', [r.added]), indicator: 'green' });
					if (r.errors.length) frappe.msgprint({ title: __('Not added'), message: r.errors.map(esc).join('<br>'), indicator: 'orange' });
					this.render();
				})));
		});
	}

	// Re-exam sittings, above the Re Exam screen in step 5
	render_reexam_timetable($el) {
		call('get_reexam_timetable', { exam_plan: this.plan }).then((t) => {
			$el.html(`<div class="xp-card-head"><div><h4>${__('Re-exam & improvement timetable')}</h4></div></div><div class="xp-tab on xp-rx-sheet"></div>`);
			this.allocation_sheet($el.find('.xp-rx-sheet'), t, { reexam: true, after_save: () => this.render_reexam_timetable($el) });
		});
	}

	// New Faculty record from the timetable, without leaving the page
	invigilator_dialog(done) {
		const d = new frappe.ui.Dialog({
			title: __('Add invigilator'),
			fields: [
				{ fieldtype: 'HTML', options: `<p class="text-muted small">${__('Invigilators are Faculty records. This adds the person to Faculty and to the invigilator list.')}</p>` },
				{ fieldname: 'first_name', label: __('First Name'), fieldtype: 'Data', reqd: 1 },
				{ fieldname: 'last_name', label: __('Last Name'), fieldtype: 'Data' },
				{ fieldname: 'faculty_id', label: __('Faculty ID'), fieldtype: 'Data', reqd: 1, description: __('Must be unique') },
				{ fieldtype: 'Column Break' },
				{ fieldname: 'email', label: __('Email'), fieldtype: 'Data', options: 'Email', reqd: 1 },
				{ fieldname: 'phone', label: __('Phone'), fieldtype: 'Data', options: 'Phone' },
				{ fieldname: 'designation', label: __('Designation'), fieldtype: 'Link', options: 'SLCM Designation' },
				{ fieldtype: 'Section Break' },
				{ fieldname: 'photo', label: __('Photo'), fieldtype: 'Attach Image', reqd: 1 },
			],
			primary_action_label: __('Add invigilator'),
			primary_action: (v) => {
				frappe.db.insert({ doctype: 'Faculty', status: 'Active', ...v }).then((doc) => {
					d.hide();
					const label = [doc.first_name, doc.last_name].filter(Boolean).join(' ') || doc.name;
					frappe.show_alert({ message: __('{0} added. Pick them for a course, then Save timetable.', [label]), indicator: 'green' }, 6);
					done({ name: doc.name, label });
				});
			},
		});
		d.show();
	}

	// ── 3. Students & marks ────────────────────────────────────────────
	render_courses() {
		// course_list is missing after a refresh: load it first, then reopen the course
		if (this.course && this.course_list) return this.render_course_view();
		Promise.all([call('get_students', { exam_plan: this.plan }), call('get_marks_progress', { exam_plan: this.plan })]).then(([students, marks]) => {
			const by = {};
			students.forEach((r) => { by[r.course] = Object.assign({ course: r.course }, r); });
			marks.forEach((r) => { by[r.course] = Object.assign(by[r.course] || { course: r.course, in_classes: 0, synced: 0, detained: 0, manual: 0, barcodes: 0 }, { mk: r }); });
			const rows = Object.values(by).sort((a, b) => a.course.localeCompare(b.course));
			this.course_list = rows.map((r) => r.course);
			if (this.course) {
				if (this.course_list.includes(this.course)) return this.render_course_view();
				this.set_course(null);   // course no longer in this plan
			}
			const status = (r) => {
				const m = r.mk || {}, n = m.students || r.synced || 0;
				if (!n) return ['bad', __('No students')];
				if (m.locked >= n) return ['ok', __('Locked')];
				if ((m.submitted || 0) + (m.locked || 0) >= n) return ['ok', __('Submitted')];
				if (m.entered >= n) return ['info', __('Marks entered')];
				if (m.entered) return ['warn', __('In progress')];
				return ['', __('Not started')];
			};
			const t = rows.reduce((a, r) => {
				a.students += r.synced; a.classes += r.in_classes; a.detained += r.detained; a.barcodes += r.barcodes;
				a.entered += (r.mk && r.mk.entered) || 0; a.marks += (r.mk && r.mk.students) || 0; return a;
			}, { students: 0, classes: 0, detained: 0, barcodes: 0, entered: 0, marks: 0 });

			this.$body.html(this.card(__('Students & marks'),
				__('One row per course. Students come from Classes on their own: saving a Class adds its enrolled students here and removes students who left (if they have no marks yet). Open a course to enter or import marks, and lock it.'), ''));
			const $c = this.$body.find('.xp-card-body');
			$c.html(`
				<div class="xp-kpis">
					<div><b>${t.students}</b><span>${__('students in the plan')}${t.classes > t.students ? ` · ${__('{0} still to add', [t.classes - t.students])}` : ''}</span></div>
					<div><b>${t.detained}</b><span>${__('detained (attendance)')}</span></div>
					<div><b>${t.barcodes}</b><span>${__('barcodes')}</span></div>
					<div><b>${t.entered} / ${t.marks}</b><span>${__('marks entered')}</span></div>
				</div>
				<div class="xp-bar">
					<!-- Students added to Classes now reach the plan automatically (Classes save / course mapping)
					<button class="btn btn-primary btn-sm xp-sync">${__('Add students from Classes')}</button> -->
					<button class="btn btn-default btn-sm xp-elig">${__('Update eligibility')}</button>
					<button class="btn btn-default btn-sm xp-acc">${__('Marks entry access')}</button>
					<span class="xp-grow"></span>
					<button class="btn btn-default btn-sm xp-bc">${__('Generate barcodes…')}</button>
					<button class="btn btn-default btn-sm xp-bc-dl">${__('Download barcode sheet')}</button>
				</div>
				<div class="xp-table"><table class="table table-sm xp-ct"><thead><tr>
					<th>${__('Course')}</th><th class="num">${__('Students')}</th><th class="num">${__('Detained')}</th><th class="num">${__('Barcodes')}</th>
					<th class="num">${__('Marks entered')}</th><th>${__('Evaluators')}</th><th>${__('Status')}</th><th></th></tr></thead><tbody>
				${rows.map((r) => {
					const m = r.mk || {}, n = m.students || 0, [cls, label] = status(r);
					const missing = r.in_classes - r.synced;
					return `<tr class="xp-crow" data-course="${esc(r.course)}">
						<td><b>${esc(r.course)}</b>${missing > 0 ? `<br><small class="xp-warn-text">${__('{0} not added yet', [missing])}</small>` : ''}</td>
						<td class="num">${r.synced}${r.in_classes && r.in_classes !== r.synced ? ` <small>/ ${r.in_classes}</small>` : ''}</td>
						<td class="num">${r.detained ? `<span class="xp-pill bad">${r.detained}</span>` : 0}</td>
						<td class="num">${r.barcodes}${r.synced && r.barcodes < r.synced ? ` <small>/ ${r.synced}</small>` : ''}</td>
						<td class="num">${m.entered || 0} / ${n}</td>
						<td><small>${esc((m.evaluators || []).join(', ') || '—')}</small></td>
						<td><span class="xp-pill ${cls}">${label}</span></td>
						<td class="act"><button class="btn btn-default btn-sm xp-open">${__('Open')} ›</button></td></tr>`;
				}).join('') || `<tr><td colspan="8">${__('Map the courses in Schemas first.')}</td></tr>`}
				</tbody></table></div>`);

			const open = (course) => { this.set_course(course); this.render_course_view(); };
			$c.find('.xp-crow').on('click', (e) => open($(e.currentTarget).data('course')));
			// Add students from Classes: now automatic, see Classes.add_students_to_exam_plans
			// $c.find('.xp-sync').on('click', () => call('sync_all_students', { exam_plan: this.plan }).then((r) => {
			// 	frappe.msgprint(__('{0} added, {1} already in the plan.', [r.added, r.skipped]) + (r.errors.length ? '<br><br>' + r.errors.map(esc).join('<br>') : ''));
			// 	this.refresh();
			// }));
			const a = this.ws.access || {};
			if (!(a.write && a.all_programmes)) $c.find('.xp-elig, .xp-acc, .xp-bc').remove();
			if (!a.all_programmes) $c.find('.xp-bc-dl').remove();
			$c.find('.xp-elig').on('click', () => call('update_eligibility', { exam_plan: this.plan }).then((r) => {
				frappe.msgprint(__('{0} detained, {1} cleared, {2} without attendance yet.', [r.detained, r.cleared, r.no_attendance_yet]));
				this.refresh();
			}));
			$c.find('.xp-acc').on('click', () => this.access_screen(rows.length));
			$c.find('.xp-bc').on('click', () => {
				const missing = rows.reduce((a, r) => a + Math.max(0, r.synced - r.barcodes), 0);
				frappe.prompt({ fieldname: 'copies', fieldtype: 'Int', label: __('Copies of each barcode on the sheet'), default: 1, reqd: 1,
					description: missing ? __('{0} student(s) have no barcode yet and will get one. Existing barcodes never change.', [missing])
						: __('Every student already has a barcode. This only changes how many copies are printed.') },
				(v) => call('generate_barcodes', { exam_plan: this.plan, copies: v.copies }).then((r) => {
					frappe.show_alert({ message: missing ? (r.message || __('Barcodes generated')) : __('Copies updated'), indicator: 'green' });
					this.refresh();
				}), __('Generate barcodes'), __('Generate'));
			});
			$c.find('.xp-bc-dl').on('click', () => frappe.prompt({ fieldname: 'mode', fieldtype: 'Select', label: __('One sheet per'), reqd: 1, default: 'by_date',
				options: [{ value: 'by_date', label: __('Exam date') }, { value: 'by_course', label: __('Course') }] },
				(v) => this.download_barcodes(v.mode), __('Download barcode sheet'), __('Download')));
		});
	}

	download_barcodes(mode, course) {
		frappe.call({ method: 'slcm.slcm.page.exam_barcode_sheet.exam_barcode_sheet.export_attendance_excel', freeze: true,
			args: { exam_plan: this.plan, course: course || '', mode, selected_courses: mode === 'by_course' && !course ? JSON.stringify(this.course_list || []) : '' } })
			.then((r) => {
				if (!r.message) return;
				const a = document.createElement('a');
				a.href = 'data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,' + r.message.file_content;
				a.download = r.message.filename;
				document.body.appendChild(a); a.click(); a.remove();
			});
	}

	// One course of step 3: the Course Results screen, inside the planner
	render_course_view() {
		const list = this.course_list || [], i = list.indexOf(this.course);
		this.$body.html(`<div class="xp-card xp-course">
			<div class="xp-course-head">
				<button class="btn btn-default btn-sm xp-back">‹ ${__('All courses')}</button>
				<h4>${esc(this.course)}</h4>
				<span class="xp-grow"></span>
				<button class="btn btn-default btn-sm xp-bc-one">${__('Barcode sheet')}</button>
				${list.length > 1 ? `<button class="btn btn-default btn-sm xp-prev-course" ${i > 0 ? '' : 'disabled'}>‹ ${__('Previous')}</button>
				<span class="xp-muted">${__('{0} of {1}', [i + 1, list.length])}</span>
				<button class="btn btn-default btn-sm xp-next-course" ${i >= 0 && i < list.length - 1 ? '' : 'disabled'}>${__('Next')} ›</button>` : ''}
			</div>
			<div class="xp-mount"></div></div>`);
		const go = (course) => { this.set_course(course); this.render_course_view(); };
		this.$body.find('.xp-back').on('click', () => { this.set_course(null); this.refresh(); });
		this.$body.find('.xp-prev-course').on('click', () => go(list[i - 1]));
		this.$body.find('.xp-next-course').on('click', () => go(list[i + 1]));
		this.$body.find('.xp-bc-one').on('click', () => this.download_barcodes('by_course', this.course));
		this.mount('course_results', this.$body.find('.xp-mount')[0], { course: this.course });
	}

	// Marks entry access per course: who may view / edit marks (evaluators) and until when.
	// This is Result Settings' Access screen; the quick form below sets every course at once.
	access_screen(n) {
		const d = new frappe.ui.Dialog({ title: __('Marks entry access'), size: 'extra-large' });
		d.$wrapper.addClass('er-theme');
		$(d.body).html(`<div class="xp-bar" style="margin-bottom:10px"><span class="xp-muted">${__('Per course: who can view or edit marks, until when, and which evaluators. Use Configure on a row to pick evaluators.')}</span>
			<span class="xp-grow"></span><button class="btn btn-default btn-sm xp-acc-all">${__('Same settings for all courses…')}</button></div><div class="xp-acc-mount"></div>`);
		let screen = null;
		const load = () => {
			if (screen) screen.destroy();
			EXAM_UI('result_settings').then((fn) => {
				screen = fn($(d.body).find('.xp-acc-mount')[0], { embedded: true, exam_plan: this.plan, subtab: 'access_results', only_subtab: true });
			});
		};
		$(d.body).find('.xp-acc-all').on('click', () => this.access_dialog(n, load));
		d.onhide = () => { if (screen) screen.destroy(); this.refresh(); };
		d.show();
		load();
	}

	// Same marks entry access for every course of the plan
	access_dialog(n, after) {
		const fields = [
			{ fieldname: 'view_access', label: __('View Access'), fieldtype: 'Check', default: 1 },
			{ fieldname: 'view_deadline', label: __('View Access Deadline'), fieldtype: 'Datetime' },
			{ fieldname: 'col1', fieldtype: 'Column Break' },
			{ fieldname: 'edit_access', label: __('Edit Access'), fieldtype: 'Check', default: 1 },
			{ fieldname: 'edit_deadline', label: __('Edit Access Deadline'), fieldtype: 'Datetime' },
			{ fieldname: 'sec', fieldtype: 'Section Break', label: __('Grade / Schema Access') },
			{ fieldname: 'auto_generate_grade_access', label: __('Auto Generate Grade Access'), fieldtype: 'Check' },
			{ fieldname: 'edit_grade_access', label: __('Edit Grade Access (Manually / Bulk Upload)'), fieldtype: 'Check' },
			{ fieldname: 'relative_grading_access', label: __('Complete Relative Grading - Manual Schema Access'), fieldtype: 'Check' },
			{ fieldname: 'col2', fieldtype: 'Column Break' },
			{ fieldname: 'mask_student_info', label: __('Mask Student Information'), fieldtype: 'Check' },
			{ fieldname: 'generate_grade_report', label: __('Generate Grade Report'), fieldtype: 'Check' },
			{ fieldname: 'moderation_policy_access', label: __('Moderation Policy Access'), fieldtype: 'Check' },
		];
		const d = new frappe.ui.Dialog({
			title: __('Marks entry access for all {0} courses', [n]),
			size: 'large',
			fields: [{ fieldtype: 'HTML', options: `<p class="text-muted small">${__("Faculty of each course's Classes become its evaluators. To change one course only, open it and use its access settings.")}</p>` }, ...fields],
			primary_action_label: __('Apply to every course'),
			primary_action: (v) => {
				const settings = {};
				fields.filter((f) => f.fieldtype === 'Check' || f.fieldtype === 'Datetime').forEach((f) => { settings[f.fieldname] = f.fieldtype === 'Check' ? (v[f.fieldname] ? 1 : 0) : (v[f.fieldname] || null); });
				call('apply_access', { exam_plan: this.plan, settings: JSON.stringify(settings) }).then((k) => {
					d.hide();
					frappe.show_alert({ message: __('Access saved for {0} courses', [k]), indicator: 'green' });
					if (after) after(); else this.refresh();
				});
			},
		});
		d.show();
	}

	// ── 4. Results & publish ───────────────────────────────────────────
	render_results() {
		const TABS = [
			['publish', __('Publish'), 'publish_results'],
			['settings', __('What students see'), 'result_settings'],
			['term', __('Term results'), 'term_results'],
		];
		this.results_tab = this.results_tab || 'publish';
		this.$body.html(`<div class="xp-card xp-rtabs-card"><div class="xp-rtabs">${TABS.map(([k, l]) => `<button class="xp-rtab ${k === this.results_tab ? 'on' : ''}" data-tab="${k}">${l}</button>`).join('')}</div>
			<div class="xp-mount"></div></div>`);
		const $mount = this.$body.find('.xp-mount');
		const show_tab = (k) => {
			this.results_tab = k;
			this.$body.find('.xp-rtab').removeClass('on').filter(`[data-tab="${k}"]`).addClass('on');
			$mount.empty();
			this.mount(TABS.find((x) => x[0] === k)[2], $mount[0], k === 'settings' ? { subtab: 'publish', only_subtab: true } : {});
		};
		this.$body.find('.xp-rtab').on('click', (e) => show_tab($(e.currentTarget).data('tab')));
		show_tab(this.results_tab);
	}

	// ── 5. After results ───────────────────────────────────────────────
	// Re-exam and improvement are one sitting: one timetable, one registration window, one list of students
	render_after() {
		this.unmount();
		if (this.after_tab === 'improvement' || this.after_tab === 'reexam') this.after_tab = 'students';   // older links
		if (!this.after_tab) {
			try { this.after_tab = localStorage.getItem('xp-after-tab'); } catch (e) { /* storage blocked */ }
		}
		this.after_tab = this.after_tab === 'students' ? 'students' : 'timetable';
		this.$body.html(`<div class="xp-card">
			<div class="xp-rtabs">
				<button class="xp-rtab" data-tab="timetable">${__('Timetable')}</button>
				<button class="xp-rtab" data-tab="students">${__('Students')}</button>
			</div>
			<div class="xp-tab" data-tab="timetable"><div class="xp-rx-tt"></div></div>
			<div class="xp-tab" data-tab="students"><div class="xp-rx-carry"></div><div class="xp-ax"></div></div></div>`);
		// Only this step's own tab buttons/panes: the timetable sheet inside also uses
		// .xp-tab for styling and must not be hidden when switching tabs
		const $card = this.$body.children('.xp-card');
		const $btns = $card.children('.xp-rtabs').children('.xp-rtab');
		const $panes = $card.children('.xp-tab');
		const show = () => {
			$btns.each((_, el) => $(el).toggleClass('on', $(el).data('tab') === this.after_tab));
			$panes.each((_, el) => { const on = $(el).data('tab') === this.after_tab; $(el).toggleClass('on', on).toggle(on); });
		};
		$btns.on('click', (e) => {
			this.after_tab = $(e.currentTarget).data('tab');
			try { localStorage.setItem('xp-after-tab', this.after_tab); } catch (err) { /* storage blocked */ }
			show();
		});
		show();
		this.render_reexam_timetable(this.$body.find('.xp-rx-tt'));
		this.render_carry_forward(this.$body.find('.xp-rx-carry'));
		this.render_after_students(this.$body.find('.xp-ax'));
	}

	render_after_students($el) {
		call('get_after_students', { exam_plan: this.plan }).then((d) => {
			const rows = d.rows, f = { type: '', course: '', reg: '', pay: '', q: '' }, picked = new Set();
			const key = (r) => `${r.type}|${r.student}|${r.course}`;
			const inr = (v) => '₹' + (parseFloat(v) || 0).toLocaleString('en-IN');
			const opts = (list) => list.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join('');
			const course_opts = d.courses.map((c) => [c.name, c.course_name]);
			$el.html(`
				<div class="xp-bar xp-filters xp-ax-window">
					<b>${__('Registration window')}</b>
					<label>${__('Course')}<select class="form-control input-sm" data-w="course"><option value="">${__('All courses')}</option>${opts(course_opts)}</select></label>
					<label>${__('From')}<input type="date" class="form-control input-sm" data-w="deadline_from"></label>
					<label>${__('To')}<input type="date" class="form-control input-sm" data-w="deadline_to"></label>
					<label>${__('Payment gateway')}<select class="form-control input-sm" data-w="payment_gateway">${opts([['Easebuzz', 'Easebuzz'], ['Razorpay', 'Razorpay']])}</select></label>
					<label>${__('Improvement seats')}<input type="number" min="0" class="form-control input-sm" data-w="registration_limit" placeholder="${__('No limit')}"></label>
					<button class="btn btn-primary btn-sm xp-ax-save">${__('Save window')}</button>
				</div>
				<div class="xp-bar xp-tools">
					<button class="btn btn-default btn-sm xp-ax-tpl">${__('Download template')}</button>
					<button class="btn btn-default btn-sm xp-ax-up">${__('Upload sheet')}</button>
					<input type="file" accept=".csv" class="xp-ax-file" style="display:none">
					<button class="btn btn-default btn-sm xp-ax-csv">${__('Export list')}</button>
					<span class="xp-grow"></span>
					<button class="btn btn-primary btn-sm xp-ax-enrol">${__('Enrol selected')}</button>
				</div>
				<div class="xp-bar xp-filters">
					<label>${__('Type')}<select class="form-control input-sm" data-f="type"><option value="">${__('Re-exam & improvement')}</option>${opts([['Re-exam', __('Re-exam')], ['Improvement', __('Improvement')]])}</select></label>
					<label>${__('Course')}<select class="form-control input-sm" data-f="course"><option value="">${__('All courses')}</option>${opts(course_opts)}</select></label>
					<label>${__('Registration')}<select class="form-control input-sm" data-f="reg"><option value="">${__('All')}</option>${opts([['yes', __('Enrolled')], ['no', __('Not enrolled')], ['blocked', __('Blocked')]])}</select></label>
					<label>${__('Payment')}<select class="form-control input-sm" data-f="pay"><option value="">${__('All')}</option>${opts([['paid', __('Paid / nothing due')], ['due', __('Fee due')]])}</select></label>
					<label>${__('Student')}<input class="form-control input-sm" data-f="q" placeholder="${__('Name or ID')}"></label>
					<span class="xp-count-lines xp-muted"></span>
				</div>
				<div class="xp-table"><table class="table table-sm xp-ax-table"><thead><tr>
					<th><input type="checkbox" class="xp-ax-all"></th><th>${__('Student')}</th><th>${__('Course')}</th><th>${__('Type')}</th>
					<th>${__('Grade')}</th><th class="num">${__('Marks')}</th><th>${__('Enrolment')}</th><th class="num">${__('Fee')}</th><th>${__('Payment')}</th><th></th></tr></thead><tbody></tbody></table></div>`);

			// registration window: one course's values, or blank for all courses
			const load_window = () => {
				const c = $el.find('[data-w="course"]').val();
				const fill = (w) => ['deadline_from', 'deadline_to', 'payment_gateway', 'registration_limit'].forEach((k) => $el.find(`[data-w="${k}"]`).val((w || {})[k] || (k === 'payment_gateway' ? 'Easebuzz' : '')));
				if (!c) return fill({});
				call('get_window', { exam_plan: this.plan, course: c }).then(fill);
			};
			$el.find('[data-w="course"]').on('change', load_window);
			$el.find('.xp-ax-save').on('click', () => {
				const c = $el.find('[data-w="course"]').val();
				const courses = c ? [c] : d.courses.map((x) => x.name);
				const go = () => call('save_window', { exam_plan: this.plan, courses: JSON.stringify(courses),
					...Object.fromEntries(['deadline_from', 'deadline_to', 'payment_gateway', 'registration_limit'].map((k) => [k, $el.find(`[data-w="${k}"]`).val()])) })
					.then((n) => frappe.show_alert({ message: __('Window saved for {0} course(s), re-exam and improvement', [n]), indicator: 'green' }));
				if (c) go(); else frappe.confirm(__('Apply this window to all {0} courses of the plan (re-exam and improvement)?', [courses.length]), go);
			});

			const shown = () => rows.filter((r) => (!f.type || r.type === f.type) && (!f.course || r.course === f.course)
				&& (!f.reg || (f.reg === 'yes' ? r.registration : f.reg === 'no' ? !r.registration && r.allowed : !r.allowed))
				&& (!f.pay || (f.pay === 'paid' ? r.registration && r.paid : r.registration && !r.paid))
				&& (!f.q || `${r.student_name} ${r.registration_id}`.toLowerCase().includes(f.q.toLowerCase())));
			const draw = () => {
				const list = shown();
				$el.find('tbody').html(list.map((r) => {
					const can_pick = !r.registration && r.allowed;
					const pay = !r.registration ? '—' : r.paid ? `<span class="xp-pill ok">${r.fee ? __('Paid') : __('Nothing due')}</span>`
						: `<span class="xp-pill warn">${r.demand ? __('Demand {0}', [esc(r.demand_status)]) : esc(r.payment_status || __('Pending'))}</span>`;
					const enrol = r.registration ? `<span class="xp-pill ok">${__('Enrolled')}</span>`
						: !r.allowed ? `<span class="xp-pill bad">${__('Blocked')}</span>` : `<span class="xp-pill info">${__('Not enrolled')}</span>`;
					const acts = [
						can_pick ? `<button class="btn btn-default btn-xs xp-ax-one" data-k="${esc(key(r))}">${__('Enrol')}</button>` : '',
						r.registration && !r.paid && !r.demand ? `<button class="btn btn-default btn-xs xp-ax-paid" data-k="${esc(key(r))}">${__('Mark paid')}</button>` : '',
						r.type === 'Re-exam' && !r.registration ? `<button class="btn btn-default btn-xs xp-ax-block" data-k="${esc(key(r))}">${r.allowed ? __('Block') : __('Allow')}</button>` : '',
					].join(' ');
					return `<tr><td>${can_pick ? `<input type="checkbox" class="xp-ax-cb" data-k="${esc(key(r))}" ${picked.has(key(r)) ? 'checked' : ''}>` : ''}</td>
						<td><b>${esc(r.student_name)}</b><br><small class="xp-muted">${esc(r.registration_id)}</small></td>
						<td>${esc(r.course_name)}</td><td><span class="xp-pill ${r.type === 'Re-exam' ? 'bad' : 'info'}">${__(r.type)}</span></td>
						<td><b>${esc(r.grade || '—')}</b>${r.mark ? `<sup class="xp-ax-mark">${esc(r.mark)}</sup>` : ''}</td>
						<td class="num">${r.final_marks == null ? '—' : r.final_marks}</td><td>${enrol}</td>
						<td class="num">${r.registration ? (r.fee ? inr(r.fee) : '—') : ''}</td><td>${pay}</td><td class="act">${acts}</td></tr>`;
				}).join('') || `<tr><td colspan="10" class="xp-muted">${rows.length ? __('Nothing matches the filters.') : __('No student needs a re-exam and nobody has registered for improvement.')}</td></tr>`);
				const pickable = list.filter((r) => !r.registration && r.allowed);
				$el.find('.xp-count-lines').text(__('{0} of {1} student(s)', [list.length, rows.length]) + (picked.size ? ' · ' + __('{0} selected', [picked.size]) : ''));
				$el.find('.xp-ax-all').prop('checked', pickable.length && pickable.every((r) => picked.has(key(r))));
			};
			const find = (k) => rows.find((r) => key(r) === k);
			$el.on('change input', '.xp-filters [data-f]', (e) => { f[$(e.target).data('f')] = e.target.value; draw(); });
			$el.on('change', '.xp-ax-cb', (e) => { const k = $(e.target).data('k'); e.target.checked ? picked.add(k) : picked.delete(k); draw(); });
			$el.find('.xp-ax-all').on('change', (e) => { shown().filter((r) => !r.registration && r.allowed).forEach((r) => (e.target.checked ? picked.add(key(r)) : picked.delete(key(r)))); draw(); });

			// enrol: a fee raises a Fee Demand; no fee enrols with nothing to pay
			const enrol_dialog = (list) => {
				const dlg = new frappe.ui.Dialog({
					title: __('Enrol {0} student(s)', [list.length]),
					fields: [
						{ fieldtype: 'HTML', options: `<p class="text-muted small">${list.map((r) => `${esc(r.student_name)} · ${esc(r.course_name)} (${__(r.type)})`).join('<br>')}</p>` },
						{ fieldname: 'fee', fieldtype: 'Currency', label: __('Fee per student'), description: __('Leave empty to enrol without a fee. With a fee, a Fee Demand is created for each student.') },
					],
					primary_action_label: __('Check'),
					primary_action: (v) => this.confirm_enrolment(list.map((r) => ({ student: r.student, registration_id: r.registration_id, course: r.course, type: r.type, fee: v.fee || '' })),
						() => { dlg.hide(); this.render_after_students($el.empty().off()); }),
				});
				dlg.show();
			};
			$el.on('click', '.xp-ax-one', (e) => enrol_dialog([find($(e.currentTarget).data('k'))]));
			$el.find('.xp-ax-enrol').on('click', () => {
				const list = [...picked].map(find).filter(Boolean);
				if (!list.length) { frappe.show_alert({ message: __('Tick the students to enrol first.'), indicator: 'orange' }); return; }
				enrol_dialog(list);
			});
			$el.on('click', '.xp-ax-paid', (e) => {
				const r = find($(e.currentTarget).data('k'));
				frappe.prompt([{ fieldname: 'reference', fieldtype: 'Data', label: __('Payment reference (optional)') }],
					(v) => call('mark_registration_paid', { kind: r.type, registration: r.registration, reference: v.reference || '' })
						.then(() => { frappe.show_alert({ message: __('Marked paid'), indicator: 'green' }); this.render_after_students($el.empty().off()); }),
					__('Mark {0} paid', [r.student_name]), __('Mark paid'));
			});
			$el.on('click', '.xp-ax-block', (e) => {
				const r = find($(e.currentTarget).data('k'));
				call('set_reexam_allowed', { exam_plan: this.plan, course: r.course, student: r.student, allowed: r.allowed ? 0 : 1 })
					.then(() => { r.allowed = !r.allowed; picked.delete(key(r)); draw(); });
			});

			// upload: Registration ID, Student Name, Course, Type (Re-exam / Improvement), Fee
			const csv = (data, name) => {
				const text = data.map((row) => row.map((v) => `"${String(v == null ? '' : v).replace(/"/g, '""')}"`).join(',')).join('\n');
				const a = document.createElement('a');
				a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8;' }));
				a.download = name; document.body.appendChild(a); a.click(); a.remove();
			};
			$el.find('.xp-ax-tpl').on('click', () => csv([['Registration ID', 'Student Name', 'Course', 'Type', 'Fee'],
				...rows.filter((r) => !r.registration && r.allowed).map((r) => [r.registration_id, r.student_name, r.course_name, r.type, '']),
				...(rows.some((r) => !r.registration) ? [] : [['B26001', 'Sample student', (d.courses[0] || {}).course_name || '', 'Improvement', '500']])],
				`${this.plan} - re-exam and improvement.csv`));
			$el.find('.xp-ax-csv').on('click', () => csv([['Registration ID', 'Student Name', 'Course', 'Type', 'Grade', 'Mark', 'Marks', 'Enrolment', 'Fee', 'Payment'],
				...shown().map((r) => [r.registration_id, r.student_name, r.course_name, r.type, r.grade, r.mark, r.final_marks,
					r.registration ? 'Enrolled' : r.allowed ? 'Not enrolled' : 'Blocked', r.fee || '', r.registration ? (r.paid ? 'Paid' : r.demand_status || r.payment_status) : ''])],
				`${this.plan} - re-exam and improvement students.csv`));
			$el.find('.xp-ax-up').on('click', () => $el.find('.xp-ax-file').trigger('click'));
			$el.find('.xp-ax-file').on('change', (e) => {
				const file = e.target.files[0];
				e.target.value = '';
				if (!file) return;
				const reader = new FileReader();
				reader.onload = () => {
					const lines = String(reader.result).split(/\r?\n/).filter((l) => l.trim());
					const cells = (l) => (l.match(/("([^"]|"")*"|[^,]*)(,|$)/g) || []).map((c) => c.replace(/,$/, '').replace(/^"|"$/g, '').replace(/""/g, '"').trim());
					const head = cells(lines[0] || '').map((h) => h.toLowerCase().replace(/[^a-z]+/g, '_'));
					const col = (...names) => head.findIndex((h) => names.includes(h));
					const ix = { reg: col('registration_id', 'reg_id', 'id'), name: col('student_name', 'name'), course: col('course', 'course_name', 'subject'),
						type: col('type', 'exam_type'), fee: col('fee', 'fee_amount', 'amount') };
					const data = lines.slice(1).map(cells).filter((c) => c.some(Boolean)).map((c) => ({
						registration_id: ix.reg >= 0 ? c[ix.reg] : '', student_name: ix.name >= 0 ? c[ix.name] : '',
						course: ix.course >= 0 ? c[ix.course] : '', type: ix.type >= 0 ? c[ix.type] : 'Re-exam', fee: ix.fee >= 0 ? c[ix.fee] : '' }));
					if (!data.length) { frappe.msgprint(__('No rows found. Use the template: Registration ID, Student Name, Course, Type, Fee.')); return; }
					this.confirm_enrolment(data, () => this.render_after_students($el.empty().off()));
				};
				reader.readAsText(file);
			});
			draw();
		});
	}

	// Who is enrolled, which demands are raised (shown first; created on the button)
	confirm_enrolment(rows, done) {
		const inr = (v) => '₹' + (parseFloat(v) || 0).toLocaleString('en-IN');
		call('preview_enrolment', { exam_plan: this.plan, rows: JSON.stringify(rows) }).then((p) => {
			const skipped = p.lines.length - p.enrol;
			const html = `<div class="xp-alert ${p.enrol ? 'ok' : 'bad'}"><b>${p.enrol}</b> ${__('student(s) will be enrolled')}${p.demands
				? `; <b>${p.demands}</b> ${__('fee demand(s) totalling')} <b>${inr(p.demand_total)}</b> ${__('will be created')}${p.fee_component ? ` (${esc(p.fee_component)})` : ''}`
				: '; ' + __('no fee demands')}.${skipped ? ` <b>${skipped}</b> ${__('row(s) skipped')}.` : ''}</div>
				<div class="xp-table" style="max-height:380px;overflow:auto;margin-top:8px"><table class="table table-sm"><thead><tr>
				<th>${__('Row')}</th><th>${__('Registration ID')}</th><th>${__('Student')}</th><th>${__('Course')}</th><th>${__('Type')}</th><th class="num">${__('Fee')}</th><th>${__('Will do')}</th><th>${__('Note')}</th></tr></thead><tbody>
				${p.lines.map((x) => `<tr><td>${x.sheet_row}</td><td>${esc(x.registration_id)}</td><td>${esc(x.student_name)}</td><td>${esc(x.course)}</td><td>${__(x.type)}</td>
					<td class="num">${x.fee ? inr(x.fee) : '—'}</td>
					<td>${x.action !== 'enrol' ? `<span class="xp-pill bad">${__('Skip')}</span>` : x.demand ? `<span class="xp-pill ok">${__('Enrol + demand')}</span>` : `<span class="xp-pill ok">${__('Enrol')}</span>`}</td>
					<td class="xp-muted">${esc(x.note || '')}</td></tr>`).join('')}</tbody></table></div>`;
			const d = new frappe.ui.Dialog({ title: __('Enrol students'), size: 'extra-large', fields: [{ fieldtype: 'HTML', options: html }],
				secondary_action_label: __('Close'), secondary_action: () => d.hide() });
			if (p.enrol) {
				d.set_primary_action(p.demands ? __('Enrol {0} & create {1} demand(s)', [p.enrol, p.demands]) : __('Enrol {0} student(s)', [p.enrol]), () =>
					call('enrol_students', { exam_plan: this.plan, rows: JSON.stringify(rows) }).then((r) => {
						d.hide();
						frappe.show_alert({ message: __('{0} enrolled', [r.enrolled]) + (r.demands.length ? ', ' + __('{0} fee demand(s) created', [r.demands.length]) : ''), indicator: 'green' }, 6);
						if (r.errors.length) frappe.msgprint({ title: __('Not enrolled'), message: r.errors.map(esc).join('<br>'), indicator: 'orange' });
						done && done();
					}));
			}
			d.show();
		});
	}

	add_styles() {
		if (document.getElementById('xp-styles')) return;
		$('head').append(`<style id="xp-styles">
			.xp-wrap{display:flex;flex-direction:column;gap:16px;padding:8px 0 40px}
			/* NLSIU maroon on every action button of this page (header, planner and the
			   screens mounted in steps 3-5). Scoped to the page so other desk pages keep
			   Frappe's look; step cards, tabs, pagination and the maroon-header Sort are left alone. */
			#page-examination-planner :is(.btn-default,.btn-secondary,.er2-btn,.tr-btn,.pr-btn,.rs-btn):not(.primary):not(.danger):not(.btn-primary){background:#fff;border:1px solid var(--er-brand-border,#E8B4BE);color:var(--er-brand,#920C24)}
			#page-examination-planner :is(.btn-default,.btn-secondary,.er2-btn,.tr-btn,.pr-btn,.rs-btn):not(.primary):not(.danger):not(.btn-primary):is(:hover,:focus-visible):not(:disabled):not([disabled]){background:var(--er-brand-softest,#FBEEF0);border-color:var(--er-brand,#920C24);color:var(--er-brand,#920C24)}
			#page-examination-planner :is(.btn-primary,.er2-btn.primary,.tr-btn.primary,.pr-btn.primary,.rs-btn.primary,.rs-btn.danger){background:var(--er-brand,#920C24);border-color:var(--er-brand,#920C24);color:#fff}
			#page-examination-planner :is(.btn-primary,.er2-btn.primary,.tr-btn.primary,.pr-btn.primary,.rs-btn.primary,.rs-btn.danger):is(:hover,:focus-visible):not(:disabled):not([disabled]){background:var(--er-brand-dark,#6E091B);border-color:var(--er-brand-dark,#6E091B);color:#fff;opacity:1}
			#page-examination-planner :is(.btn,.er2-btn,.tr-btn,.pr-btn,.rs-btn):focus-visible{outline:none;box-shadow:0 0 0 3px var(--er-brand-soft,#F5D9DE)}
			/* workspace: section rail + plan header (Overview, Courses and the five steps) */
			.xw{display:grid;grid-template-columns:220px minmax(0,1fr);gap:20px;align-items:start}
			.xw-rail{position:sticky;align-self:start;top:calc(var(--page-head-height,45px) + 8px);display:flex;flex-direction:column;gap:14px;min-width:0}
			.xw-pick{display:flex;flex-direction:column;gap:4px;margin:0}
			.xw-pick small{font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.05em;font-weight:600}
			.xw-pick select{font-weight:600}
			.xw-nav{display:flex;flex-direction:column;gap:2px}
			.xw-nav-btn{display:flex;align-items:center;gap:9px;border:0;background:none;padding:7px 9px;border-radius:7px;color:var(--text-color);text-align:left;font-weight:500;cursor:pointer;width:100%}
			.xw-nav-btn:hover{background:var(--subtle-fg)}
			.xw-nav-btn[aria-current="page"]{background:var(--card-bg);box-shadow:inset 3px 0 0 var(--er-brand,#920C24),0 0 0 1px var(--border-color);color:var(--text-color)}
			.xw-nav-btn .icon{flex:none;opacity:.75}
			.xw-nav-btn span:not(.xw-ct){flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
			.xw-ct{font-size:11px;font-weight:600;color:var(--text-muted);font-variant-numeric:tabular-nums;background:var(--subtle-fg);border-radius:999px;padding:0 7px;line-height:18px}
			.xw-ct.hot{color:var(--red-600,#c0392b);background:var(--bg-red,#fde8e8)}
			.xw-main{min-width:0;display:flex;flex-direction:column;gap:16px}
			.xw-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 24px;border-bottom:1px solid var(--border-color);padding-bottom:14px}
			.xw-title{min-width:0}
			.xw-title h2{font-family:var(--er-font);font-size:20px;margin:0 0 6px;line-height:1.3;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
			.xw-facts{display:flex;flex-wrap:wrap;align-items:center;gap:6px 16px;font-size:12.5px;color:var(--text-muted)}
			.xw-fact{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
			.xw-fact .icon{opacity:.7}
			.xw-badge{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;font-weight:600;padding:1px 9px;border-radius:999px;background:var(--subtle-fg);color:var(--text-muted);white-space:nowrap}
			.xw-badge::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;opacity:.7}
			.xw-badge.on{background:var(--bg-green,#e5f4ea);color:var(--text-on-green,#1d6b3a)}
			.xw-head-side{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
			.xw-done{display:flex;flex-direction:column;gap:5px;min-width:180px;font-size:12.5px;color:var(--text-muted)}
			.xw-done b{color:var(--text-color);font-variant-numeric:tabular-nums}
			.xw-done-bar{display:block;height:6px;border-radius:3px;background:var(--subtle-fg);overflow:hidden}
			.xw-done-bar i{display:block;height:100%;background:var(--green-500,#22c55e);border-radius:3px}
			.xw-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--border-color);border-bottom:1px solid var(--border-color)}
			.xw-stat{display:flex;flex-direction:column;gap:1px;border:0;background:none;text-align:left;padding:12px 14px;cursor:pointer;min-width:0}
			.xw-stat+.xw-stat{border-left:1px solid var(--border-color)}
			.xw-stat:hover{background:var(--subtle-fg)}
			.xw-stat .l{font-size:12px;color:var(--text-muted)}
			.xw-stat .v{font-size:22px;font-weight:700;color:var(--text-color);font-variant-numeric:tabular-nums;line-height:1.25}
			.xw-stat .v small{font-size:12.5px;font-weight:500;color:var(--text-muted)}
			.xw-stat .v.bad{color:var(--red-600,#c0392b)}
			.xw-stat .s{font-size:12px;color:var(--text-muted)}
			.xw-ov>*{min-width:0}
			.xw-sec{display:flex;flex-direction:column;gap:8px}
			.xw-sec-h{display:flex;align-items:baseline;gap:8px;border-bottom:1px solid var(--border-color);padding-bottom:6px}
			.xw-sec-h h4{margin:0;font-size:13.5px;font-weight:700}.xw-sec-h span{font-size:12px;color:var(--text-muted)}
			.xw-att{list-style:none;margin:0;padding:0}
			.xw-att li{display:grid;grid-template-columns:14px minmax(0,1fr) auto;gap:10px;align-items:start;padding:10px 0;border-bottom:1px solid var(--border-color)}
			.xw-att li:last-child{border-bottom:0}
			.xw-att b{display:block;font-weight:600;color:var(--text-color)}
			.xw-att small{display:block;color:var(--text-muted);font-size:12px;margin-top:1px}
			.xw-sev{width:9px;height:9px;border-radius:50%;margin-top:6px}
			.xw-sev.r{background:var(--red-500,#ef4444)}.xw-sev.a{background:var(--orange-500,#f59e0b)}.xw-sev.g{background:var(--green-500,#22c55e)}.xw-sev.b{background:var(--blue-500,#3b82f6)}
			.xw-quiet{margin:0;color:var(--text-muted)}
			.t-gray{background:var(--gray-400,#9ca3af)}.s-Setup.t-gray{background:var(--gray-300,#d1d5db)}
			.t-blue{background:var(--blue-500,#3b82f6)}.s-Scheduled.t-blue{background:var(--blue-300,#93c5fd)}
			.t-violet{background:var(--purple-500,#8b5cf6)}
			.t-green{background:var(--green-500,#22c55e)}.s-Published.t-green{background:var(--green-700,#15803d)}
			.xw-pill{display:inline-block;font-size:11.5px;font-weight:600;padding:1px 8px;border-radius:999px;white-space:nowrap;background:var(--subtle-fg);color:var(--text-color)}
			.xw-pill.t-gray{background:var(--subtle-fg);color:var(--text-muted)}
			.xw-pill.t-blue{background:var(--bg-blue,#e8f0fe);color:var(--text-on-blue,#1d4ed8)}
			.xw-pill.t-violet{background:var(--bg-purple,#f3e8ff);color:var(--text-on-purple,#6d28d9)}
			.xw-pill.t-green{background:var(--bg-green,#e5f4ea);color:var(--text-on-green,#1d6b3a)}
			/* Courses tabs use the page's segmented tabs (.xp-rtabs); the count says how many and how urgent */
			.xw-n{min-width:20px;text-align:center;font-size:11px;font-weight:700;line-height:18px;border-radius:999px;padding:0 6px;font-variant-numeric:tabular-nums;background:var(--card-bg);color:var(--text-muted);font-family:var(--font-stack,inherit)}
			.xw-n.k-action:not(.zero){background:var(--bg-red,#fde8e8);color:var(--red-600,#c0392b)}
			.xw-n.k-ready:not(.zero){background:var(--bg-green,#e5f4ea);color:var(--text-on-green,#1d6b3a)}
			.xw-n.zero{opacity:.6}
			.xp-rtab.on .xw-n{background:rgba(255,255,255,.22);color:#fff;opacity:1}
			.xw-board .xp-bar .xw-q{max-width:260px}
			.xw-grp{display:flex;align-items:center;gap:6px;margin:0;font-size:12px;color:var(--text-muted);font-weight:400;white-space:nowrap}
			.xw-chip{display:inline-flex;align-items:center;gap:4px;font-size:12px;background:var(--subtle-fg);border-radius:999px;padding:2px 4px 2px 10px}
			.xw-chip-x{border:0;background:none;cursor:pointer;color:var(--text-muted);font-size:14px;line-height:1}
			.xw-table td small{display:block;color:var(--text-muted);font-size:11.5px}
			.xw-table td:first-child b{font-weight:600}
			.xw-row{cursor:pointer}.xw-row:hover td{background:var(--subtle-fg)}
			.xw-grp-row td{background:var(--subtle-fg);font-weight:700;font-size:12px}
			.xw-grp-row span{font-weight:400;color:var(--text-muted);margin-left:4px}
			.xw-prog-cell{max-width:160px;white-space:normal}
			.xw-mini{display:flex;align-items:center;gap:8px;min-width:110px}
			.xw-mini>span{flex:1;height:5px;background:var(--subtle-fg);border-radius:3px;overflow:hidden;min-width:40px}
			.xw-mini i{display:block;height:100%;background:var(--gray-500,#6b7280)}.xw-mini i.full{background:var(--green-500,#22c55e)}
			.xw-mini em{font-style:normal;font-size:12px;color:var(--text-muted);font-variant-numeric:tabular-nums;white-space:nowrap}
			.xw-next{display:inline-flex;align-items:center;gap:6px;font-weight:600;font-size:12.5px;white-space:nowrap}
			.xw-next i{width:8px;height:8px;border-radius:50%}
			.xw-next.k-action i{background:var(--red-500,#ef4444)}.xw-next.k-ready i{background:var(--green-500,#22c55e)}
			.xw-next.k-wait i{border:2px solid var(--gray-400,#9ca3af)}.xw-next.k-done i{background:var(--gray-400,#9ca3af)}
			.xw-act{margin-top:4px}
			.xw-access{display:flex;gap:10px;align-items:flex-start;background:var(--bg-orange,#fff7ed);border-radius:8px;padding:9px 12px;font-size:12.5px;color:var(--text-color)}
			.xw-access .icon{flex:none;margin-top:1px}
			.xw-tm{display:flex;flex-direction:column;gap:12px}
			.xw-tm-note{margin:0;color:var(--text-muted)}
			.xw-tm-help{margin:0;font-size:12px;color:var(--text-muted)}
			.xw-tm-help b{color:var(--text-color);font-weight:600}
			.xw-tm-add{display:flex;flex-direction:column;gap:8px}
			.xw-tm-addbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
			.xw-tm-addbar .xw-tm-q{flex:1 1 260px;min-width:0}
			.xw-tm-addset{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
			.xw-tm-sel{width:auto;display:inline-block;height:28px;padding:2px 26px 2px 8px;font-size:12.5px;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23888' stroke-width='1.5'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 9px center}
			.xw-tm-psum{display:flex;flex-wrap:wrap;align-items:center;gap:4px;margin-top:6px}
			.xw-tm-psum .xw-tm-ptag{margin:0}
			.xw-tm-res{background:var(--card-bg);border:1px solid var(--border-color);border-radius:8px;max-height:220px;overflow:auto;padding:4px}
			.xw-tm-res>span{display:block;padding:6px 8px}
			.xw-tm-opt{display:flex;align-items:center;gap:9px;margin:0;padding:6px 8px;border-radius:6px;font-weight:400;cursor:pointer}
			.xw-tm-opt:hover{background:var(--subtle-fg)}
			.xw-tm-opt span{display:flex;flex-direction:column}
			.xw-tm-opt small{color:var(--text-muted);font-size:11.5px}
			.xw-tm-picks{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
			.xw-tm-bulkbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:12.5px;padding:6px 10px;border-radius:8px;background:var(--bg-blue,#eff6ff)}
			.xw-tm-bulkprogs{display:flex;flex-direction:column;align-items:flex-start;gap:8px;padding:8px 10px 0}
			.xw-tm-wrap{border:1px solid var(--border-color);border-radius:10px;overflow:hidden}
			.xw-tm-table{width:100%;border-collapse:collapse;font-size:13px}
			.xw-tm-table th{font-size:11.5px;font-weight:600;color:var(--text-muted);text-align:left;padding:8px 12px;background:var(--subtle-fg);border-bottom:1px solid var(--border-color);white-space:nowrap}
			.xw-tm-table td{padding:9px 12px;border-bottom:1px solid var(--border-color);vertical-align:top}
			.xw-tm-table tbody tr:last-child td{border-bottom:0}
			.xw-tm-table tr.me td{background:var(--subtle-fg)}
			.xw-tm-table tr.sel td{background:var(--bg-blue,#eff6ff)}
			.xw-tm-table .xw-tm-c{width:36px;text-align:center}
			.xw-tm-table td.tick,.xw-tm-table td.x{vertical-align:middle}
			.xw-tm-table td.acc{width:160px}
			.xw-tm-table td.prog{width:42%}
			.xw-tm-table input[type=checkbox]{margin:0}
			.xw-tm-who{display:flex;align-items:center;gap:9px;min-width:0}
			.xw-tm-who span{display:flex;flex-direction:column;min-width:0}
			.xw-tm-who b{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
			.xw-tm-who em{font-style:normal;font-weight:500;font-size:11px;color:var(--text-muted)}
			.xw-tm-who small{color:var(--text-muted);font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
			.xw-tm-progs{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:6px}
			.xw-tm-prog{display:inline-flex;align-items:center;gap:6px;margin:0;font-weight:400;font-size:12px;border:1px solid var(--border-color);border-radius:6px;padding:3px 8px;cursor:pointer;background:var(--card-bg)}
			.xw-tm-prog input{margin:0}
			.xw-tm-acc{font-size:12px;font-weight:600}
			.xw-tm-acc.ro{color:var(--text-muted)}
			.xw-tm-ptag{display:inline-block;font-size:12px;background:var(--subtle-fg);border-radius:6px;padding:2px 8px;margin:0 4px 4px 0}
			.xw-tm-err{min-height:18px;font-size:12.5px}
			.xw-teamsec{display:flex;flex-direction:column;gap:14px}
			.xw-teamsec-h{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
			.xw-teamsec-h h4{margin:0 0 4px;font-size:15px;font-weight:700}
			.xw-teamsec-h p{margin:0;font-size:12.5px;color:var(--text-muted)}
			.xw-tm-foot{position:sticky;bottom:0;z-index:2;display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:10px 12px;margin:0 -4px;background:var(--card-bg);border:1px solid var(--border-color);border-radius:10px}
			.xw-tm-foot .xw-tm-state{margin-right:auto;font-size:12.5px;color:var(--text-muted)}
			.xw-tm-foot.dirty{border-color:var(--yellow-300,#fcd34d);background:var(--bg-yellow,#fffbeb)}
			.xw-tm-foot.dirty .xw-tm-state{color:var(--yellow-800,#92400e);font-weight:600}
			.xw-log{display:flex;flex-direction:column;gap:12px;align-items:stretch}
			.xw-log-bar{display:flex;flex-wrap:wrap;gap:6px}
			.xw-log-f{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--border-color);background:var(--card-bg);border-radius:999px;padding:3px 10px;font-size:12.5px;cursor:pointer;color:var(--text-color)}
			.xw-log-f.on{border-color:var(--er-brand,#920C24);color:var(--er-brand,#920C24);font-weight:600}
			.xw-log-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:10px}
			.xw-log-day{font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--text-muted);padding-top:6px}
			.xw-log-item{border:1px solid var(--border-color);border-radius:10px;overflow:hidden}
			.xw-log-head{display:flex;align-items:center;gap:8px;padding:8px 12px;background:var(--subtle-fg);font-size:13px}
			.xw-log-head .xw-log-text{flex:1;min-width:0}
			.xw-log-head time{font-size:12px;color:var(--text-muted);white-space:nowrap}
			.xw-log-created .xw-log-head{background:none}
			.xw-log-lines{list-style:none;margin:0;padding:0}
			.xw-log-lines li{display:grid;grid-template-columns:76px minmax(140px,1fr) minmax(0,1.6fr);gap:4px 12px;align-items:start;padding:8px 12px;border-top:1px solid var(--border-color);font-size:12.5px}
			.xw-log-tag{justify-self:start;font-size:11px;font-weight:700;border-radius:6px;padding:2px 7px}
			.xw-log-tag.k-added{background:var(--bg-green,#e8f5e9);color:var(--green-700,#15803d)}
			.xw-log-tag.k-changed{background:var(--bg-blue,#eff6ff);color:var(--blue-700,#1d4ed8)}
			.xw-log-tag.k-removed{background:var(--bg-red,#fde8e8);color:var(--red-700,#b91c1c)}
			.xw-log-who{display:flex;flex-direction:column;min-width:0}
			.xw-log-who small{color:var(--text-muted);font-size:11.5px;overflow:hidden;text-overflow:ellipsis}
			.xw-log-what{color:var(--text-color)}
			.xw-log-what s{color:var(--text-muted)}
			.xw-log-more{align-self:center}
			@media (max-width:767px){.xw-log-lines li{grid-template-columns:auto minmax(0,1fr)}.xw-log-lines .xw-log-what{grid-column:1/-1}}
			@media (max-width:767px){.xw-tm-table thead{display:none}.xw-tm-table tr{display:grid;grid-template-columns:36px minmax(0,1fr) 40px;grid-template-areas:'tick who x' '. acc acc' '. prog prog'}.xw-tm-table td{border-bottom:0;padding:6px 8px}.xw-tm-table tr+tr{border-top:1px solid var(--border-color)}.xw-tm-table td.tick{grid-area:tick}.xw-tm-table td.who{grid-area:who}.xw-tm-table td.x{grid-area:x}.xw-tm-table td.acc{grid-area:acc;width:auto}.xw-tm-table td.prog{grid-area:prog;width:auto}}
			.xw-ov{margin-top:18px}
			.xw-table td.num,.xw-table td:nth-child(5),.xw-table td:nth-child(7){white-space:nowrap}
			.xw-empty{display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center;padding:28px 12px;color:var(--text-muted)}
			.xw-empty b{color:var(--text-color)}
			@media (max-width:991px){
				.xw{grid-template-columns:minmax(0,1fr)}
				.xw-rail{position:static}
				.xw-nav{flex-direction:row;overflow-x:auto}
				.xw-nav-btn{width:auto;white-space:nowrap}
				.xw-nav-btn span:not(.xw-ct){overflow:visible}
				.xw-ov{grid-template-columns:minmax(0,1fr)}
				.xw-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
				.xw-stat:nth-child(3){border-left:0}
				.xw-stat:nth-child(n+3){border-top:1px solid var(--border-color)}
			}
			.xp-card{border:1px solid var(--border-color);border-radius:10px;background:var(--card-bg);padding:16px;display:flex;flex-direction:column;gap:12px}
			.xp-card+.xp-card{margin-top:4px}
			.xp-card-head{display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;align-items:flex-start}
			.xp-card-head h4{margin:0 0 4px;font-weight:700}.xp-card-head p{margin:0;color:var(--text-muted);max-width:90ch}
			.xp-saves{font-size:12px;color:var(--text-muted);border:1px dashed var(--border-color);border-radius:6px;padding:3px 8px}
			.xp-card-body{display:flex;flex-direction:column;gap:12px}
			.xp-table{overflow-x:auto;border:1px solid var(--border-color);border-radius:8px}
			.xp-table table{margin:0}.xp-table th{font-size:12px;color:var(--text-muted);white-space:nowrap;background:var(--subtle-fg)}
			.xp-table td{vertical-align:middle}.xp-table td:first-child{min-width:180px}.xp-table td.num{text-align:right;font-variant-numeric:tabular-nums}
			.xp-table select,.xp-table input.form-control{min-width:160px}
			.xp-wrap select.form-control,.xp-wrap input.form-control{background-color:var(--control-bg,#fff);border:1px solid var(--border-color,#d1d5db);border-radius:6px;height:32px;color:var(--text-color);font-family:inherit;font-size:13px}
			.xp-wrap select.form-control{appearance:none;-webkit-appearance:none;padding-right:28px;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%236b7280' stroke-width='2'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 8px center}
			.xp-wrap select.form-control:focus,.xp-wrap input.form-control:focus{border-color:var(--er-brand,#920C24);box-shadow:0 0 0 2px var(--er-brand-soft,#f6dde1)}
			.xp-wrap .btn-default{background:var(--control-bg,#fff);border:1px solid var(--border-color,#d1d5db);color:var(--text-color)}
			.xp-wrap .btn-default:hover{border-color:var(--er-brand,#920C24);color:var(--er-brand,#920C24)}
			.xp-wrap .btn-primary{background:var(--er-brand,#920C24);border-color:var(--er-brand,#920C24);color:#fff}
			.xp-wrap .btn[disabled]{opacity:.5}
			.xp-guide{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;border-left:4px solid var(--blue-500,#3b82f6);background:var(--bg-blue,#eff6ff);border-radius:6px;padding:10px 14px}
			.xp-guide.warn{border-color:var(--orange-500,#f59e0b);background:var(--bg-orange,#fff7ed)}
			.xp-guide.ok{border-color:var(--green-500,#22c55e);background:var(--bg-green,#f0fdf4)}
			.xp-guide-actions{display:flex;gap:8px;flex-basis:100%}
			.xp-wrap .btn[disabled]{cursor:not-allowed}
			.xp-table tr.xp-flag td{background:var(--bg-red,#fde6e8)}
			.xp-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.xp-bar select{max-width:220px}
			.xp-soft{background:var(--subtle-fg);border-radius:8px;padding:8px 10px}
			.xp-grow{flex:1}
			.xp-pill{display:inline-block;font-size:11px;font-weight:700;padding:2px 7px;border-radius:4px;margin:1px 0}
			.xp-pill.ok{background:var(--bg-green,#e5f4ea);color:var(--text-on-green,#1d6b3a)}
			.xp-pill.warn{background:var(--bg-yellow,#fdf1d2);color:var(--text-on-yellow,#8a5a00)}
			.xp-pill.bad{background:var(--bg-red,#fde6e8);color:var(--text-on-red,#b0182b)}
			.xp-pill.info{background:var(--bg-blue,#e6edf9);color:var(--text-on-blue,#2d4f8a)}
			.xp-msg{min-width:220px;white-space:normal}
			.xp-muted{color:var(--text-muted);font-size:12px}
			.xp-pub-bar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:10px 12px;margin-bottom:12px;border:1px solid var(--border-color);border-radius:10px;background:var(--subtle-fg,#f8fafc)}
			.xp-pub-bar b{margin-right:6px;color:var(--text-muted)}.xp-pub-bar.on{border-color:var(--bg-green,#cdebd8);background:var(--bg-green,#e5f4ea)}
			.xp-pub-bar.on b{color:var(--text-on-green,#1d6b3a)}
			.xp-rx-tt{border:1px solid var(--border-color);border-radius:10px;padding:14px;margin-bottom:16px}
			.xp-ct tbody tr.xp-crow{cursor:pointer}.xp-ct tbody tr.xp-crow:hover td{background:var(--er-brand-softest,#FBEEF0)}
			.xp-ct th.num,.xp-ct td.num{text-align:center;width:110px;white-space:nowrap;font-variant-numeric:tabular-nums}.xp-ct th,.xp-ct td{padding-left:14px;padding-right:14px}.xp-ct th:nth-child(6),.xp-ct td:nth-child(6){min-width:140px}.xp-ct th:nth-child(7),.xp-ct td:nth-child(7){width:130px;white-space:nowrap}.xp-ct td:nth-child(7) .xp-pill{margin-left:-7px}.xp-ct td.act{text-align:right;white-space:nowrap;width:1%}.xp-ct td small{color:var(--text-muted)}.xp-warn-text{color:var(--text-on-yellow,#8a5a00)!important}
			.xp-course-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding-bottom:12px;margin-bottom:12px;border-bottom:1px solid var(--border-color)}
			.xp-course-head h4{margin:0 0 0 6px;font-family:var(--er-font);font-size:16px;font-weight:700}
			.xp-rtabs{display:flex;align-self:flex-start;max-width:100%;gap:4px;padding:4px;margin-bottom:6px;overflow-x:auto;scrollbar-width:none;background:var(--subtle-fg,#f4f4f5);border:1px solid var(--border-color,#e5e7eb);border-radius:12px}.xp-rtabs::-webkit-scrollbar{display:none}.xp-rtab{position:relative;flex:0 0 auto;display:inline-flex;align-items:center;gap:6px;background:transparent;border:0;border-radius:9px;padding:8px 16px;font-family:var(--er-font);font-weight:600;font-size:13.5px;line-height:1.2;color:var(--text-muted,#6b7280);white-space:nowrap;cursor:pointer;transition:background .15s,color .15s,box-shadow .15s}.xp-rtab:hover:not(.on){background:var(--er-brand-softest,#FBEEF0);color:var(--er-brand,#920C24)}.xp-rtab.on{background:var(--er-brand,#920C24);color:#fff;box-shadow:0 2px 6px rgba(146,12,36,.28)}.xp-rtab:focus-visible{outline:none;box-shadow:0 0 0 3px var(--er-brand-soft,#F5D9DE)}.xp-rtab.on:focus-visible{box-shadow:0 0 0 3px var(--er-brand-soft,#F5D9DE),0 2px 6px rgba(146,12,36,.28)}@media (max-width:640px){.xp-rtabs{align-self:stretch}.xp-rtab{padding:8px 12px;font-size:13px}}
			
			
			.xp-schema-link{background:none;border:0;padding:0;font:inherit;font-weight:700;font-size:13px;color:var(--er-brand,#920C24);text-decoration:underline dotted;text-underline-offset:3px;cursor:pointer;text-align:left}
			.xp-schema-link:hover{text-decoration-style:solid}.xp-peek{font-size:11.5px;justify-self:start}
			.xp-sv{font-family:var(--er-font,Georgia,serif);font-size:13px}
			.xp-sv-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:14px}
			.xp-sv-stats span{border:1px solid var(--border-color);border-radius:8px;padding:10px 12px;background:var(--er-brand-softest,#FBEEF0)}
			.xp-sv-stats small{display:block;color:var(--text-muted);font-size:11px}.xp-sv-stats b{font-size:18px;color:var(--er-brand,#920C24)}
			.xp-sv-comp{border:1px solid var(--border-color);border-radius:8px;margin-bottom:10px;overflow:hidden}
			.xp-sv-comp-head{display:flex;justify-content:space-between;gap:8px;align-items:center;padding:9px 12px;background:var(--subtle-fg,#f7f7f8)}
			.xp-sv-comp-head span{color:var(--text-muted);font-size:12px}
			.xp-sv-table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
			.xp-sv-table th{font-size:11px;color:var(--text-muted);text-align:left;padding:7px 12px;border-bottom:1px solid var(--border-color);font-weight:700}
			.xp-sv-table td{padding:7px 12px;border-bottom:1px solid var(--border-color)}.xp-sv-table tr:last-child td{border-bottom:0}
			.xp-sv-table .num{text-align:right}.xp-sv-table tr.fail td{background:var(--bg-red,#fde6e8)}
			.xp-sv-table td small{color:var(--text-muted)}.xp-sv > .xp-sv-table{border:1px solid var(--border-color);border-radius:8px}
			.xp-map-progress{display:flex;flex-direction:column;gap:6px;min-width:240px}.xp-map-progress b{font-size:13px}
			.xp-bar-track{height:6px;border-radius:3px;background:var(--gray-200,#e6e9ec);overflow:hidden}.xp-bar-track i{display:block;height:100%;background:var(--er-brand,#920C24)}
			.xp-cr-group{margin-top:16px}.xp-cr-title{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
			.xp-cr-title h5{margin:0;font-family:var(--er-font);font-size:14px;font-weight:700}
			.xp-count{display:inline-block;min-width:22px;text-align:center;font-size:11px;padding:1px 7px;border-radius:999px;background:var(--er-brand-softest,#FBEEF0);color:var(--er-brand,#920C24);margin-left:4px}
			.xp-cr{display:grid;grid-template-columns:minmax(200px,1.1fr) minmax(0,2fr) auto;gap:16px;align-items:center;border:1px solid var(--border-color);border-radius:10px;padding:12px 14px;margin-bottom:8px;background:var(--card-bg)}
			.xp-cr.todo{border-left:3px solid var(--er-brand-light,#C4566A)}.xp-cr.editing{border-color:var(--er-brand-border,#E8B4BE);background:var(--er-brand-softest,#FBEEF0)}
			.xp-cr-name b{display:block;font-size:13.5px}.xp-cr-name small{color:var(--text-muted);font-size:11.5px}
			.xp-cr-view{display:flex;gap:22px;align-items:center;flex-wrap:wrap}.xp-cr-view span small{display:block;color:var(--text-muted);font-size:11px}
			.xp-cr-view span b{font-size:13px}.xp-cr-view .xp-pill{margin-left:auto}
			.xp-cr-edit{display:grid;grid-template-columns:1fr 1fr;gap:8px;align-items:center}.xp-cr-edit select{min-width:0!important}
			.xp-why{grid-column:1/-1;color:var(--text-muted);font-size:11.5px}
			.xp-cr-act{display:flex;gap:6px;justify-content:flex-end;white-space:nowrap}
			.xp-next{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-top:16px;padding:12px 14px;border-radius:10px;background:var(--bg-green,#e5f4ea)}
			.xp-next span{font-weight:700;color:var(--text-on-green,#1d6b3a)}
			@media (max-width:860px){.xp-cr{grid-template-columns:1fr}.xp-cr-act{justify-content:flex-start}.xp-cr-edit{grid-template-columns:1fr}}
			.xp-tt td:first-child{min-width:150px}.xp-table .xp-tt .xp-d{min-width:135px}.xp-table .xp-tt .xp-s,.xp-table .xp-tt .xp-e{min-width:110px}
			.xp-table .xp-tt .xp-v{min-width:160px}.xp-table .xp-tt input.xp-c{min-width:64px;width:72px}.xp-table .xp-tt .xp-f{min-width:140px}.xp-tt .xp-msg{min-width:90px}.xp-msg .xp-pill{display:block;font-weight:600}
			.xp-tab{display:none;flex-direction:column;gap:12px}.xp-tab.on{display:flex}.xp-card 
			.xp-tools,.xp-filters{gap:8px}
			.xp-filters{align-items:flex-end;padding:8px 10px;border:1px solid var(--border-color);border-radius:8px;background:var(--subtle-fg,#f8f8f8)}
			.xp-filters label{display:flex;flex-direction:column;gap:2px;margin:0;font-size:11px;font-weight:600;color:var(--text-muted)}
			.xp-filters .form-control{width:170px;min-width:0!important;font-weight:400}.xp-filters .xp-count-lines{align-self:center;margin-left:auto}
			.xp-tab .xp-pub-bar{margin-bottom:0;padding:6px 12px}
			.xp-sheet{overflow:auto;max-height:72vh;border:1px solid var(--gray-400,#bdbdbd);border-radius:6px;background:var(--card-bg,#fff)}
			.xp-sheet table{border-collapse:separate;border-spacing:0;table-layout:fixed;width:max-content;font-size:12.5px}
			.xp-sheet th,.xp-sheet td{border-right:1px solid var(--gray-400,#bdbdbd);border-bottom:1px solid var(--gray-400,#bdbdbd);padding:0;vertical-align:top;background:var(--card-bg,#fff)}
			.xp-sheet thead th{position:sticky;top:0;z-index:2;background:var(--gray-300,#d6d6d6);color:var(--text-color);font-weight:700;text-align:center;vertical-align:middle;padding:6px;line-height:1.25;white-space:normal}
			.xp-sheet th.xp-sl,.xp-sheet td.xp-sl{position:sticky;left:0;z-index:1}.xp-sheet thead th.xp-dt,.xp-sheet td.xp-dt:nth-child(2){position:sticky;left:50px;z-index:1}
			.xp-sheet thead th.xp-sl,.xp-sheet thead th.xp-dt{z-index:3}
			.xp-sheet th.xp-sess span{display:flex;justify-content:center;gap:2px;font-weight:400;font-size:11.5px;white-space:nowrap;margin-top:2px}
			.xp-sheet .xp-st{border:1px solid transparent;border-radius:4px;background:rgba(255,255,255,.5);font:inherit;width:100px;padding:0 2px}
			.xp-sheet tr.xp-day td{background:var(--gray-200,#e8e8e8);padding:0}
			.xp-day-in{position:sticky;left:0;display:flex;gap:8px;align-items:center;padding:6px 10px;width:max-content}
			.xp-day-in .btn{font-weight:400}
			.xp-sheet td.xp-sl,.xp-sheet td.xp-dt{text-align:center;font-weight:700;padding:8px 4px}
			.xp-sheet td.xp-blank{background:var(--subtle-fg,#f7f7f7);text-align:center;vertical-align:middle}
			.xp-sheet td.xp-none{padding:24px;text-align:center;color:var(--text-muted)}
			.xp-sheet .xp-in{display:block;width:100%;border:0;background:transparent;padding:7px 8px;font:inherit;color:var(--text-color);min-height:34px;field-sizing:content;resize:none;overflow:hidden;line-height:1.35}
			.xp-sheet td:has(.xp-in){cursor:text}
			.xp-sheet .xp-in:focus{outline:none}
			.xp-sheet td:focus-within{box-shadow:inset 0 0 0 2px var(--er-brand,#920C24);background:var(--control-bg,#fff)}
			.xp-sheet td.xp-bad,.xp-sheet td.xp-bad .xp-in{background:var(--bg-red,#fde6e8)}.xp-sheet td.xp-warn{background:var(--bg-yellow,#fdf1d2)}
			.xp-sheet td.xp-txt>.xp-in{text-decoration:underline dotted var(--orange-500,#f59e0b);text-underline-offset:3px}
			.xp-sub{display:flex;align-items:center;padding:0 8px 6px;font-size:11px}.xp-sheet td.xp-paper-c{position:relative}
			.xp-ctag{display:inline-flex;align-items:center;gap:4px;background:var(--er-brand-softest,#FBEEF0);color:var(--er-brand,#920C24);border-radius:10px;padding:0 4px 0 8px}
			.xp-ctag button{border:0;background:none;color:inherit;padding:0 2px;line-height:1;cursor:pointer}
			.xp-ln-act{visibility:hidden;display:flex;gap:4px;position:absolute;right:4px;bottom:4px}.xp-sheet tr:hover .xp-ln-act,.xp-paper-c:focus-within .xp-ln-act{visibility:visible}
			.xp-ln-act button{border:1px solid var(--border-color);background:var(--control-bg,#fff);border-radius:4px;font-size:11px;padding:0 6px;line-height:18px;color:var(--text-color)}
			.xp-ln-act .xp-del:hover{color:var(--red-600,#c0262d);border-color:currentColor}
			.xp-pick{position:absolute;z-index:1050;max-height:260px;overflow:auto;background:var(--card-bg,#fff);border:1px solid var(--border-color,#d1d5db);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.14);padding:4px;font-size:12.5px}
			.xp-pick-i{display:flex;justify-content:space-between;gap:12px;padding:6px 10px;border-radius:5px;cursor:pointer;white-space:nowrap}
			.xp-pick-i small{color:var(--text-muted)}.xp-pick-i.on,.xp-pick-i:hover{background:var(--er-brand-softest,#FBEEF0);color:var(--er-brand,#920C24)}
			.xp-ax-mark{color:var(--er-brand,#920C24);font-weight:800;margin-left:1px}
			.xp-ax{display:flex;flex-direction:column;gap:12px}
			.xp-ax-window>b{flex-basis:100%;font-size:13px;color:var(--text-color)}
			.xp-filters label{flex:0 0 auto}.xp-filters [data-f="type"]{width:210px}
			.xp-ax-table,.xp-bc{margin:0}
			.xp-ax-table th,.xp-ax-table td,.xp-bc th,.xp-bc td{vertical-align:middle;padding:8px 10px;text-align:left}
			.xp-table .xp-ax-table td:first-child,.xp-table .xp-bc td:first-child{min-width:0;width:40px;text-align:center}
			.xp-ax-table th:first-child,.xp-bc th:first-child{width:40px;text-align:center}
			.xp-ax-table td:nth-child(2),.xp-bc td:nth-child(4){min-width:200px}
			.xp-ax-table th.num,.xp-ax-table td.num,.xp-bc th.num,.xp-bc td.num{text-align:right}
			.xp-ax-table td.act,.xp-bc td.act{text-align:right;white-space:nowrap}
			.xp-ax-table td small,.xp-bc td small{display:block;margin-top:2px}
			.xp-ce-sheet td{vertical-align:top}.xp-ce-sheet td.xp-subj{padding:6px 8px}.xp-ce-sheet td.xp-subj small{display:block;color:var(--text-muted);font-size:11px}
			/* ── Exam timetable editor: modern look (styles only, scoped to .xp-alloc) ── */
			.xp-alloc .xp-tools{padding:8px 10px;border:1px solid var(--border-color,#e5e7eb);border-radius:10px;background:var(--card-bg,#fff)}
			#page-examination-planner .xp-alloc .xp-clear-tt{color:#b91c1c;border-color:#fecaca}
			#page-examination-planner .xp-alloc .xp-clear-tt:hover{background:#fef2f2;border-color:#b91c1c;color:#b91c1c}
			.xp-alloc .xp-pub-bar{background:var(--card-bg,#fff);border:1px solid var(--border-color,#e5e7eb);border-left:4px solid #f59e0b;border-radius:10px;padding:8px 12px}
			.xp-alloc .xp-pub-bar b{color:#92400e}
			.xp-alloc .xp-pub-bar.on{border-left-color:#16a34a;background:#f0fdf4;border-color:#bbf7d0}
			.xp-alloc .xp-pub-bar.on b{color:#15803d}
			.xp-alloc .xp-filters{background:var(--card-bg,#fff);border-radius:10px}
			.xp-alloc .xp-soft{background:#fffbeb;border:1px solid #fde68a;border-left:4px solid #f59e0b;border-radius:10px;padding:8px 12px}
			.xp-alloc .xp-soft>.xp-muted{color:#92400e;font-weight:600}
			#page-examination-planner .xp-alloc .xp-place{border-style:dashed}
			.xp-alloc .xp-sheet{border:1px solid var(--border-color,#e5e7eb);border-radius:10px;box-shadow:0 1px 2px rgba(15,23,42,.04)}
			.xp-alloc .xp-sheet th,.xp-alloc .xp-sheet td{border-color:#e5e7eb}
			.xp-alloc .xp-sheet thead th{background:#f8fafc;color:#475569;font-size:11.5px;letter-spacing:.02em;border-bottom:2px solid #e2e8f0}
			.xp-alloc .xp-sheet thead th.xp-sess{background:var(--er-brand-softest,#FBEEF0);color:var(--er-brand-dark,#6E091B);border-bottom-color:#E8B4BE}
			.xp-alloc .xp-sheet th.xp-sess span{gap:4px;margin-top:4px}
			.xp-alloc .xp-sheet .xp-st{height:24px;padding:0 4px;border:1px solid rgba(0,0,0,.12);border-radius:6px;background:#fff;color:#1e293b;font-size:11.5px}
			.xp-alloc .xp-sheet .xp-st:focus{outline:none;border-color:var(--er-brand,#920C24);box-shadow:0 0 0 2px var(--er-brand-soft,#F5D9DE)}
			.xp-alloc .xp-sheet tr.xp-day td{background:#fdf4f5;border-top:2px solid #E8B4BE;border-bottom-color:#f5d9de}
			.xp-alloc .xp-day-in{padding:7px 12px;gap:10px}
			.xp-alloc .xp-day-in b{color:var(--er-brand-dark,#6E091B)}
			.xp-alloc .xp-sheet td.xp-sl,.xp-alloc .xp-sheet td.xp-dt{background:#fafafa;color:#334155;vertical-align:middle}
			.xp-alloc .xp-sheet td.xp-blank{background:repeating-linear-gradient(135deg,#fafafa 0 8px,#f4f4f5 8px 16px)}
			.xp-alloc .xp-sheet td.xp-blank .xp-muted{background:#fff;border:1px dashed #d4d4d8;border-radius:999px;padding:2px 10px;font-size:11.5px}
			.xp-alloc .xp-sheet td.xp-none{background:#fff;color:#64748b;font-size:13px;padding:36px}
			.xp-alloc .xp-ctag{border:1px solid #E8B4BE;padding:1px 4px 1px 8px;font-weight:600}
			.xp-alloc .xp-ln-act button{border-radius:6px;line-height:20px;padding:0 7px;box-shadow:0 1px 2px rgba(0,0,0,.06)}
			.xp-alloc .xp-ln-act .xp-dup:hover{color:var(--er-brand,#920C24);border-color:currentColor}
			.xp-alloc .xp-alert{border:1px solid transparent;border-radius:10px;padding:10px 14px}
			.xp-alloc .xp-alert.ok{border-color:#bbf7d0;color:#15803d;font-weight:600}
			.xp-alloc .xp-alert.bad{border-color:#fecaca;color:#991b1b}
			.xp-ce-sheet tr.xp-ce-first>td{border-top:2px solid var(--gray-500,#9e9e9e)}
			.xp-ce-sheet td.xp-subj b{display:block;color:var(--er-brand-dark,#6E091B)}
			.xp-ce-sheet td.xp-ce-fac,.xp-ce-sheet td.xp-subj{background:var(--subtle-fg,#fafafa)}
			.xp-ce-sheet td.xp-ce-marks .xp-in{font-weight:700;text-align:center}
			.xp-ce-sheet .xp-ce-link{display:inline-block;margin:6px 0 2px;padding:2px 8px;border:1px dashed var(--er-brand-border,#E8B4BE);border-radius:6px;background:#fff;color:var(--er-brand,#920C24);font-size:11.5px;font-weight:600;cursor:pointer}
			.xp-ce-sheet td.xp-ce-fac .xp-ce-link{margin:0 8px 8px}
			.xp-ce-sheet .xp-ce-link:hover{background:var(--er-brand-softest,#FBEEF0);border-style:solid}
			.xp-ce-sheet .xp-ce-icon{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border:1px solid transparent;border-radius:6px;background:none;color:var(--text-muted);cursor:pointer}
			.xp-ce-sheet .xp-ce-icon:hover{color:#b91c1c;background:#fef2f2;border-color:#fecaca}
			.xp-ce-sheet td.xp-ce-act{text-align:center;vertical-align:middle;padding:4px}
			.xp-ce-sheet th.xp-ce-xh{background:var(--er-brand-softest,#FBEEF0)}
			.xp-ce-sheet th.xp-ce-xh>div{display:flex;align-items:center;gap:4px}
			.xp-ce-sheet .xp-ce-colname{flex:1;min-width:0;border:1px dashed var(--er-brand-border,#E8B4BE);border-radius:6px;background:#fff;padding:4px 6px;font:inherit;font-weight:700;text-align:center;color:var(--text-color)}
			.xp-ce-sheet .xp-ce-colname:focus{outline:none;border-style:solid;border-color:var(--er-brand,#920C24);box-shadow:0 0 0 2px var(--er-brand-soft,#F5D9DE)}
			.xp-ce-sheet .xp-ce-colname.xp-bad-in{border:1px solid #b91c1c;background:#fef2f2}
			.xp-unsched .xp-soft{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
			.xp-issues ul{margin:6px 0 0;padding-left:18px}.xp-issues li.bad{color:var(--text-on-red,#b0182b)}
			.xp-alert{border-radius:8px;padding:8px 12px}.xp-alert.bad{background:var(--bg-red,#fde6e8)}.xp-alert.ok{background:var(--bg-green,#e5f4ea)}
			.xp-kpis{display:flex;flex-wrap:wrap;gap:24px}.xp-kpis b{display:block;font-size:20px;font-family:var(--er-font)}.xp-kpis span{font-size:12px;color:var(--text-muted)}
			.xp-check{list-style:none;margin:0;padding:0}
			.xp-check li{display:grid;grid-template-columns:32px minmax(0,1fr) auto;gap:12px;align-items:center;padding:12px 0;border-bottom:1px solid var(--border-color)}
			.xp-check li:last-child{border-bottom:0}.xp-check p{margin:2px 0 0;color:var(--text-muted)}
			.xp-dot{width:28px;height:28px;border-radius:50%;display:grid;place-items:center;border:2px solid var(--border-color);font-weight:700}
			.xp-check li.done .xp-dot{background:var(--green-500,#1d6b3a);border-color:var(--green-500,#1d6b3a);color:#fff}
			.xp-actions{display:flex;gap:10px;align-items:center}.xp-link{cursor:pointer}
			.xp-empty{text-align:center;padding:60px 16px}
			@media (max-width:860px){.xp-steps{grid-template-columns:repeat(5,minmax(140px,1fr))}}
		</style>`);
	}
}
