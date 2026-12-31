// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

// Dialog helpers for SLCM's multi-step dialogs (Time Table, Add / Remove
// Students), loaded on every desk page.
//
// slcm.dialog.run_busy: a progress card over a dialog while a request runs.
//   Frappe's own freeze (frappe.call freeze: true) is drawn behind open
//   dialogs, so inside one it shows nothing.
// slcm.dialog.back_on_escape: Esc steps back one view at a time. Frappe
//   already closes only the top dialog on Esc, so stacked dialogs close one by
//   one. A dialog that shows several views inside itself (wizard steps, a
//   session over a calendar) registers a back(): Esc returns to the previous
//   view, and closes the dialog only from its first view.

frappe.provide("slcm.dialog");

/** back(): show the previous view and return true, or return false when the
 * dialog is on its first view (Esc then closes it as usual). */
slcm.dialog.back_on_escape = (dialog, back) => {
	dialog.slcm_escape_back = back;
};

/** Run `request` (returns a frappe.call promise) with `dialog` locked under a
 * progress card. opts.phases map server progress (time_table_bulk_progress
 * labels) onto an overall percentage: [{label, text, unit, from, to}];
 * without phases the bar runs indeterminate. opts.note: show "keep this
 * window open" (default true; pass false for reads). Resolves to r.message,
 * or null when the request failed (frappe.call shows server errors; the
 * ones it shows nothing for are reported here). */
slcm.dialog.run_busy = async (dialog, message, request, { phases = [], note = true } = {}) => {
	const card = new SlcmBusyCard(dialog, message, note);
	const on_progress = (p) => card.progress(phases, p);
	if (phases.length) frappe.realtime.on("time_table_bulk_progress", on_progress);
	try {
		const r = await request();
		if (phases.length) card.set_percent(100);
		return (r && r.message) || null;
	} catch (e) {
		slcm_report_unshown_error(e);
		return null;
	} finally {
		if (phases.length) frappe.realtime.off("time_table_bulk_progress", on_progress);
		card.remove();
	}
};

/** Failures Frappe shows nothing for: no answer at all (offline, server down:
 * jQuery status 0), a 5xx whose body is an HTML page, not Frappe's JSON
 * (a proxy's error page; Frappe's 500 handler fails parsing it), or a
 * validation error (417) that came without its message. 502 and 504 have
 * their own Frappe messages. */
function slcm_report_unshown_error(xhr) {
	if (!xhr || typeof xhr.status !== "number" || xhr.statusText === "abort") return;
	if (xhr.status === 0) {
		frappe.msgprint({
			title: __("No Connection"),
			message: __("The server could not be reached or did not answer. Kindly check your connection and try again. If you were saving, reload first to see whether the change went through."),
			indicator: "red",
		});
		return;
	}
	const json = String(xhr.getResponseHeader?.("content-type") || "").includes("application/json");
	const body = json ? xhr.responseJSON : null;
	if (xhr.status === 417 && body && !body._server_messages && body.exception) {
		frappe.msgprint({
			title: __("Could Not Complete"),
			// "frappe.exceptions.ValidationError: <message>" → "<message>"
			message: frappe.utils.escape_html(String(body.exception).replace(/^[\w.]+: /, "")),
			indicator: "red",
		});
		return;
	}
	if (xhr.status >= 500 && ![502, 504].includes(xhr.status) && !json) {
		frappe.msgprint({
			title: __("Server Error"),
			message: __("The server could not complete the request (error {0}). Kindly try again; if it keeps happening, contact the administrator.", [xhr.status]),
			indicator: "red",
		});
	}
}

/** A close attempt while busy: say why the dialog stays open. */
slcm.dialog.nudge_busy = (dialog) => {
	const $note = dialog.$wrapper.find(".slcm-busy-note");
	$note.addClass("alert-on");
	setTimeout(() => $note.removeClass("alert-on"), 1200);
};

