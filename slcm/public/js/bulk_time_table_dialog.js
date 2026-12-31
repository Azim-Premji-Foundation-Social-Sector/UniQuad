// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

// Time Table Creation and Combine Class, opened from the Classes list
// (Action menu) and the Time Table page. Both dialogs are a frappe-ui app
// (frontend/src/schedule_dialogs), built by Vite into /assets/slcm/frontend/;
// this file loads it on first use and opens the dialog.
frappe.provide("slcm.classes");

(() => {
	const ASSETS_METHOD = "slcm.slcm.doctype.time_table.bulk_schedule.get_dialog_assets";
	let module_promise = null;

	/** Open a dialog: kind "time_table" or "combine_class". on_done(result)
	 * runs once sessions are created. */
	slcm.classes.open_schedule_dialog = async (kind, { class_names = [], on_done = null } = {}) => {
		let module;
		let sheets;
		try {
			({ module, sheets } = await load());
		} catch (e) {
			module_promise = null; // let the next click retry
			console.error(e);
			frappe.msgprint({
				title: __("Could Not Open"),
				message: e?.not_built
					? __("The scheduling dialogs are not built. Run <code>bench build --app slcm</code>.")
					: __("Could not load the scheduling dialog. Reload the page and try again."),
				indicator: "red",
			});
			return;
		}
		const restore = enable(sheets);
		module.open(kind, {
			classNames: class_names,
			onDone: (result) => on_done?.(result),
			onClosed: restore,
		});
	};

	/** Kept for callers of the old desk dialog: new BulkTimeTableDialog(names, done).show() */
	slcm.classes.BulkTimeTableDialog = class BulkTimeTableDialog {
		constructor(class_names, on_created = null) {
			this.class_names = class_names || [];
			this.on_created = on_created;
		}

		show() {
			slcm.classes.open_schedule_dialog("time_table", { class_names: this.class_names, on_done: this.on_created });
		}
	};

	/** listview: refreshed once a combined class is created (anything with refresh()). */
	slcm.classes.open_combine_class = (class_names, listview) => {
		slcm.classes.open_schedule_dialog("combine_class", {
			class_names: class_names || [],
			on_done: () => listview?.refresh?.(),
		});
	};

	function load() {
		module_promise ||= frappe
			.call({ method: ASSETS_METHOD, type: "GET" })
			.then(async (r) => {
				const assets = r.message;
				if (!assets) throw Object.assign(new Error("schedule_dialogs is not built"), { not_built: true });
				return { module: await import(assets.js), sheets: assets.css };
			});
		return module_promise;
	}

	/** Turn the app's stylesheets on; returns the function that puts them back
	 * as they were. They are shared with the Time Table page, which turns its
	 * sheets off on other pages, so a sheet it uses is never turned off here. */
	function enable(hrefs) {
		const before = hrefs.map((href) => {
			let link = document.querySelector(`link[data-slcm-href="${href}"]`);
			const existed = Boolean(link);
			if (!link) {
				link = document.createElement("link");
				link.rel = "stylesheet";
				link.href = href;
				link.dataset.slcmHref = href;
				document.head.appendChild(link);
			}
			const was_disabled = existed ? link.disabled : true;
			link.disabled = false;
			return { link, was_disabled };
		});
		return () => {
			const on_timetable = frappe.get_route?.()[0] === "timetable";
			before.forEach(({ link, was_disabled }) => {
				if (was_disabled && !on_timetable) link.disabled = true;
			});
		};
	}
})();
