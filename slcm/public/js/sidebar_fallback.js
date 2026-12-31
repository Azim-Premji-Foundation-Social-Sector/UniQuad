// Frappe v16 shows an empty sidebar after a refresh when a DocType is linked from
// several sidebars and none of them is its module's main workspace (e.g. Student RFID
// Card is in both "IT Team" and "Attendance"). When Frappe picks nothing, fall back to
// the sidebar last used (if it lists this route), else the first sidebar that does.
(function () {
	const Sidebar = frappe.ui && frappe.ui.Sidebar;
	if (!Sidebar || Sidebar.prototype._slcm_sidebar_fallback) return;
	Sidebar.prototype._slcm_sidebar_fallback = true;

	const KEY = "slcm_last_sidebar";
	const read_last = () => {
		try { return localStorage.getItem(KEY); } catch (e) { return null; }
	};

	const setup = Sidebar.prototype.setup;
	Sidebar.prototype.setup = function () {
		const result = setup.apply(this, arguments);
		if (this.sidebar_title) {
			try { localStorage.setItem(KEY, this.sidebar_title); } catch (e) { /* storage blocked */ }
		}
		return result;
	};

	// sidebars that link the List / Form / Report in the current route, same app first
	function candidates(sidebar, router) {
		const route = frappe.get_route() || [];
		if (route.length < 2 || route[0] === "Workspaces") return [];
		const items = frappe.boot.workspace_sidebar_item || {};
		const all = [...new Set(sidebar.get_workspace_sidebars(route[1]))].filter((s) => items[(s || "").toLowerCase()]);
		const module = router && router.meta && router.meta.module;
		const app = module && (frappe.boot.module_app || {})[module.toLowerCase()];
		const same_app = app ? all.filter((s) => items[s.toLowerCase()].app === app) : [];
		return same_app.length ? same_app : all;
	}

	const set_workspace_sidebar = Sidebar.prototype.set_workspace_sidebar;
	Sidebar.prototype.set_workspace_sidebar = function (router) {
		const before = this.sidebar_title;
		const result = set_workspace_sidebar.apply(this, arguments);
		try {
			if (this.sidebar_title !== before) return result; // Frappe chose a sidebar itself
			const options = candidates(this, router);
			if (!options.length || options.includes(this.sidebar_title)) return result;
			const last = read_last();
			this.setup(options.includes(last) ? last : options[0]);
			this.set_active_workspace_item();
		} catch (e) {
			console.log(e);
		}
		return result;
	};

	// ---- SLCM system pages (Frappe v16.61+) ----
	// A system page (Course Results, Term Results, Fee Reminder Tool, ...) opens in no shell, so
	// the desk keeps the sidebar on screen. On a reload, a shared link or a search jump from
	// another app there is none of ours, and it fell back to the site's home shell (ERPNext
	// Accounts), with ERPNext's dock. For a system page of this app, keep it in this app: the page's
	// own area (PAGE_AREA), else the SLCM sidebar last used, else the first area. Moving between
	// SLCM pages is untouched: the sidebar on screen is already ours.
	if (!Sidebar.prototype.shell_for_current_route) return;

	const LAST_SHELL_KEY = "slcm_last_shell";
	const APP = "slcm";
	// The area each page belongs to; pages not listed (wiki, module flow, programme dashboard)
	// go back to the SLCM sidebar last used.
	const PAGE_AREA = {
		"examination-result": "Examinations",
		"term-result": "Examinations",
		"publish-result": "Examinations",
		"result-settings": "Examinations",
		"exam-barcode-sheet": "Examinations",
		"transcript-management-page": "Examinations",
		"transcript-template-page": "Examinations",
		"fee-reminder-tool": "Fees Management",
		"applicant-results": "Admission",
	};

	const is_ours = (sidebar, shell) => !!shell && sidebar.app_for_sidebar(shell) === APP;

	const select_shell = Sidebar.prototype.setup;
	Sidebar.prototype.setup = function () {
		const result = select_shell.apply(this, arguments);
		try {
			if (is_ours(this, this.current_module)) localStorage.setItem(LAST_SHELL_KEY, this.current_module);
		} catch (e) { /* storage blocked */ }
		return result;
	};

	const shell_for_current_route = Sidebar.prototype.shell_for_current_route;
	Sidebar.prototype.shell_for_current_route = function (route) {
		const shell = shell_for_current_route.apply(this, arguments);
		try {
			const info = route && route.length && frappe.router.page_info_for(route);
			if (!info || !info.system_page || !info.module) return shell;
			if ((frappe.boot.module_app || {})[info.module.toLowerCase()] !== APP) return shell;
			if (is_ours(this, shell)) return shell;
			let last = null;
			try { last = localStorage.getItem(LAST_SHELL_KEY); } catch (e) { /* storage blocked */ }
			const heirs = ((frappe.boot.code_only_module_heirs || {}).SLCM || []);
			const options = [PAGE_AREA[route[0]], last, info.module, ...heirs];
			return options.find((s) => is_ours(this, s)) || shell;
		} catch (e) {
			console.log(e);
			return shell;
		}
	};
})();
