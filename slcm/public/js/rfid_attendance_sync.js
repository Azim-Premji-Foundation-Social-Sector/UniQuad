// Copyright (c) 2026, Nishanth and contributors
// For license information, please see license.txt

// Sync Attendance from RFID (Time Table form): pick the tap window inside the session, preview who
// tapped on the venue's readers, then mark Present / Absent.
// Server: slcm.slcm.doctype.time_table.rfid_attendance_sync

frappe.provide("slcm.rfid_attendance_sync");

const RFID_SYNC_API = "slcm.slcm.doctype.time_table.rfid_attendance_sync";
const RFID_SYNC_ROLES = ["System Manager", "slcm_Programme Chair", "AAD", "AAD Staff"];

slcm.rfid_attendance_sync.can_use = () => RFID_SYNC_ROLES.some((role) => frappe.user.has_role(role));

slcm.rfid_attendance_sync.open = function (frm) {
	slcm.rfid_attendance_sync.add_styles();
	frappe
		.xcall(`${RFID_SYNC_API}.get_sync_defaults`, { time_table: frm.doc.name }, "GET")
		.then((defaults) => new RFIDSyncDialog(frm, defaults).show());
};

class RFIDSyncDialog {
	constructor(frm, defaults) {
		this.frm = frm;
		this.defaults = defaults;
		this.data = null;
		this.filter = "all";
		this.query = "";
	}

	show() {
		const reset = () => this.reset();
		this.dialog = new frappe.ui.Dialog({
			title: __("Sync Attendance from RFID"),
			size: "extra-large",
			fields: [
				{ fieldtype: "HTML", fieldname: "context" },
				{ fieldtype: "Section Break", fieldname: "sb_window" },
				// 12-hour pickers (Hour : Minute : Second AM/PM) that keep the hidden fields
				// in the "HH:MM:SS" Time format the server expects
				{ fieldtype: "Data", fieldname: "from_time", hidden: 1, default: this.defaults.from_time },
				{ fieldtype: "HTML", fieldname: "from_time_html" },
				{ fieldtype: "Column Break", fieldname: "cb_window" },
				{ fieldtype: "Data", fieldname: "to_time", hidden: 1, default: this.defaults.to_time },
				{ fieldtype: "HTML", fieldname: "to_time_html" },
				{ fieldtype: "Section Break", fieldname: "sb_preview" },
				{ fieldtype: "HTML", fieldname: "preview" },
			],
			primary_action_label: __("Preview"),
			primary_action: () => (this.data ? this.confirm() : this.load()),
		});
		this.dialog.fields_dict.context.$wrapper.html(this.context_html());
		this.render_time_picker("from_time", __("Count Taps From"), reset);
		this.render_time_picker("to_time", __("Until"), reset);
		this.$preview = this.dialog.fields_dict.preview.$wrapper.addClass("rfid-sync");
		this.bind_preview_events();
		this.reset();
		this.dialog.show();
	}

	// ── states ──────────────────────────────────────────────────────────────────────────────────

	reset() {
		this.data = null;
		this.set_primary(__("Preview"), true);
		this.$preview.html(`<p class="rfid-sync__hint">${__(
			"Choose the window when the class tapped in, then Preview. Nothing is saved until you confirm."
		)}</p>`);
	}

	load() {
		const args = this.args();
		if (!args) return;
		this.set_primary(__("Preview"), false);
		this.$preview.html(`<div class="rfid-sync__state" role="status">
			<span class="spinner-border spinner-border-sm" aria-hidden="true"></span>
			${__("Reading taps from the venue's readers...")}</div>`);
		frappe
			.xcall(`${RFID_SYNC_API}.preview_rfid_attendance`, args, "GET")
			.then((data) => {
				this.data = data;
				this.filter = "all";
				this.query = "";
				this.render();
			})
			.catch(() => {
				this.$preview.html(`<div class="rfid-sync__state rfid-sync__state--error" role="alert">${__(
					"The preview could not be loaded. Check the message above, adjust the times and try again."
				)}</div>`);
				this.set_primary(__("Preview"), true);
			});
	}

	confirm() {
		const d = this.data;
		const message = __("Mark {0} Present and {1} Absent? {2} attendance record(s) will be created or updated.", [
			d.present, d.absent, d.changes,
		]);
		frappe.confirm(message, () => this.sync());
	}

