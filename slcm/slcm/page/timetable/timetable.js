// Time Table page: desk shell around a Vue 3 + frappe-ui app
// (frontend/src/timetable), built by Vite into /assets/slcm/frontend/.
//
// The session actions (Edit, Swap, Cancel, Delete) open the desk dialogs of
// class_time_table.js, and the Create buttons the frappe-ui dialogs loaded by
// bulk_time_table_dialog.js (Time Table Creation, Combine Class), so the rules
// stay in one place. The app reaches them through `deskActions` (below).
//
// The frappe-ui stylesheet is only enabled while this page is shown, so its
// Tailwind classes never restyle other desk pages.

(() => {
	const TIMETABLE_API = "slcm.slcm.page.timetable.timetable";
	const DESK_SCRIPTS = [
		"/assets/slcm/js/slot_schedule_editor.js",
		"/assets/slcm/js/slot_venue_availability.js",
		"/assets/slcm/js/timetable_week_preview.js",
		"/assets/slcm/js/class_student_picker.js",
		"/assets/slcm/js/class_time_table.js",
		"/assets/slcm/js/bulk_time_table_dialog.js",
	];

	frappe.pages["timetable"].on_page_load = function (wrapper) {
		const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Time Table"), single_column: true });

		// The Vue app draws its own header (title, Academic Year, Term, actions).
		$(wrapper).find(".page-head").addClass("hide");
		const $root = $('<div class="slcm-fui slcm-timetable"></div>').appendTo(page.main);
		$root.html(`<div class="text-muted" style="padding:48px;text-align:center">${__("Loading Time Table…")}</div>`);
		wrapper.slcm_timetable = { styles: [], app: null };

		Promise.all([
			frappe.call({ method: `${TIMETABLE_API}.get_bootstrap`, type: "GET" }),
			new Promise((resolve) => frappe.require(DESK_SCRIPTS, resolve)),
		])
			.then(async ([r]) => {
				const boot = r.message;
				wrapper.slcm_timetable.styles = boot.assets.css.map(add_stylesheet);
				const module = await import(boot.assets.js);
				$root.empty();
				wrapper.slcm_timetable.app = module.mount($root.get(0), { api: TIMETABLE_API, boot, actions: deskActions });
				show_created(wrapper);
			})
			.catch((e) => {
				console.error(e);
				$root.html(`<div class="text-muted" style="padding:48px;text-align:center">${__("Could not load the Time Table.")}</div>`);
			});
	};

	frappe.pages["timetable"].on_page_show = function (wrapper) {
		toggle_styles(wrapper, true);
		show_created(wrapper);
		// "Open in Time Table" from a dialog opened on this page (desk.js)
		if (!wrapper.slcm_created_bound) {
			wrapper.slcm_created_bound = true;
			document.addEventListener("slcm-timetable-show-created", () => show_created(wrapper));
		}
		// Frappe has no on_page_hide for desk pages: turn the styles off whenever
		// another page is on screen (see admission_dashboard.js).
		if (!wrapper.slcm_page_change_bound) {
			wrapper.slcm_page_change_bound = true;
			$(document).on("page-change.slcm_timetable", () => toggle_styles(wrapper, frappe.container?.page === wrapper));
		}
	};

	/** The desk dialogs the app opens. Each calls `done` once something changed. */
	const deskActions = {
		createTimeTable(done) {
			slcm.classes.open_schedule_dialog("time_table", { on_done: done });
		},
		createCombinedClass(done) {
			slcm.classes.open_schedule_dialog("combine_class", { on_done: done });
		},
		edit(session, done) {
			slcm.class_time_table.edit_session(session.name, session.class_name, done);
		},
		swap(session, done) {
			slcm.class_time_table.swap_session(slot(session), done);
		},
		cancel(session, done) {
			slcm.class_time_table.cancel_session(slot(session), done);
		},
		remove(session, done) {
			slcm.class_time_table.delete_session(session.name, done);
		},
		openRecord(session) {
			frappe.set_route("Form", "Time Table", session.name);
		},
	};

	/** After Time Table Creation or Combine Class, show only the sessions just
	 * created: frappe.route_options.created_sessions (schedule_dialogs/desk.js). */
	function show_created(wrapper) {
		const created = frappe.route_options?.created_sessions;
		const app = wrapper.slcm_timetable?.app;
		if (!created || !app) return; // the app shows it once mounted
		frappe.route_options = null;
		app.showCreated(created);
	}

	function slot(session) {
		return {
			name: session.name,
			title: session.title,
			date_fmt: frappe.datetime.str_to_user(session.date),
			from_time: `${session.from_time}:00`,
			to_time: `${session.to_time}:00`,
			venue: session.venue,
		};
	}

	function toggle_styles(wrapper, enabled) {
		(wrapper.slcm_timetable?.styles || []).forEach((link) => (link.disabled = !enabled));
		// Overlays (menus, popovers) live in a portal on <body>; hide it with the page.
		document.querySelectorAll(".slcm-fui-portal").forEach((el) => (el.style.display = enabled ? "" : "none"));
	}

	function add_stylesheet(href) {
		let link = document.querySelector(`link[data-slcm-href="${href}"]`);
		if (!link) {
			link = document.createElement("link");
			link.rel = "stylesheet";
			link.href = href;
			link.dataset.slcmHref = href;
			document.head.appendChild(link);
		}
		link.disabled = false;
		return link;
	}
})();
