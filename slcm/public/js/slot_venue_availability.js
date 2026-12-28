// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/* --------------------------------------------------------------------
   Availability badges in the venue picker of the Time Slots & Schedule
   editor (slot_schedule_editor.js): Available, Booked on some dates of
   the slot, or Booked on all. Server side:
   slcm.slcm.doctype.time_table.venue_availability
-------------------------------------------------------------------- */
frappe.provide("slcm.timetable");

const TVA_METHOD = "slcm.slcm.doctype.time_table.venue_availability.get_venue_availability";

slcm.timetable.VenueAvailability = class VenueAvailability {
	/** get_args(slot, day): the call's args ({schedule} with one slot, and
	 * time_table / scope when editing), or null while the dates are incomplete
	 * (then no badges are shown). */
	constructor(get_args) {
		this.get_args = get_args;
		this.requests = new Map(); // payload key -> Promise, for this dialog's lifetime
		tva_add_style();
	}

	/** Badge the options of a venue Link control (of one slot, if any). */
	attach(control, slot = null, day = null) {
		const aw = control.awesomplete;
		if (!aw || !control.$input) return;
		const view = { state: null, key: "" };
		const render = aw.item;
		// Frappe has no hook for the option markup; wrap the renderer it set up
		aw.item = function (item) {
			const el = render.call(this, item);
			tva_decorate(el, view.state);
			return el;
		};
		control.$input.on("focus", () => this.load(view, slot, day, () => {
			$(aw.ul).children().each((_, el) => tva_decorate(el, view.state));
		}));
	}

	load(view, slot, day, redraw) {
		const args = this.get_args(slot, day);
		const key = args ? JSON.stringify(args) : "";
		if (key === view.key && view.state && !view.state.error) return;
		view.key = key;
		view.state = key ? { loading: true } : null;
		redraw();
		if (!key) return;
		this.fetch(key, args)
			.then((res) => ({ res }), () => ({ error: true }))
			.then((state) => {
				if (view.key !== key) return; // the slot changed while loading
				view.state = state;
				redraw();
			});
	}

	fetch(key, args) {
		if (!this.requests.has(key)) {
			const req = frappe.xcall(TVA_METHOD, args, "POST");
			req.catch(() => this.requests.delete(key)); // let a later open retry
			this.requests.set(key, req);
		}
		return this.requests.get(key);
	}
};

/** Put the badge for `state` on one dropdown option (replacing any old one). */
/** Whether a repeat from `start` to `till` is a range the server accepts. */
slcm.timetable.valid_repeat_range = (start, till) => {
	const span = start && till ? frappe.datetime.get_day_diff(till, start) : -1;
	return span >= 0 && span <= 366;
};

function tva_decorate(el, state) {
	const $el = $(el);
	$el.find(".tva-badge").remove();
	const item = $el.data("item.autocomplete");
	if (!item || item.action || !item.value) return; // "Create new", "Advanced Search" ...
	const badge = tva_badge(state, item.value);
	$el.addClass("tva-option");
	if (badge) $el.append(badge);
}

function tva_badge(state, venue) {
	if (!state || state.error) return "";
	if (state.loading) return tva_badge_html("checking", __("Checking..."));
	const { total, venues } = state.res;
	if (!total) return "";
	const hit = venues[venue];
	if (!hit) {
		const tip = total === 1 ? __("Free on this date") : __("Free on all {0} dates", [total]);
		return tva_badge_html("free", __("Available"), tip);
	}
	const full = hit.clashes >= total;
	const label = full ? __("Booked") : __("Booked {0}/{1}", [hit.clashes, total]);
	const tip = full
		? (total === 1 ? __("Booked: {0}", [hit.reason]) : __("Booked on all {0} dates. First: {1}", [total, hit.reason]))
		: __("Booked on {0} of {1} dates. First: {2}", [hit.clashes, total, hit.reason]);
	return tva_badge_html(full ? "booked" : "partial", label, tip);
}

function tva_badge_html(kind, label, tip) {
	const title = tip ? frappe.utils.escape_html(tip) : "";
	return `<span class="tva-badge tva-${kind}" title="${title}">
		<span class="tva-dot" aria-hidden="true"></span>${frappe.utils.escape_html(label)}
		${tip ? `<span class="sr-only">. ${title}</span>` : ""}
	</span>`;
}

function tva_add_style() {
	if (document.getElementById("tva-style")) return;
	$(`<style id="tva-style">
		.tva-option { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
		.tva-option > p { flex: 1 1 auto; min-width: 0; margin: 0; overflow: hidden; text-overflow: ellipsis; }
		.tva-badge {
			flex-shrink: 0; display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px;
			border-radius: 999px; font-size: 11px; font-weight: 500; line-height: 16px; white-space: nowrap;
		}
		.tva-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
		.tva-free { background: var(--green-50, #ecfdf3); color: var(--green-700, #15803d); }
		.tva-partial { background: var(--yellow-50, #fffbeb); color: var(--yellow-800, #92400e); }
		.tva-booked { background: var(--red-50, #fef2f2); color: var(--red-700, #b91c1c); }
		.tva-checking { background: var(--control-bg); color: var(--text-muted); }
		.tva-checking .tva-dot { animation: tva-pulse 1s ease-in-out infinite; }
		@keyframes tva-pulse { 50% { opacity: 0.25; } }
		@media (prefers-reduced-motion: reduce) { .tva-checking .tva-dot { animation: none; } }
	</style>`).appendTo("head");
}