	sync() {
		frappe
			.xcall(`${RFID_SYNC_API}.sync_rfid_attendance`, this.args(), "POST", {
				freeze: true,
				freeze_message: __("Marking attendance..."),
			})
			.then((r) => {
				this.dialog.hide();
				frappe.show_alert({
					message: __("Attendance synced: {0} created, {1} updated ({2} of {3} present)", [
						r.created, r.updated, r.present, r.total,
					]),
					indicator: "green",
				}, 7);
				this.frm.reload_doc();
			});
	}

	// ── rendering ───────────────────────────────────────────────────────────────────────────────

	render() {
		const d = this.data;
		this.set_primary(
			d.changes ? __("Mark Attendance ({0} changes)", [d.changes]) : __("Nothing to change"),
			d.changes > 0
		);
		this.$preview.html(`
			<div class="rfid-sync__summary">
				${this.stat(d.present, __("Present"), "rfid-sync__stat--present")}
				${this.stat(d.absent, __("Absent"), "rfid-sync__stat--absent")}
				${this.stat(d.changes, __("To save"), "")}
			</div>
			<p class="rfid-sync__meta">${this.meta_html()}</p>
			<div class="rfid-sync__toolbar">
				<div class="rfid-sync__filters" role="group" aria-label="${__("Show")}">${this.filters_html()}</div>
				<input type="search" class="form-control input-xs rfid-sync__search" data-search
					placeholder="${__("Search name or ID")}" aria-label="${__("Search students")}"
					value="${frappe.utils.escape_html(this.query)}">
			</div>
			<div class="rfid-sync__table-wrap" data-table>${this.table_html()}</div>`);
	}

	stat(value, label, cls) {
		return `<div class="rfid-sync__stat ${cls}"><span class="rfid-sync__stat-value">${cint(value)}</span>
			<span class="rfid-sync__stat-label">${label}</span></div>`;
	}

	meta_html() {
		const d = this.data;
		const readers = d.readers.map((r) => frappe.utils.escape_html(r.location || r.device)).join(", ");
		const parts = [__("Readers: {0}", [readers])];
		if (d.other_taps) parts.push(__("{0} tap(s) from students not in this class ignored", [d.other_taps]));
		if (d.kept) parts.push(__("{0} Excused / OD record(s) kept", [d.kept]));
		return parts.join(" · ");
	}

	filters_html() {
		const rows = this.data.rows;
		const counts = {
			all: rows.length,
			Present: this.data.present,
			Absent: this.data.absent,
			changes: this.data.changes,
		};
		const labels = { all: __("All"), Present: __("Present"), Absent: __("Absent"), changes: __("To save") };
		return Object.keys(labels).map((key) => `
			<button type="button" class="btn btn-xs ${this.filter === key ? "btn-primary" : "btn-default"}"
				data-filter="${key}" aria-pressed="${this.filter === key}">
				${labels[key]} <span class="rfid-sync__count">${counts[key]}</span></button>`).join("");
	}

	table_html() {
		const rows = this.visible_rows();
		if (!rows.length) {
			return `<div class="rfid-sync__state">${__("No students match.")}</div>`;
		}
		return `<table class="rfid-sync__table">
			<thead><tr>
				<th scope="col">${__("Student ID")}</th><th scope="col">${__("Name")}</th>
				<th scope="col">${__("First Tap")}</th><th scope="col">${__("Reader")}</th>
				<th scope="col">${__("Current")}</th><th scope="col">${__("After Sync")}</th>
			</tr></thead>
			<tbody>${rows.map((r) => this.row_html(r)).join("")}</tbody></table>`;
	}

	row_html(r) {
		const esc = frappe.utils.escape_html;
		const tap = r.first_tap ? moment(r.first_tap).format("h:mm:ss A") : "";
		const extra = r.taps > 1 ? ` <span class="rfid-sync__muted">+${r.taps - 1}</span>` : "";
		// Only a changed existing record is flagged; on a first sync every row is new.
		return `<tr class="${r.action === "update" ? "is-change" : ""}">
			<td class="rfid-sync__mono">${esc(r.student_id || r.student)}</td>
			<td>${esc(r.student_name || "")}</td>
			<td class="rfid-sync__mono">${tap ? tap + extra : `<span class="rfid-sync__muted">${__("No tap")}</span>`}</td>
			<td>${esc(r.reader || "")}</td>
			<td>${r.current ? esc(__(r.current)) : `<span class="rfid-sync__muted">${__("Not marked")}</span>`}</td>
			<td>${this.result_html(r)}</td></tr>`;
	}

