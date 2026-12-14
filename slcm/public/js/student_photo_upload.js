// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/*****************************************************
 * STUDENT MASTER → Action → Upload Photos
 *   1. Choose  photos (files or a folder) named by Student ID: A25001.jpg
 *   2. Review  the student each photo is for; students who already have a
 *              photo are replaced only after one confirmation
 *   3. Upload  one request per photo through Frappe's upload_file, a few at a
 *              time, with progress and a result per photo; failed ones can be
 *              retried
 * Server side: slcm/slcm/doctype/student_master/photo_upload.py
 *****************************************************/
frappe.provide("slcm.student_photos");

const PHOTO_API = "slcm.slcm.doctype.student_master.photo_upload.";
const PHOTO_EXTENSIONS = ["jpg", "jpeg", "png", "webp"];
const PHOTO_PARALLEL = 3;
// Files a folder brings along that are not photos and need no mention
const PHOTO_IGNORED = /^(\.|thumbs\.db$|desktop\.ini$)/i;

const PHOTO_STATUS = {
	new: { label: __("New photo"), tone: "ok" },
	replace: { label: __("Has a photo"), tone: "warn" },
	not_found: { label: __("No student with this ID"), tone: "bad" },
	ambiguous: { label: __("Several students have this ID"), tone: "bad" },
	skipped: { label: __("Skipped"), tone: "muted" },
	queued: { label: __("Waiting"), tone: "muted" },
	uploading: { label: __("Uploading..."), tone: "info" },
	done: { label: __("Uploaded"), tone: "ok" },
	failed: { label: __("Failed"), tone: "bad" },
	kept: { label: __("Kept existing photo"), tone: "muted" },
};

slcm.student_photos.open = (listview) => new StudentPhotoUpload(listview);

class StudentPhotoUpload {
	constructor(listview) {
		this.listview = listview;
		this.rows = [];
		this.busy = false;
		this.uploaded = 0;
		this.max_size = null;
		student_photo_inject_css();
		this.make_dialog();
		this.show_choose();
		this.d.show();
		frappe.call("frappe.core.api.file.get_max_file_size").then((r) => {
			this.max_size = Number(r.message) || null;
			this.render_rules();
		});
	}