// Capture phase: runs before Bootstrap's and Frappe's own Esc handlers, which
// would otherwise close the dialog.
document.addEventListener(
	"keydown",
	(e) => {
		if (e.key !== "Escape" || e.defaultPrevented) return;
		const top = window.cur_dialog;
		if (!top || !top.display) return;
		if (!(slcm_escape_while_busy(top) || slcm_escape_goes_back(top))) return;
		e.preventDefault();
		e.stopImmediatePropagation();
	},
	true
);

/* ---------------- progress card ---------------- */

// On the modal itself (position: fixed), not inside .modal-content: a long
// dialog scrolls, and a card centred in its content could sit off screen.
// The card shows after 250 ms, so quick reads do not flash it; the overlay
// blocks clicks from the start. Until the first realtime update arrives
// (slow, or not connected on some sites) the bar runs indeterminate, so it
// never looks stuck at 0%.
class SlcmBusyCard {
	constructor(dialog, message, note) {
		this.dialog = dialog;
		this.shown = 0;
		this.$el = $(`<div class="slcm-busy is-pending">
			<div class="slcm-busy-card" role="status" aria-live="polite">
				<div class="slcm-busy-head">
					<span class="slcm-busy-spinner" aria-hidden="true"></span>
					<span class="slcm-busy-label"></span>
					<span class="slcm-busy-percent"></span>
				</div>
				<div class="slcm-busy-bar indeterminate" role="progressbar" aria-valuemin="0" aria-valuemax="100">
					<div class="slcm-busy-fill"></div></div>
				<div class="slcm-busy-meta"><span class="slcm-busy-count"></span><span class="slcm-busy-elapsed"></span></div>
				${note ? `<div class="slcm-busy-note">${__("Please keep this window open until it finishes.")}</div>` : ""}
			</div>
		</div>`).appendTo(dialog.$wrapper);
		this.$el.find(".slcm-busy-label").text(message);
		this.$el.find(".slcm-busy-bar").attr("aria-label", message);
		this.reveal = setTimeout(() => this.$el.removeClass("is-pending"), 250);
		this.start = Date.now();
		this.clock = setInterval(() => this.tick(), 1000);
		this.$buttons = dialog.$wrapper.find(".modal-footer button, .btn-modal-close").not(":disabled");
		this.$buttons.prop("disabled", true);
		// Esc while busy nudges instead of closing (see the keydown handler)
		dialog.slcm_busy = () => slcm.dialog.nudge_busy(dialog);
	}

	progress(phases, p) {
		const phase = phases.find((ph) => ph.label === p.label);
		if (!phase) return;
		const part = p.total ? p.done / p.total : 1;
		// Never step backwards; 100% only when the request has returned
		this.shown = Math.max(this.shown, Math.min(99, Math.round(phase.from + part * (phase.to - phase.from))));
		this.set_percent(this.shown);
		this.$el.find(".slcm-busy-label").text(phase.text);
		this.$el.find(".slcm-busy-count").text(p.total ? phase.unit.replace("{0}", p.done).replace("{1}", p.total) : "");
	}

	set_percent(value) {
		this.$el.find(".slcm-busy-spinner").remove();
		this.$el.find(".slcm-busy-bar").removeClass("indeterminate").attr("aria-valuenow", value);
		this.$el.find(".slcm-busy-fill").css("width", `${value}%`);
		this.$el.find(".slcm-busy-percent").text(`${value}%`);
	}

	// "0:12 elapsed", from 3 seconds on
	tick() {
		const s = Math.floor((Date.now() - this.start) / 1000);
		if (s < 3) return;
		this.$el.find(".slcm-busy-elapsed").text(__("{0} elapsed", [`${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`]));
	}

	remove() {
		clearTimeout(this.reveal);
		clearInterval(this.clock);
		this.dialog.slcm_busy = null;
		this.$buttons.prop("disabled", false);
		this.$el.remove();
	}
}

/* ---------------- Esc ---------------- */

