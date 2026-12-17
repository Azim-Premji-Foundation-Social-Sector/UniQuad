// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/*****************************************************
 * Profile images in bulk: Action → Upload / Export <Student|Faculty> Profile Image
 * on the Student Master and Faculty lists (doctype_list_js in hooks.py).
 *   common.js  the buttons, labels per DocType, shared helpers and styles
 *   upload.js  photos named by ID → the records
 *   export.js  the records' photos → a ZIP in the File Manager
 * Server side: slcm/slcm/profile_images/
 *
 * List scripts run as plain scripts, once per DocType that loads them, so each
 * file keeps its names inside a function and shares only slcm.profile_images.
 *****************************************************/
(() => {
	frappe.provide("slcm.profile_images");
	const pim = slcm.profile_images;

	pim.API = "slcm.slcm.profile_images.";

	// Labels and file-name examples per DocType (fields: profiles.py)
	pim.PROFILES = {
		"Student Master": { noun: __("Student"), plural: __("students"), example: "A25001", slash_ids: true },
		Faculty: { noun: __("Faculty"), plural: __("faculty members"), example: "4324", slash_ids: false },
	};

	pim.add_buttons = (listview, group) => {
		const doctype = listview.doctype;
		const profile = { doctype, ...pim.PROFILES[doctype], id_label: __("{0} ID", [pim.PROFILES[doctype].noun]) };
		pim.inject_css();
		if (frappe.model.can_write(doctype)) {
			listview.page.add_inner_button(__("Upload {0} Profile Image", [profile.noun]), () => new pim.Upload(listview, profile), group);
		}
		listview.page.add_inner_button(__("Export {0} Profile Image", [profile.noun]), () => new pim.Export(listview, profile), group);
	};

	/** "faculty members" → "Faculty members", for the start of a sentence. */
	pim.sentence_case = (text) => text.charAt(0).toUpperCase() + text.slice(1);

	/** "1 Photo" or "3 Photos". */
	pim.photo_count = (n) => (n === 1 ? __("1 Photo") : __("{0} Photos", [n]));

	/** A large-dialog shell both steps use; the dialog stays open while `busy()` is true. */
	pim.make_dialog = (title, busy, on_nudge) => {
		const d = new frappe.ui.Dialog({ title, size: "large", fields: [{ fieldtype: "HTML", fieldname: "body" }] });
		d.$wrapper.addClass("pim-dialog");
		const hide = d.hide.bind(d);
		d.hide = (...args) => (busy() ? on_nudge() : hide(...args));
		d.$wrapper.on("hide.bs.modal", (e) => {
			if (busy()) {
				e.preventDefault();
				on_nudge();
			}
		});
		// Each click builds a new dialog; drop closed ones so they don't pile up in the page.
		d.$wrapper.on("hidden.bs.modal", () => d.$wrapper.remove());
		return d;
	};

	pim.set_secondary = (d, label, action) => {
		const $btn = d.get_secondary_btn();
		if (!label) return $btn.addClass("hide");
		d.set_secondary_action_label(label);
		d.set_secondary_action(action);
		$btn.removeClass("hide").prop("disabled", false);
	};

	pim.set_primary = (d, label, action) => {
		if (!label) return d.get_primary_btn().addClass("hide");
		d.set_primary_action(label, action);
		d.get_primary_btn().removeClass("hide").prop("disabled", false);
	};

	pim.stat_html = (n, label, tone) =>
		`<div class="pim-stat ${tone}"><div class="pim-stat-num">${n}</div><div class="pim-stat-label">${label}</div></div>`;

	pim.progress_html = (label, pct, note) => `
		<div class="pim-progress-head"><span>${label}</span>${pct == null ? "" : `<span class="pim-progress-pct">${pct}%</span>`}</div>
		<div class="pim-bar${pct == null ? " is-indeterminate" : ""}" role="progressbar" aria-valuemin="0" aria-valuemax="100"
			${pct == null ? "" : `aria-valuenow="${pct}"`} aria-label="${__("Progress")}"><div class="pim-bar-fill" style="width:${pct ?? 30}%"></div></div>
		${note ? `<div class="pim-muted">${note}</div>` : ""}`;

	/** The server's message for a failed request (Frappe's JSON error), as text. */
	pim.error_text = async (res) => {
		let data = null;
		try {
			data = await res.json();
		} catch (e) {
			return __("Server error ({0})", [res.status]);
		}
		let messages = [];
		try {
			messages = JSON.parse(data._server_messages || "[]").map((m) => JSON.parse(m).message);
		} catch (e) {
			messages = [];
		}
		// Frappe can repeat a message, e.g. "not found"
		const text = [...new Set(messages.map((m) => $("<div>").html(m).text()).filter(Boolean))].join(" ");
		if (text) return text;
		if (res.status === 413) return __("The file is too large");
		return data.exception || __("Server error ({0})", [res.status]);
	};

	pim.inject_css = () => {
		if (document.getElementById("pim-css")) return;
		$(`<style id="pim-css">
			.pim { display: flex; flex-direction: column; gap: 14px; }
			.pim-drop {
				display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 32px 16px;
				border: 1.5px dashed var(--border-color); border-radius: 12px; background: var(--subtle-fg, var(--control-bg));
				text-align: center; transition: border-color 0.15s, background 0.15s;
			}
			.pim-drop.is-over { border-color: var(--primary); background: var(--control-bg); }
			.pim-drop-icon { color: var(--text-muted); }
			.pim-drop-title { font-size: 15px; font-weight: 600; color: var(--text-color); }
			.pim-drop-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; }
			.pim-rules { margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.6; color: var(--text-muted); }
			.pim-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
			.pim-stats.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
			.pim-stat { padding: 10px 14px; border: 1px solid var(--border-color); border-radius: 10px; }
			.pim-stat-num { font-size: 22px; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; }
			.pim-stat-label { margin-top: 2px; font-size: 12px; color: var(--text-muted); }
			.pim-stat.ok .pim-stat-num { color: var(--green-600, #16a34a); }
			.pim-stat.warn .pim-stat-num { color: var(--orange-600, #d97706); }
			.pim-stat.bad .pim-stat-num { color: var(--red-600, #dc2626); }
			.pim-stat.muted .pim-stat-num { color: var(--text-muted); }
			.pim-note { font-size: 13px; line-height: 1.5; color: var(--text-muted); }
			.pim-callout {
				display: flex; gap: 10px; padding: 10px 14px; border-radius: 10px; font-size: 13px; line-height: 1.5;
				background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e);
			}
			.pim-facts { margin: 0; display: grid; grid-template-columns: max-content 1fr; gap: 6px 16px; font-size: 13px; }
			.pim-facts dt { color: var(--text-muted); font-weight: 400; }
			.pim-facts dd { margin: 0; color: var(--text-color); word-break: break-word; }
			.pim-table-wrap { max-height: 46vh; overflow: auto; border: 1px solid var(--border-color); border-radius: 10px; }
			.pim-table { width: 100%; border-collapse: collapse; font-size: 13px; }
			.pim-table th {
				position: sticky; top: 0; z-index: 1; padding: 8px 12px; text-align: left; background: var(--subtle-fg, var(--control-bg));
				font-size: 11.5px; font-weight: 600; text-transform: uppercase; color: var(--text-muted);
			}
			.pim-table td { padding: 8px 12px; border-top: 1px solid var(--border-color); vertical-align: middle; }
			.pim-thumb { width: 56px; }
			.pim-thumb img, .pim-thumb-empty {
				display: block; width: 36px; height: 44px; border-radius: 6px; object-fit: cover; background: var(--control-bg);
			}
			.pim-file { word-break: break-all; }
			.pim-muted { font-size: 12px; color: var(--text-muted); }
			.pim-badge {
				display: inline-flex; align-items: center; gap: 6px; padding: 2px 9px; border-radius: 999px;
				font-size: 11.5px; font-weight: 600; white-space: nowrap; background: var(--control-bg); color: var(--text-muted);
			}
			.pim-badge.ok, .pim-result.ok { background: var(--green-highlight-color, #e6f4ea); color: var(--green-700, #166534); }
			.pim-badge.warn, .pim-result.warn { background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e); }
			.pim-badge.bad, .pim-result.bad { background: var(--red-highlight-color, #fdecea); color: var(--red-600, #b02a37); }
			.pim-badge.info { background: var(--blue-highlight-color, #e0ecff); color: var(--blue-700, #1d4ed8); }
			.pim-spinner {
				width: 10px; height: 10px; border-radius: 50%; border: 2px solid currentColor; border-top-color: transparent;
				animation: pim-spin 0.8s linear infinite;
			}
			@keyframes pim-spin { to { transform: rotate(360deg); } }
			.pim-progress { display: flex; flex-direction: column; gap: 6px; }
			.pim-progress-head { display: flex; justify-content: space-between; font-size: 13px; font-weight: 600; }
			.pim-progress-pct { font-variant-numeric: tabular-nums; }
			.pim-bar { position: relative; height: 6px; border-radius: 6px; background: var(--control-bg); overflow: hidden; }
			.pim-bar-fill { height: 100%; background: var(--primary); transition: width 0.3s ease; }
			.pim-bar.is-indeterminate .pim-bar-fill { position: absolute; animation: pim-slide 1.2s ease-in-out infinite; }
			@keyframes pim-slide { from { left: -30%; } to { left: 100%; } }
			.pim-progress-failed { font-size: 12px; font-weight: 600; color: var(--red-600, #dc2626); }
			.pim-alert { color: var(--orange-600, #d97706); font-weight: 600; }
			.pim-result { padding: 10px 14px; border-radius: 8px; font-size: 13px; font-weight: 500; line-height: 1.5; }
			.pim-failures { margin: 0; padding-left: 18px; max-height: 30vh; overflow: auto; font-size: 12.5px; line-height: 1.6; }
			@media (max-width: 640px) {
				.pim-stats, .pim-stats.two { grid-template-columns: 1fr; }
				.pim-thumb { width: 44px; }
				.pim-facts { grid-template-columns: 1fr; gap: 2px; }
				.pim-facts dd { margin-bottom: 6px; }
			}
			@media (prefers-reduced-motion: reduce) {
				.pim-spinner, .pim-bar.is-indeterminate .pim-bar-fill { animation-duration: 2.4s; }
				.pim-bar-fill { transition: none; }
			}
		</style>`).appendTo("head");
	};
})();