	make_dialog() {
		this.d = new frappe.ui.Dialog({
			title: __("Upload Student Photos"),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		this.d.$wrapper.addClass("spu-dialog");
		this.$body = this.d.fields_dict.body.$wrapper;
		// While photos upload the dialog stays open (close button, Esc, outside click)
		const hide = this.d.hide.bind(this.d);
		this.d.hide = (...args) => (this.busy ? this.nudge() : hide(...args));
		this.d.$wrapper.on("hide.bs.modal", (e) => {
			if (this.busy) {
				e.preventDefault();
				this.nudge();
			}
		});
		this.d.onhide = () => this.cleanup();
	}

	/* ---------------- 1. choose ---------------- */

	show_choose() {
		this.revoke_previews();
		this.rows = [];
		this.$body.html(`<div class="spu">
			<div class="spu-drop">
				<svg class="spu-drop-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor"
					stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
					<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>
				</svg>
				<div class="spu-drop-title">${__("Drop student photos here")}</div>
				<div class="spu-drop-actions">
					<button type="button" class="btn btn-primary btn-sm spu-pick-files">${__("Choose Photos")}</button>
					<button type="button" class="btn btn-default btn-sm spu-pick-folder">${__("Choose Folder")}</button>
				</div>
				<input type="file" class="spu-input-files" multiple accept="${PHOTO_EXTENSIONS.map((e) => "." + e).join(",")}" hidden>
				<input type="file" class="spu-input-folder" webkitdirectory hidden>
			</div>
			<ul class="spu-rules"></ul>
		</div>`);
		this.render_rules();
		this.bind_choose();
		this.d.get_primary_btn().addClass("hide");
		this.set_secondary(null);
	}

	render_rules() {
		const size = this.max_size ? frappe.form.formatters.FileSize(this.max_size) : "";
		this.$body.find(".spu-rules").html(`
			<li>${__("Name each photo with the student's Student ID, for example {0}. For an ID with \"/\", use \"-\": {1} is {2}.",
				["<b>A25001.jpg</b>", "<b>LLB-2543-2019.jpg</b>", "LLB/2543/2019"])}</li>
			<li>${size ? __("JPG, PNG or WebP, up to {0} each.", [size]) : __("JPG, PNG or WebP.")}
				${__("Large photos are scaled down. Photos are saved as private files.")}</li>
			<li>${__("Nothing is saved until you review the matches and choose Upload.")}</li>`);
	}

	bind_choose() {
		const $b = this.$body;
		$b.find(".spu-pick-files").on("click", () => $b.find(".spu-input-files").trigger("click"));
		$b.find(".spu-pick-folder").on("click", () => $b.find(".spu-input-folder").trigger("click"));
		$b.find(".spu-input-files, .spu-input-folder").on("change", (e) => this.prepare([...e.target.files]));
		const $drop = $b.find(".spu-drop");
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
	 * server matches the rest to students. */
	async prepare(files) {
		this.seen_ids = new Set();
		const rows = files.filter((f) => !PHOTO_IGNORED.test(f.name)).map((file) => this.local_row(file));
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
		const row = { file, student_id: id };
		if (!PHOTO_EXTENSIONS.includes(ext)) return { ...row, status: "skipped", note: __("Not a JPG, PNG or WebP image") };
		if (this.max_size && file.size > this.max_size) {
			return { ...row, status: "skipped", note: __("Larger than {0}", [frappe.form.formatters.FileSize(this.max_size)]) };
		}
		if (this.seen_ids.has(id)) return { ...row, status: "skipped", note: __("Another photo has the same Student ID") };
		this.seen_ids.add(id);
		return { ...row, preview: URL.createObjectURL(file) };
	}

	match(file_names) {
		return slcm.dialog.run_busy(this.d, __("Matching photos to students..."), () => frappe.call({
			method: PHOTO_API + "match_photos",
			type: "GET",
			args: { file_names: JSON.stringify(file_names) },
		}), { note: false });
	}

	/* ---------------- 2. review ---------------- */

	show_review() {
		const counts = this.count();
		const uploadable = counts.new + counts.replace;
		this.$body.html(`<div class="spu">
			<div class="spu-summary">${this.summary_html(counts)}</div>
			<div class="spu-progress hide" role="status" aria-live="polite"></div>
			${this.table_html()}
		</div>`);
		if (uploadable) {
			this.d.set_primary_action(__("Upload {0}", [photo_count(uploadable)]), () => this.confirm_upload());
			this.d.get_primary_btn().removeClass("hide").prop("disabled", false);
		} else {
			this.d.get_primary_btn().addClass("hide");
		}
		this.set_secondary(__("Choose Other Photos"), () => this.show_choose());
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
		const stat = (n, label, tone) => `<div class="spu-stat ${tone}"><div class="spu-stat-num">${n}</div><div class="spu-stat-label">${label}</div></div>`;
		const note = c.new + c.replace
			? (c.replace ? __("Students who already have a photo are replaced only if you confirm.") : "")
			: __("None of these photos can be uploaded. Check the file names against the Student IDs.");
		return `<div class="spu-stats">
				${stat(c.new, __("New photos"), "ok")}
				${stat(c.replace, __("Already have a photo"), "warn")}
				${stat(c.problem, __("Won't be uploaded"), c.problem ? "bad" : "muted")}
			</div>
			${note ? `<div class="spu-note">${note}</div>` : ""}`;
	}

	/** Problems first (they need attention), then replacements, then new photos. */
	table_html() {
		const order = { not_found: 0, ambiguous: 0, skipped: 0, replace: 1, new: 2 };
		this.rows.sort((a, b) => (order[a.status] ?? 3) - (order[b.status] ?? 3) || a.file.name.localeCompare(b.file.name));
		return `<div class="spu-table-wrap"><table class="spu-table">
			<caption class="sr-only">${__("Photos and the students they are for")}</caption>
			<thead><tr><th scope="col">${__("Photo")}</th><th scope="col">${__("File")}</th>
				<th scope="col">${__("Student")}</th><th scope="col">${__("Status")}</th></tr></thead>
			<tbody>${this.rows.map((r, i) => this.row_html(r, i)).join("")}</tbody>
		</table></div>`;
	}

	row_html(r, i) {
		const esc = frappe.utils.escape_html;
		const thumb = r.preview ? `<img src="${r.preview}" alt="" loading="lazy">` : `<span class="spu-thumb-empty"></span>`;
		const student = r.student
			? `<a href="${frappe.utils.get_form_link("Student Master", r.student)}" target="_blank" rel="noopener">${esc(r.student_name || r.student)}</a>
				<div class="spu-muted">${esc(r.student_id)}</div>`
			: `<span class="spu-muted">${esc(r.student_id)}</span>`;
		return `<tr data-row="${i}">
			<td class="spu-thumb">${thumb}</td>
			<td class="spu-file">${esc(r.file.name)}</td>
			<td>${student}</td>
			<td class="spu-status">${this.status_html(r)}</td>
		</tr>`;
	}

	status_html(r) {
		const s = PHOTO_STATUS[r.status] || PHOTO_STATUS.skipped;
		const spinner = r.status === "uploading" ? `<span class="spu-spinner" aria-hidden="true"></span>` : "";
		return `<span class="spu-badge ${s.tone}">${spinner}${s.label}</span>
			${r.note ? `<div class="spu-muted">${frappe.utils.escape_html(r.note)}</div>` : ""}`;
	}

	update_row(r) {
		this.$body.find(`tr[data-row="${this.rows.indexOf(r)}"] .spu-status`).html(this.status_html(r));
	}

	/** One confirmation for every student who already has a photo. */
	confirm_upload() {
		const { new: fresh, replace } = this.count();
		if (!replace) return this.upload(this.rows.filter((r) => r.status === "new"));
		const d = new frappe.ui.Dialog({
			title: __("Replace Existing Photos?"),
			fields: [{ fieldtype: "HTML", options: `<p>${__("{0} of these students already have a photo. Replace their photos with the new ones?", [replace])}</p>
				<p class="text-muted small">${fresh
					? __("Keep Existing Photos uploads only the {0} for new students.", [photo_count(fresh).toLowerCase()])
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
			r.status = "queued";
			r.note = "";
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
		await Promise.all(Array.from({ length: Math.min(PHOTO_PARALLEL, rows.length) }, worker));
		this.set_busy(false);
		this.show_result(rows);
	}

	/** Upload one photo; resolves to an error message, or null when saved. */
	async send(r) {
		const form = new FormData();
		form.append("file", r.file, r.file.name);
		Object.entries({
			is_private: 1,
			doctype: "Student Master",
			docname: r.student,
			fieldname: "passport_size_photo",
			optimize: 1,
			method: PHOTO_API + "upload_student_photo",
		}).forEach(([k, v]) => form.append(k, v));
		try {
			const res = await fetch("/api/method/upload_file", {
				method: "POST",
				headers: { Accept: "application/json", "X-Frappe-CSRF-Token": frappe.csrf_token },
				body: form,
			});
			return res.ok ? null : await student_photo_error(res);
		} catch (e) {
			return __("No connection to the server");
		}
	}

	render_progress(done, total) {
		const pct = total ? Math.round((done / total) * 100) : 100;
		const failed = this.rows.filter((r) => r.status === "failed").length;
		this.$body.find(".spu-progress").removeClass("hide").html(`
			<div class="spu-progress-head">
				<span>${done < total ? __("Uploading photo {0} of {1}...", [Math.min(done + 1, total), total]) : __("Finishing...")}</span>
				<span class="spu-progress-pct">${pct}%</span>
			</div>
			<div class="spu-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"
				aria-label="${__("Upload progress")}"><div class="spu-bar-fill" style="width:${pct}%"></div></div>
			${failed ? `<div class="spu-progress-failed">${__("{0} failed so far", [failed])}</div>` : ""}
			<div class="spu-muted">${__("Please keep this window open until it finishes.")}</div>`);
	}

	show_result(rows) {
		const failed = rows.filter((r) => r.status === "failed");
		const saved = rows.length - failed.length;
		const tone = failed.length ? (saved ? "warn" : "bad") : "ok";
		const message = !rows.length
			? __("No photo was uploaded: every student kept their existing photo.")
			: !saved
				? __("No photo was uploaded. The reason is shown next to each failed photo.")
				: failed.length
					? __("{0} uploaded, {1} failed. The reason is shown next to each failed photo.", [photo_count(saved), failed.length])
					: __("{0} uploaded.", [photo_count(saved)]);
		this.$body.find(".spu-progress").removeClass("hide").html(`<div class="spu-result ${tone}">${message}</div>`);
		if (failed.length) {
			this.d.set_primary_action(__("Retry {0} Failed", [failed.length]), () => this.upload(failed));
			this.d.get_primary_btn().removeClass("hide").prop("disabled", false);
		} else {
			this.d.set_primary_action(__("Done"), () => this.d.hide());
			this.d.get_primary_btn().removeClass("hide").prop("disabled", false);
		}
		this.set_secondary(__("Upload More Photos"), () => this.show_choose());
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
		const $note = this.$body.find(".spu-progress .spu-muted").last();
		$note.addClass("spu-alert");
		setTimeout(() => $note.removeClass("spu-alert"), 1200);
	}

	set_secondary(label, action) {
		const $btn = this.d.get_secondary_btn();
		if (!label) return $btn.addClass("hide");
		this.d.set_secondary_action_label(label);
		this.d.set_secondary_action(action);
		$btn.removeClass("hide").prop("disabled", false);
	}

	revoke_previews() {
		this.rows.forEach((r) => r.preview && URL.revokeObjectURL(r.preview));
	}

	cleanup() {
		this.revoke_previews();
		if (this.uploaded) this.listview?.refresh();
	}
}

/** "1 Photo" or "3 Photos". */
function photo_count(n) {
	return n === 1 ? __("1 Photo") : __("{0} Photos", [n]);
}

/** The server's message for a failed upload (Frappe's JSON error), as text. */
async function student_photo_error(res) {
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
}

function student_photo_inject_css() {
	if (document.getElementById("student-photo-upload-css")) return;
	$(`<style id="student-photo-upload-css">
		.spu-dialog .modal-content { position: relative; }
		.spu { display: flex; flex-direction: column; gap: 14px; }
		.spu-drop {
			display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 32px 16px;
			border: 1.5px dashed var(--border-color); border-radius: 12px; background: var(--subtle-fg, var(--control-bg));
			text-align: center; transition: border-color 0.15s, background 0.15s;
		}
		.spu-drop.is-over { border-color: var(--primary); background: var(--control-bg); }
		.spu-drop-icon { color: var(--text-muted); }
		.spu-drop-title { font-size: 15px; font-weight: 600; color: var(--text-color); }
		.spu-drop-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; }
		.spu-rules { margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.6; color: var(--text-muted); }
		.spu-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
		.spu-stat { padding: 10px 14px; border: 1px solid var(--border-color); border-radius: 10px; }
		.spu-stat-num { font-size: 22px; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; }
		.spu-stat-label { margin-top: 2px; font-size: 12px; color: var(--text-muted); }
		.spu-stat.ok .spu-stat-num { color: var(--green-600, #16a34a); }
		.spu-stat.warn .spu-stat-num { color: var(--orange-600, #d97706); }
		.spu-stat.bad .spu-stat-num { color: var(--red-600, #dc2626); }
		.spu-stat.muted .spu-stat-num { color: var(--text-muted); }
		.spu-note { margin-top: 8px; font-size: 13px; color: var(--text-muted); }
		.spu-table-wrap { max-height: 46vh; overflow: auto; border: 1px solid var(--border-color); border-radius: 10px; }
		.spu-table { width: 100%; border-collapse: collapse; font-size: 13px; }
		.spu-table th {
			position: sticky; top: 0; z-index: 1; padding: 8px 12px; text-align: left; background: var(--subtle-fg, var(--control-bg));
			font-size: 11.5px; font-weight: 600; text-transform: uppercase; color: var(--text-muted);
		}
		.spu-table td { padding: 8px 12px; border-top: 1px solid var(--border-color); vertical-align: middle; }
		.spu-thumb { width: 56px; }
		.spu-thumb img, .spu-thumb-empty {
			display: block; width: 36px; height: 44px; border-radius: 6px; object-fit: cover; background: var(--control-bg);
		}
		.spu-file { word-break: break-all; }
		.spu-muted { font-size: 12px; color: var(--text-muted); }
		.spu-badge {
			display: inline-flex; align-items: center; gap: 6px; padding: 2px 9px; border-radius: 999px;
			font-size: 11.5px; font-weight: 600; white-space: nowrap; background: var(--control-bg); color: var(--text-muted);
		}
		.spu-badge.ok { background: var(--green-highlight-color, #e6f4ea); color: var(--green-700, #166534); }
		.spu-badge.warn { background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e); }
		.spu-badge.bad { background: var(--red-highlight-color, #fdecea); color: var(--red-600, #b02a37); }
		.spu-badge.info { background: var(--blue-highlight-color, #e0ecff); color: var(--blue-700, #1d4ed8); }
		.spu-spinner {
			width: 10px; height: 10px; border-radius: 50%; border: 2px solid currentColor; border-top-color: transparent;
			animation: spu-spin 0.8s linear infinite;
		}
		@keyframes spu-spin { to { transform: rotate(360deg); } }
		.spu-progress { display: flex; flex-direction: column; gap: 6px; }
		.spu-progress-head { display: flex; justify-content: space-between; font-size: 13px; font-weight: 600; }
		.spu-progress-pct { font-variant-numeric: tabular-nums; }
		.spu-bar { height: 6px; border-radius: 6px; background: var(--control-bg); overflow: hidden; }
		.spu-bar-fill { height: 100%; background: var(--primary); transition: width 0.3s ease; }
		.spu-progress-failed { font-size: 12px; font-weight: 600; color: var(--red-600, #dc2626); }
		.spu-alert { color: var(--orange-600, #d97706); font-weight: 600; }
		.spu-result { padding: 10px 14px; border-radius: 8px; font-size: 13px; font-weight: 500; }
		.spu-result.ok { background: var(--green-highlight-color, #e6f4ea); color: var(--green-700, #166534); }
		.spu-result.warn { background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e); }
		.spu-result.bad { background: var(--red-highlight-color, #fdecea); color: var(--red-600, #b02a37); }
		@media (max-width: 640px) {
			.spu-stats { grid-template-columns: 1fr; }
			.spu-thumb { width: 44px; }
		}
		@media (prefers-reduced-motion: reduce) {
			.spu-spinner { animation-duration: 2.4s; }
			.spu-bar-fill { transition: none; }
		}
	</style>`).appendTo("head");
}