	result_html(r) {
		if (r.action === "keep") {
			return `<span class="indicator-pill gray">${__("Kept: {0}", [__(r.current)])}</span>`;
		}
		const color = r.status === "Present" ? "green" : "red";
		const suffix = r.action === "update" ? ` <span class="rfid-sync__muted">${__("was {0}", [__(r.current)])}</span>` : "";
		return `<span class="indicator-pill ${color}">${__(r.status)}</span>${suffix}`;
	}

	visible_rows() {
		const q = this.query.trim().toLowerCase();
		return this.data.rows.filter((r) => {
			if (this.filter === "changes" && !["create", "update"].includes(r.action)) return false;
			if (["Present", "Absent"].includes(this.filter) && r.status !== this.filter) return false;
			return !q || `${r.student_id} ${r.student} ${r.student_name}`.toLowerCase().includes(q);
		});
	}

	// ── helpers ─────────────────────────────────────────────────────────────────────────────────

	bind_preview_events() {
		this.$preview.on("click", "[data-filter]", (e) => {
			this.filter = $(e.currentTarget).attr("data-filter");
			this.$preview.find(".rfid-sync__filters").html(this.filters_html());
			this.$preview.find("[data-table]").html(this.table_html());
			this.$preview.find(`[data-filter="${this.filter}"]`).trigger("focus");
		});
		this.$preview.on("input", "[data-search]", (e) => {
			this.query = e.currentTarget.value;
			this.$preview.find("[data-table]").html(this.table_html());
		});
	}

	/** Hour (1–12) : Minute (00–59) : Second (00–59) and AM/PM selects for a hidden
	 * time field, shown with its "HH:MM:SS" value; every change writes it back. */
	render_time_picker(fieldname, label, on_change) {
		const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
		const two = (n) => String(n).padStart(2, "0");
		const opts = (values) => values.map((v) => `<option value="${v}">${v}</option>`).join("");
		const $w = this.dialog.fields_dict[`${fieldname}_html`].$wrapper;
		$w.html(`<div class="form-group">
			<label class="control-label reqd">${label}</label>
			<div class="rfid-sync__time" role="group" aria-label="${label}">
				<select class="form-control" data-part="hour" aria-label="${__("Hour")}">${opts(range(1, 12))}</select>
				<span class="rfid-sync__time-sep" aria-hidden="true">:</span>
				<select class="form-control" data-part="minute" aria-label="${__("Minute")}">${opts(range(0, 59).map(two))}</select>
				<span class="rfid-sync__time-sep" aria-hidden="true">:</span>
				<select class="form-control" data-part="second" aria-label="${__("Second")}">${opts(range(0, 59).map(two))}</select>
				<select class="form-control" data-part="ampm" aria-label="${__("AM or PM")}">${opts(["AM", "PM"])}</select>
			</div>
		</div>`);

		const [h, m, s] = String(this.dialog.get_value(fieldname) || this.defaults[fieldname] || "00:00:00").split(":").map((n) => cint(n));
		const part = (name) => $w.find(`[data-part="${name}"]`);
		part("hour").val(String(h % 12 || 12));
		part("minute").val(two(m));
		part("second").val(two(s));
		part("ampm").val(h < 12 ? "AM" : "PM");

		$w.on("change", "select", () => {
			const hour = (cint(part("hour").val()) % 12) + (part("ampm").val() === "PM" ? 12 : 0);
			this.dialog.set_value(fieldname, `${two(hour)}:${part("minute").val()}:${part("second").val()}`);
			on_change();
		});
	}

	args() {
		const v = this.dialog.get_values();
		if (!v) return null;
		return { time_table: this.frm.doc.name, from_time: v.from_time, to_time: v.to_time };
	}

	set_primary(label, enabled) {
		this.dialog.set_primary_action(label, () => (this.data ? this.confirm() : this.load()));
		this.dialog.get_primary_btn().prop("disabled", !enabled);
	}

