// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/*****************************************************
 * Action → Upload <Student|Faculty> Profile Image (see common.js)
 *   1. Choose  photos (files or a folder) named by ID: A25001.jpg
 *   2. Review  the record each photo is for; records that already have a
 *              photo are replaced only after one confirmation
 *   3. Upload  one request per photo through Frappe's upload_file, a few at a
 *              time, with a result per photo; failed ones can be retried
 * Server side: slcm/slcm/profile_images/upload.py
 *****************************************************/
(() => {
	const pim = slcm.profile_images;
	const API = pim.API + "upload.";
	const EXTENSIONS = ["jpg", "jpeg", "png", "webp"];
	const PARALLEL = 3;
	// Files a folder brings along that are not photos and need no mention
	const IGNORED = /^(\.|thumbs\.db$|desktop\.ini$)/i;

	const STATUS = {
		new: { label: __("New photo"), tone: "ok" },
		replace: { label: __("Has a photo"), tone: "warn" },
		not_found: { label: __("No match for this ID"), tone: "bad" },
		ambiguous: { label: __("Several records have this ID"), tone: "bad" },
		skipped: { label: __("Skipped"), tone: "muted" },
		queued: { label: __("Waiting"), tone: "muted" },
		uploading: { label: __("Uploading..."), tone: "info" },
		done: { label: __("Uploaded"), tone: "ok" },
		failed: { label: __("Failed"), tone: "bad" },
		kept: { label: __("Kept existing photo"), tone: "muted" },
	};

	pim.Upload = class {
		constructor(listview, profile) {
			this.listview = listview;
			this.p = profile;
			this.rows = [];
			this.busy = false;
			this.uploaded = 0;
			this.max_size = null;
			this.d = pim.make_dialog(__("Upload {0} Profile Images", [profile.noun]), () => this.busy, () => this.nudge());
			this.d.onhide = () => this.cleanup();
			this.$body = this.d.fields_dict.body.$wrapper;
			this.show_choose();
			this.d.show();
			frappe.call("frappe.core.api.file.get_max_file_size").then((r) => {
				this.max_size = Number(r.message) || null;
				this.render_rules();
			});
		}

		/* ---------------- 1. choose ---------------- */

		show_choose() {
			this.revoke_previews();
			this.rows = [];
			this.$body.html(`<div class="pim">
				<div class="pim-drop">
					<svg class="pim-drop-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor"
						stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
						<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>
					</svg>
					<div class="pim-drop-title">${__("Drop {0} photos here", [this.p.noun.toLowerCase()])}</div>
					<div class="pim-drop-actions">
						<button type="button" class="btn btn-primary btn-sm pim-pick-files">${__("Choose Photos")}</button>
						<button type="button" class="btn btn-default btn-sm pim-pick-folder">${__("Choose Folder")}</button>
					</div>
					<input type="file" class="pim-input-files" multiple accept="${EXTENSIONS.map((e) => "." + e).join(",")}" hidden>
					<input type="file" class="pim-input-folder" webkitdirectory hidden>
				</div>
				<ul class="pim-rules"></ul>
			</div>`);
			this.render_rules();
			this.bind_choose();
			pim.set_primary(this.d, null);
			pim.set_secondary(this.d, null);
		}

		render_rules() {
			const size = this.max_size ? frappe.form.formatters.FileSize(this.max_size) : "";
			const slash = this.p.slash_ids
				? " " + __("For an ID with \"/\", use \"-\": {0} is {1}.", ["<b>LLB-2543-2019.jpg</b>", "LLB/2543/2019"])
				: "";
			this.$body.find(".pim-rules").html(`
				<li>${__("Name each photo with the {0}, for example {1}.", [this.p.id_label, `<b>${this.p.example}.jpg</b>`])}${slash}</li>
				<li>${size ? __("JPG, PNG or WebP, up to {0} each.", [size]) : __("JPG, PNG or WebP.")}
					${__("Large photos are scaled down. Photos are saved as private files.")}</li>
				<li>${__("Nothing is saved until you review the matches and choose Upload.")}</li>`);
		}

		bind_choose() {
			const $b = this.$body;
			$b.find(".pim-pick-files").on("click", () => $b.find(".pim-input-files").trigger("click"));
			$b.find(".pim-pick-folder").on("click", () => $b.find(".pim-input-folder").trigger("click"));
			$b.find(".pim-input-files, .pim-input-folder").on("change", (e) => this.prepare([...e.target.files]));
			const $drop = $b.find(".pim-drop");
			$drop.on("dragover dragenter", (e) => {
				e.preventDefault();
				$drop.addClass("is-over");
			});
			$drop.on("dragleave drop", () => $drop.removeClass("is-over"));
			$drop.on("drop", (e) => {
				e.preventDefault();
				this.prepare([...(e.originalEvent.dataTransfer?.files || [])]);
			});
		}

		/** Checks that need no server (type, size, one photo per ID), then the
		 * server matches the rest to records. */
		async prepare(files) {
			this.seen_ids = new Set();
			const rows = files.filter((f) => !IGNORED.test(f.name)).map((file) => this.local_row(file));
			if (!rows.length) {
				frappe.msgprint({ title: __("No Photos"), message: __("No files were chosen."), indicator: "orange" });
				return;
			}
			const to_match = rows.filter((r) => !r.status);
			const matches = to_match.length ? await this.match(to_match.map((r) => r.file.name)) : [];
			if (matches === null) return;
			const by_name = Object.fromEntries(matches.map((m) => [m.file_name, m]));
			to_match.forEach((r) => Object.assign(r, by_name[r.file.name]));
			this.rows = rows;
			this.show_review();
		}

		local_row(file) {
			const ext = (file.name.split(".").pop() || "").toLowerCase();
			const id = file.name.replace(/\.[^.]+$/, "").trim().toUpperCase();
			const row = { file, record_id: id };
			if (!EXTENSIONS.includes(ext)) return { ...row, status: "skipped", note: __("Not a JPG, PNG or WebP image") };
			if (this.max_size && file.size > this.max_size) {
				return { ...row, status: "skipped", note: __("Larger than {0}", [frappe.form.formatters.FileSize(this.max_size)]) };
			}
			if (this.seen_ids.has(id)) return { ...row, status: "skipped", note: __("Another photo has the same {0}", [this.p.id_label]) };
			this.seen_ids.add(id);
			return { ...row, preview: URL.createObjectURL(file) };
		}

		match(file_names) {
			return slcm.dialog.run_busy(this.d, __("Matching photos to {0}...", [this.p.plural]), () => frappe.call({
				method: API + "match_photos",
				type: "GET",
				args: { doctype: this.p.doctype, file_names: JSON.stringify(file_names) },
			}), { note: false });
		}

		/* ---------------- 2. review ---------------- */

		show_review() {
			const counts = this.count();
			const uploadable = counts.new + counts.replace;
			this.$body.html(`<div class="pim">
				<div>${this.summary_html(counts)}</div>
				<div class="pim-progress hide" role="status" aria-live="polite"></div>
				${this.table_html()}
			</div>`);
			pim.set_primary(this.d, uploadable && __("Upload {0}", [pim.photo_count(uploadable)]), () => this.confirm_upload());
			pim.set_secondary(this.d, __("Choose Other Photos"), () => this.show_choose());
		}

		count() {
			const c = { new: 0, replace: 0, problem: 0 };
			this.rows.forEach((r) => {
				if (r.status === "new" || r.status === "replace") c[r.status]++;
				else c.problem++;
			});
			return c;
		}

		summary_html(c) {
			const note = c.new + c.replace
				? (c.replace ? __("{0} who already have a photo are replaced only if you confirm.", [pim.sentence_case(this.p.plural)]) : "")
				: __("None of these photos can be uploaded. Check the file names against the {0}s.", [this.p.id_label]);
			return `<div class="pim-stats">
					${pim.stat_html(c.new, __("New photos"), "ok")}
					${pim.stat_html(c.replace, __("Already have a photo"), "warn")}
					${pim.stat_html(c.problem, __("Won't be uploaded"), c.problem ? "bad" : "muted")}
				</div>
				${note ? `<div class="pim-note" style="margin-top:8px">${note}</div>` : ""}`;
		}

		/** Problems first (they need attention), then replacements, then new photos. */
		table_html() {
			const order = { not_found: 0, ambiguous: 0, skipped: 0, replace: 1, new: 2 };
			this.rows.sort((a, b) => (order[a.status] ?? 3) - (order[b.status] ?? 3) || a.file.name.localeCompare(b.file.name));
			return `<div class="pim-table-wrap"><table class="pim-table">
				<caption class="sr-only">${__("Photos and the {0} they are for", [this.p.plural])}</caption>
				<thead><tr><th scope="col">${__("Photo")}</th><th scope="col">${__("File")}</th>
					<th scope="col">${this.p.noun}</th><th scope="col">${__("Status")}</th></tr></thead>
				<tbody>${this.rows.map((r, i) => this.row_html(r, i)).join("")}</tbody>
			</table></div>`;
		}

		row_html(r, i) {
			const esc = frappe.utils.escape_html;
			const thumb = r.preview ? `<img src="${r.preview}" alt="" loading="lazy">` : `<span class="pim-thumb-empty"></span>`;
			const record = r.record
				? `<a href="${frappe.utils.get_form_link(this.p.doctype, r.record)}" target="_blank" rel="noopener">${esc(r.record_name || r.record)}</a>
					<div class="pim-muted">${esc(r.record_id)}</div>`
				: `<span class="pim-muted">${esc(r.record_id)}</span>`;
			return `<tr data-row="${i}">
				<td class="pim-thumb">${thumb}</td>
				<td class="pim-file">${esc(r.file.name)}</td>
				<td>${record}</td>
				<td class="pim-status">${this.status_html(r)}</td>
			</tr>`;
		}

		status_html(r) {
			const s = STATUS[r.status] || STATUS.skipped;
			const spinner = r.status === "uploading" ? `<span class="pim-spinner" aria-hidden="true"></span>` : "";
			return `<span class="pim-badge ${s.tone}">${spinner}${s.label}</span>
				${r.note ? `<div class="pim-muted">${frappe.utils.escape_html(r.note)}</div>` : ""}`;
		}

		update_row(r) {
			this.$body.find(`tr[data-row="${this.rows.indexOf(r)}"] .pim-status`).html(this.status_html(r));
		}

		/** One confirmation for every record that already has a photo. */
		confirm_upload() {
			const { new: fresh, replace } = this.count();
			if (!replace) return this.upload(this.rows.filter((r) => r.status === "new"));
			const d = new frappe.ui.Dialog({
				title: __("Replace Existing Photos?"),
				fields: [{ fieldtype: "HTML", options: `<p>${__("{0} of these {1} already have a photo. Replace their photos with the new ones?", [replace, this.p.plural])}</p>
					<p class="text-muted small">${fresh
						? __("Keep Existing Photos uploads only the {0} for the others.", [pim.photo_count(fresh).toLowerCase()])
						: __("Keep Existing Photos leaves every photo as it is.")}</p>` }],
				primary_action_label: __("Replace Photos"),
				primary_action: () => {
					d.hide();
					this.upload(this.rows.filter((r) => r.status === "new" || r.status === "replace"));
				},
				secondary_action_label: __("Keep Existing Photos"),
				secondary_action: () => {
					d.hide();
					this.rows.filter((r) => r.status === "replace").forEach((r) => {
						r.status = "kept";
						this.update_row(r);
					});
					if (fresh) this.upload(this.rows.filter((r) => r.status === "new"));
					else this.show_result([]);
				},
			});
			d.show();
		}

		/* ---------------- 3. upload ---------------- */

		async upload(rows) {
			this.set_busy(true);
			rows.forEach((r) => {
				Object.assign(r, { status: "queued", note: "" });
				this.update_row(r);
			});
			let done = 0;
			const progress = () => this.render_progress(done, rows.length);
			progress();
			const queue = [...rows];
			const worker = async () => {
				for (let r = queue.shift(); r; r = queue.shift()) {
					r.status = "uploading";
					this.update_row(r);
					const error = await this.send(r);
					Object.assign(r, error ? { status: "failed", note: error } : { status: "done", note: "" });
					if (!error) this.uploaded++;
					this.update_row(r);
					done++;
					progress();
				}
			};
			await Promise.all(Array.from({ length: Math.min(PARALLEL, rows.length) }, worker));
			this.set_busy(false);
			this.show_result(rows);
		}

		/** Upload one photo; resolves to an error message, or null when saved. */
		async send(r) {
			const form = new FormData();
			form.append("file", r.file, r.file.name);
			Object.entries({
				is_private: 1,
				doctype: this.p.doctype,
				docname: r.record,
				optimize: 1,
				method: API + "upload_profile_image",
			}).forEach(([k, v]) => form.append(k, v));
			try {
				const res = await fetch("/api/method/upload_file", {
					method: "POST",
					headers: { Accept: "application/json", "X-Frappe-CSRF-Token": frappe.csrf_token },
					body: form,
				});
				return res.ok ? null : await pim.error_text(res);
			} catch (e) {
				return __("No connection to the server");
			}
		}

		render_progress(done, total) {
			const pct = total ? Math.round((done / total) * 100) : 100;
			const failed = this.rows.filter((r) => r.status === "failed").length;
			const label = done < total ? __("Uploading photo {0} of {1}...", [Math.min(done + 1, total), total]) : __("Finishing...");
			this.$body.find(".pim-progress").removeClass("hide").html(
				pim.progress_html(label, pct, null)
				+ (failed ? `<div class="pim-progress-failed">${__("{0} failed so far", [failed])}</div>` : "")
				+ `<div class="pim-muted">${__("Please keep this window open until it finishes.")}</div>`);
		}

		show_result(rows) {
			const failed = rows.filter((r) => r.status === "failed");
			const saved = rows.length - failed.length;
			const tone = failed.length ? (saved ? "warn" : "bad") : "ok";
			const message = !rows.length
				? __("No photo was uploaded: every record kept its existing photo.")
				: !saved
					? __("No photo was uploaded. The reason is shown next to each failed photo.")
					: failed.length
						? __("{0} uploaded, {1} failed. The reason is shown next to each failed photo.", [pim.photo_count(saved), failed.length])
						: __("{0} uploaded.", [pim.photo_count(saved)]);
			this.$body.find(".pim-progress").removeClass("hide").html(`<div class="pim-result ${tone}">${message}</div>`);
			if (failed.length) pim.set_primary(this.d, __("Retry {0} Failed", [failed.length]), () => this.upload(failed));
			else pim.set_primary(this.d, __("Done"), () => this.d.hide());
			pim.set_secondary(this.d, __("Upload More Photos"), () => this.show_choose());
			if (saved) frappe.show_alert({ message, indicator: failed.length ? "orange" : "green" }, 6);
		}

		/* ---------------- helpers ---------------- */

		set_busy(busy) {
			this.busy = busy;
			this.d.$wrapper.find(".modal-footer button, .btn-modal-close").prop("disabled", busy);
			// Esc while busy nudges instead of closing (slcm_dialog.js)
			this.d.slcm_busy = busy ? () => this.nudge() : null;
		}

		nudge() {
			const $note = this.$body.find(".pim-progress .pim-muted").last();
			$note.addClass("pim-alert");
			setTimeout(() => $note.removeClass("pim-alert"), 1200);
		}

		revoke_previews() {
			this.rows.forEach((r) => r.preview && URL.revokeObjectURL(r.preview));
		}

		cleanup() {
			this.revoke_previews();
			if (this.uploaded) this.listview?.refresh();
		}
	};
})();
