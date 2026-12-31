// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/*****************************************************
 * Action → Export <Student|Faculty> Profile Image (see common.js)
 *   1. Summary  what the export holds: the ticked rows, else every record
 *               matching the list's filters
 *   2. Export   a background job builds the ZIP (images named by ID) and saves
 *               it in File Manager › <Student|Faculty> Profile Images; progress
 *               comes by realtime. The window can be closed: a notification
 *               says when the ZIP is ready.
 * Server side: slcm/slcm/profile_images/export.py
 *****************************************************/
(() => {
	const pim = slcm.profile_images;
	const API = pim.API + "export.";
	const EVENT = "profile_image_export";

	pim.Export = class {
		constructor(listview, profile) {
			this.p = profile;
			this.names = listview.get_checked_items(true);
			this.filters = listview.get_filters_for_args();
			this.d = pim.make_dialog(__("Export {0} Profile Images", [profile.noun]), () => false, () => {});
			this.d.onhide = () => this.stop_listening();
			this.$body = this.d.fields_dict.body.$wrapper;
			this.d.show();
			this.load_summary();
		}

		get args() {
			return this.names.length
				? { doctype: this.p.doctype, names: JSON.stringify(this.names) }
				: { doctype: this.p.doctype, filters: JSON.stringify(this.filters) };
		}

		/* ---------------- 1. summary ---------------- */

		async load_summary() {
			this.show_status(pim.progress_html(__("Counting profile images..."), null, null));
			pim.set_primary(this.d, null);
			pim.set_secondary(this.d, null);
			try {
				const r = await frappe.call({ method: API + "export_summary", type: "GET", args: this.args });
				this.show_summary(r.message);
			} catch (e) {
				this.show_status(`<div class="pim-result bad">${__("The profile images could not be counted. Please try again.")}</div>`);
				pim.set_primary(this.d, __("Try Again"), () => this.load_summary());
			}
		}

		show_summary(s) {
			const missing = s.total - s.with_photo;
			this.$body.html(`<div class="pim">
				<div class="pim-stats two">
					${pim.stat_html(s.with_photo, __("Photos to export"), s.with_photo ? "ok" : "muted")}
					${pim.stat_html(missing, __("No profile image"), "muted")}
				</div>
				${s.with_photo ? this.facts_html(s) : `<div class="pim-note">${this.empty_text(s)}</div>`}
				${this.callouts_html(s)}
			</div>`);
			pim.set_primary(this.d, s.with_photo && __("Export {0}", [pim.photo_count(s.with_photo)]), () => this.start());
			pim.set_secondary(this.d, __("Cancel"), () => this.d.hide());
		}

		facts_html(s) {
			const scope = this.names.length
				? __("{0} selected {1}", [this.names.length, this.p.plural])
				: __("All {0} {1} that match the list's filters", [s.total, this.p.plural]);
			const zip = `${this.p.noun} Profile Images ${frappe.datetime.now_datetime().slice(0, 16).replace(":", "-")}.zip`;
			return `<dl class="pim-facts">
				<dt>${__("Records")}</dt><dd>${scope}</dd>
				<dt>${__("Image names")}</dt><dd>${__("{0}, for example {1}", [this.p.id_label, `<b>${this.p.example}.jpg</b>`])}</dd>
				<dt>${__("Saved as")}</dt><dd>${frappe.utils.escape_html(zip)}</dd>
				<dt>${__("Saved in")}</dt><dd>${__("File Manager › {0}", [`${this.p.noun} Profile Images`])}</dd>
			</dl>`;
		}

		empty_text(s) {
			if (!s.total) return __("No {0} match the list's filters.", [this.p.plural]);
			return __("None of these {0} have a profile image.", [this.p.plural]);
		}

		callouts_html(s) {
			const notes = [];
			if (s.drive) {
				notes.push(__("{0} photos are Google Drive links. They export only if the file is shared with \"Anyone with the link\"; the rest are listed in export-report.csv in the ZIP.", [s.drive]));
			}
			if (s.without_id) {
				notes.push(__("{0} {1} have no {2} and are left out.", [s.without_id, this.p.plural, this.p.id_label]));
			}
			return notes.map((n) => `<div class="pim-callout" role="note">${n}</div>`).join("");
		}

		/* ---------------- 2. export ---------------- */

		async start() {
			this.export_id = frappe.utils.get_random(12);
			this.listen();
			this.show_status(pim.progress_html(__("Starting the export..."), null, this.keep_note()));
			pim.set_primary(this.d, null);
			pim.set_secondary(this.d, __("Close"), () => this.d.hide());
			try {
				await frappe.call({ method: API + "start_export", type: "POST", args: { ...this.args, export_id: this.export_id } });
			} catch (e) {
				this.stop_listening();
				this.show_failed(__("The export could not be started. Please try again."));
			}
		}

		listen() {
			this.stop_listening();
			this.handler = (data) => data?.export_id === this.export_id && this.on_event(data);
			frappe.realtime.on(EVENT, this.handler);
		}

		stop_listening() {
			if (this.handler) frappe.realtime.off(EVENT, this.handler);
			this.handler = null;
		}

		on_event(data) {
			if (data.stage === "progress") {
				const pct = data.total ? Math.round((data.done / data.total) * 100) : 0;
				this.show_status(pim.progress_html(__("Exporting photo {0} of {1}...", [data.done, data.total]), pct, this.keep_note()));
			} else if (data.stage === "done") {
				this.stop_listening();
				this.show_done(data);
			} else if (data.stage === "failed") {
				this.stop_listening();
				this.show_failed(data.message);
			}
		}

		show_done(data) {
			const failures = (data.failures || [])
				.map((f) => `<li><b>${frappe.utils.escape_html(f.id)}</b>: ${frappe.utils.escape_html(f.error)}</li>`).join("");
			const more = data.failed > (data.failures || []).length
				? `<div class="pim-muted">${__("The full list is in export-report.csv in the ZIP.")}</div>` : "";
			this.$body.html(`<div class="pim">
				<div class="pim-result ${data.failed ? (data.exported ? "warn" : "bad") : "ok"}" role="status">${frappe.utils.escape_html(data.message)}</div>
				${failures ? `<div><div class="pim-note">${__("Not exported")}</div><ul class="pim-failures">${failures}</ul>${more}</div>` : ""}
			</div>`);
			pim.set_primary(this.d, data.exported && __("Download ZIP"), () => this.download(data));
			pim.set_secondary(this.d, __("Open Folder"), () => {
				this.d.hide();
				frappe.set_route("List", "File", "Home", `${this.p.noun} Profile Images`);
			});
			frappe.show_alert({ message: data.message, indicator: data.failed ? "orange" : "green" }, 8);
		}

		show_failed(message) {
			this.show_status(`<div class="pim-result bad" role="alert">${frappe.utils.escape_html(message)}</div>`);
			pim.set_primary(this.d, __("Try Again"), () => this.start());
			pim.set_secondary(this.d, __("Close"), () => this.d.hide());
		}

		/* ---------------- helpers ---------------- */

		/** Save the ZIP and stay on this page. Frappe serves a ZIP without an attachment
		 *  header, so opening its URL shows a blank tab; a `download` link saves it instead. */
		download(data) {
			const link = document.createElement("a");
			link.href = encodeURI(data.file_url);
			link.download = data.file_name;
			document.body.appendChild(link);
			link.click();
			link.remove();
		}

		show_status(html) {
			this.$body.html(`<div class="pim"><div class="pim-progress" role="status" aria-live="polite">${html}</div></div>`);
		}

		keep_note() {
			return __("The export runs on the server. You can close this window; a notification tells you when the ZIP is ready.");
		}
	};
})();