	context_html() {
		const doc = this.frm.doc;
		const esc = frappe.utils.escape_html;
		const time = (t) => moment(t, "HH:mm:ss").format("h:mm A");
		return `<div class="rfid-sync__context">
			<div class="rfid-sync__title">${esc(doc.title || doc.course || doc.name)}</div>
			<div class="rfid-sync__muted">${esc(frappe.datetime.str_to_user(doc.schedule_date))}
				· ${time(doc.from_time)} – ${time(doc.to_time)} · ${esc(doc.venue || __("No venue"))}</div>
			<p class="rfid-sync__hint">${__(
				"Students who tapped on a reader mapped to this venue between the two times are Present; everyone else on the roster is Absent."
			)}</p></div>`;
	}
}

slcm.rfid_attendance_sync.add_styles = function () {
	if (document.getElementById("rfid-sync-styles")) return;
	$(`<style id="rfid-sync-styles">
		.rfid-sync__context { display: flex; flex-direction: column; gap: 2px; }
		.rfid-sync__title { font-size: 16px; line-height: 22px; font-weight: 600; color: var(--text-color); }
		.rfid-sync__muted { color: var(--text-muted); }
		.rfid-sync__time { display: flex; align-items: center; gap: 8px; }
		.rfid-sync__time select { flex: 1 1 0; min-width: 0; font-variant-numeric: tabular-nums; }
		.rfid-sync__time-sep { font-weight: 600; color: var(--text-muted); }
		.rfid-sync__hint { color: var(--text-muted); font-size: 13px; line-height: 20px; margin: 8px 0 0; }
		.rfid-sync__state { display: flex; align-items: center; gap: 8px; padding: 32px 0;
			justify-content: center; color: var(--text-muted); }
		.rfid-sync__state--error { color: var(--red-600, #c0392b); }
		.rfid-sync__summary { display: flex; flex-wrap: wrap; gap: 32px; padding: 4px 0 8px; }
		.rfid-sync__stat { display: flex; flex-direction: column; }
		.rfid-sync__stat-value { font-size: 28px; line-height: 32px; font-weight: 600; color: var(--text-color);
			font-variant-numeric: tabular-nums; }
		.rfid-sync__stat--present .rfid-sync__stat-value { color: var(--green-600, #278f5e); }
		.rfid-sync__stat--absent .rfid-sync__stat-value { color: var(--red-600, #c0392b); }
		.rfid-sync__stat-label { font-size: 13px; line-height: 18px; color: var(--text-muted); }
		.rfid-sync__meta { font-size: 13px; line-height: 20px; color: var(--text-muted); margin: 0 0 12px; }
		.rfid-sync__toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
			gap: 8px; padding-bottom: 8px; }
		.rfid-sync__filters { display: flex; flex-wrap: wrap; gap: 4px; }
		.rfid-sync__count { opacity: 0.75; font-variant-numeric: tabular-nums; padding-left: 2px; }
		.rfid-sync__search { width: 220px; max-width: 100%; }
		.rfid-sync__table-wrap { max-height: 420px; overflow: auto; border-top: 1px solid var(--border-color); }
		.rfid-sync__table { width: 100%; font-size: 13px; line-height: 20px; border-collapse: collapse; }
		.rfid-sync__table th { position: sticky; top: 0; background: var(--modal-bg, var(--card-bg, #fff));
			color: var(--text-muted); font-weight: 500; text-align: left; padding: 8px 12px 8px 0;
			border-bottom: 1px solid var(--border-color); white-space: nowrap; }
		.rfid-sync__table td { padding: 7px 12px 7px 0; border-bottom: 1px solid var(--border-color);
			vertical-align: middle; white-space: nowrap; }
		.rfid-sync__table td:nth-child(2) { white-space: normal; min-width: 180px; }
		.rfid-sync__table tr.is-change td:first-child { box-shadow: inset 3px 0 0 var(--primary, #2490ef);
			padding-left: 10px; }
		.rfid-sync__table td:first-child, .rfid-sync__table th:first-child { padding-left: 10px; }
		.rfid-sync__mono { font-variant-numeric: tabular-nums; }
	</style>`).appendTo("head");
};