// A request is running in the dialog (slcm_busy set): it stays open, and
// slcm_busy says why
function slcm_escape_while_busy(dialog) {
	if (typeof dialog.slcm_busy !== "function") return false;
	dialog.slcm_busy();
	return true;
}

function slcm_escape_goes_back(dialog) {
	if (typeof dialog.slcm_escape_back !== "function" || slcm_escape_is_for_a_popup(dialog)) return false;
	return dialog.slcm_escape_back();
}

// An open dropdown or date picker in the dialog takes the Esc first
function slcm_escape_is_for_a_popup(dialog) {
	return (
		dialog.$wrapper.find(".awesomplete > ul:not([hidden])").length > 0 ||
		$(".datepicker.active:visible").length > 0
	);
}

/* ---------------- styles ---------------- */

function slcm_dialog_inject_css() {
	if (document.getElementById("slcm-dialog-css")) return;
	$(`<style id="slcm-dialog-css">
		/* Fixed to the viewport (the modal has no transform), so the card is
		   always in view however far the dialog is scrolled */
		.slcm-busy {
			position: fixed; inset: 0; z-index: 5; display: flex; align-items: center; justify-content: center;
			padding: 16px; background: color-mix(in srgb, var(--bg-color, #fff) 55%, transparent);
		}
		/* First 250 ms: blocks clicks but shows nothing, so quick reads don't flash */
		.slcm-busy.is-pending { background: transparent; }
		.slcm-busy.is-pending .slcm-busy-card { visibility: hidden; }
		.slcm-busy-card {
			width: min(440px, 100%); display: flex; flex-direction: column; gap: 10px; padding: 20px 22px;
			background: var(--card-bg, #fff); color: var(--text-color); border: 1px solid var(--border-color);
			border-radius: 12px; box-shadow: var(--shadow-lg, 0 10px 30px rgba(0, 0, 0, 0.12));
		}
		/* flex-start: a label that wraps keeps the percent on its first line */
		.slcm-busy-head { display: flex; align-items: flex-start; gap: 10px; }
		.slcm-busy-spinner, .slcm-spinner {
			flex-shrink: 0; width: 18px; height: 18px; margin-top: 1px; border-radius: 50%;
			border: 2px solid var(--border-color); border-top-color: var(--primary); animation: slcm-spin 0.8s linear infinite;
		}
		@keyframes slcm-spin { to { transform: rotate(360deg); } }
		.slcm-busy-label { flex: 1; min-width: 0; font-size: 15px; line-height: 20px; font-weight: 600; }
		.slcm-busy-percent { flex-shrink: 0; font-size: 15px; line-height: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }
		.slcm-busy-bar { height: 6px; border-radius: 6px; background: var(--control-bg); overflow: hidden; }
		.slcm-busy-fill { height: 100%; width: 0; background: var(--primary); transition: width 0.3s ease; }
		.slcm-busy-bar.indeterminate .slcm-busy-fill { width: 35%; animation: slcm-slide 1.2s ease-in-out infinite; }
		@keyframes slcm-slide { 0% { margin-left: -35%; } 100% { margin-left: 100%; } }
		.slcm-busy-meta {
			display: flex; justify-content: space-between; gap: 12px; min-height: 18px;
			font-size: 13px; line-height: 18px; color: var(--text-muted); font-variant-numeric: tabular-nums;
		}
		.slcm-busy-note { font-size: 13px; line-height: 18px; color: var(--text-muted); transition: color 0.2s; }
		.slcm-busy-note.alert-on { color: var(--orange-600, #d97706); font-weight: 600; }
		@media (prefers-reduced-motion: reduce) {
			.slcm-busy-spinner, .slcm-spinner { animation-duration: 2.4s; }
			.slcm-busy-bar.indeterminate .slcm-busy-fill { animation-duration: 3s; }
			.slcm-busy-fill { transition: none; }
		}
	</style>`).appendTo("head");
}
$(slcm_dialog_inject_css);
