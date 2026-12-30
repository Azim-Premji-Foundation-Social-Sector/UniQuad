// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/* --------------------------------------------------------------------
   Time Slots & Schedule editor of Create Time Table (Classes form):
   weekday chips, one or more time slots per day, an optional venue per
   slot. Time Table Creation and Combine Class have a frappe-ui version
   (frontend/src/schedule_dialogs). Server side:
   slcm.slcm.doctype.time_table.slot_schedule
-------------------------------------------------------------------- */
frappe.provide("slcm.timetable");

const TTS_DAYS = [
	{ key: "Monday", short: "Mon" },
	{ key: "Tuesday", short: "Tue" },
	{ key: "Wednesday", short: "Wed" },
	{ key: "Thursday", short: "Thu" },
	{ key: "Friday", short: "Fri" },
	{ key: "Saturday", short: "Sat" },
	{ key: "Sunday", short: "Sun" },
];
const TTS_WEEKLY_OFF = ["Sunday"]; // Institutional default weekly off
const TTS_DEFAULT_SLOT = { from_time: "09:00:00", to_time: "10:00:00", venue: "" };

/** Calendar Exclusions as dialog fields; on_change runs when one is toggled. */
slcm.timetable.exclusion_fields = (on_change) => [
	{ fieldtype: "Section Break", fieldname: "sb_skip", label: __("Calendar Exclusions") },
	{
		fieldname: "skip_holidays", fieldtype: "Check", label: __("Holidays & Weekly Offs"), default: 1, onchange: on_change,
		description: __("Skip institutional holidays and Sundays (untick to schedule make-up sessions)."),
	},
	{ fieldtype: "Column Break", fieldname: "cb_skip_exams" },
	{
		fieldname: "skip_exams", fieldtype: "Check", label: __("Exam Periods"), default: 1, onchange: on_change,
		description: __("Skip scheduled exam periods marked in the Institutional Calendar."),
	},
	{ fieldtype: "Column Break", fieldname: "cb_skip_others" },
	{
		fieldname: "skip_others", fieldtype: "Check", label: __("Events & Other Days"), default: 0, onchange: on_change,
		description: __("Skip orientation, university events, and special non-teaching days."),
	},
];

slcm.timetable.exclusion_values = (dialog) => ({
	skip_holidays: cint(dialog.get_value("skip_holidays")),
	skip_exams: cint(dialog.get_value("skip_exams")),
	skip_others: cint(dialog.get_value("skip_others")),
});

slcm.timetable.SlotEditor = class SlotEditor {
	/** get_repeat / get_start_date / get_repeats_till / skip_weekly_off: read the
	 * host dialog. on_change: any slot change. on_venue_change: a slot's venue changed. */
	constructor({ $wrapper, get_repeat, get_start_date, get_repeats_till, skip_weekly_off, on_change, on_venue_change }) {
		this.$wrapper = $wrapper;
		this.opts = { get_repeat, get_start_date, get_repeats_till, skip_weekly_off, on_change, on_venue_change };
		this.days = {};
		this.common_slots = [{ ...TTS_DEFAULT_SLOT }];
		this.note = "";
		this.availability = new slcm.timetable.VenueAvailability((slot, day) => this.availability_payload(slot, day));
		tts_add_style();
		this.bind();
		this.set_default_day();
	}

	/** The slots to send to the server, or { error } to show the user. */
	values() {
		let slots = [];
		if (this.is_weekly()) {
			this.selected_days().forEach((day) => this.days[day].slots.forEach((s) => slots.push({ ...s, day })));
			if (!slots.length) return { error: __("Please select at least one weekday.") };
		} else {
			slots = this.common_slots.map((s) => ({ ...s, day: null }));
		}
		for (const s of slots) {
			const label = s.day ? __(s.day) : __("the session");
			if (!s.from_time || !s.to_time) return { error: __("Please set the start and end time for {0}.", [label]) };
			if (s.to_time <= s.from_time) return { error: __("End time must be after start time for {0}.", [label]) };
		}
		const clash = tts_overlap(slots);
		if (clash) return { error: __("Two time slots on {0} overlap.", [clash.day ? __(clash.day) : __("the same day")]) };
		return { slots };
	}

	venues() {
		const slots = this.is_weekly() ? this.selected_days().flatMap((d) => this.days[d].slots) : this.common_slots;
		return [...new Set(slots.map((s) => s.venue).filter(Boolean))];
	}

	/** "2 days/wk · 3 slots" for a footer summary. */
	summary_text() {
		const days = this.selected_days();
		const count = this.is_weekly() ? days.reduce((n, d) => n + this.days[d].slots.length, 0) : this.common_slots.length;
		const slots = `${count} ${count === 1 ? __("slot") : __("slots")}`;
		if (!this.is_weekly()) return slots;
		return `<b>${days.length}</b> ${days.length === 1 ? __("day") : __("days")}/wk · ${slots}`;
	}

	/** A message under the slots (e.g. a venue capacity warning). */
	set_note(html) {
		this.note = html || "";
		this.$wrapper.find(".tts-note").html(this.note);
	}

	/** Select the Start Date's weekday when no day is picked yet. */
	set_default_day() {
		const start = this.opts.get_start_date();
		if (start && !Object.values(this.days).some((d) => d.selected)) {
			const day = moment(start).format("dddd");
			if (!this.off_days().includes(day)) this.get_day(day).selected = true;
		}
		this.render();
	}

	render() {
		const body = this.is_weekly()
			? `${this.chips_html()}<div class="tts-days">${this.selected_days().map((d) => this.day_card_html(d, __(d))).join("") || this.no_day_html()}</div>`
			: `<div class="tts-days">${this.day_card_html(null, __("Session Time"))}</div>`;
		this.$wrapper.html(`
			<div class="tts">
				<p class="tts-help">${__("Add one or more time slots per day. Venue is optional for each slot.")}</p>
				${body}
				<div class="tts-note" aria-live="polite">${this.note}</div>
			</div>
		`);
		this.$wrapper.find(".tts-venue").each((_, el) => this.make_venue_control($(el)));
	}

	/* ---------- Events ---------- */

	bind() {
		const $w = this.$wrapper;
		$w.on("click", ".tts-chip:not(:disabled)", (e) => this.toggle_day($(e.currentTarget).attr("data-day")));
		$w.on("change", ".tts-time", (e) => this.on_time_change(e.currentTarget));
		$w.on("click", ".tts-add-slot", (e) => this.add_slot($(e.currentTarget).attr("data-day") || null));
		$w.on("click", ".tts-remove-slot", (e) => {
			const $b = $(e.currentTarget);
			this.remove_slot($b.attr("data-day") || null, cint($b.attr("data-idx")));
		});
		$w.on("click", ".tts-copy-slots", (e) => this.copy_to_all($(e.currentTarget).attr("data-day")));
	}

	changed() {
		this.render();
		this.opts.on_change && this.opts.on_change();
	}

	toggle_day(day) {
		const d = this.get_day(day);
		d.selected = !d.selected;
		this.changed();
	}

	add_slot(day) {
		const slots = this.slots_for(day);
		slots.push(tts_next_slot(slots[slots.length - 1]));
		this.changed();
	}

	remove_slot(day, idx) {
		const slots = this.slots_for(day);
		if (slots.length <= 1) return;
		slots.splice(idx, 1);
		this.changed();
	}

	copy_to_all(source) {
		const slots = this.get_day(source).slots;
		this.selected_days().forEach((day) => {
			if (day !== source) this.days[day].slots = slots.map((s) => ({ ...s }));
		});
		this.changed();
		frappe.show_alert({ message: __("Copied {0}'s slots to all selected days", [__(source)]), indicator: "green" });
	}

	on_time_change(input) {
		const $input = $(input);
		const slot = this.slots_for($input.attr("data-day") || null)[cint($input.attr("data-idx"))];
		if (!slot) return;
		slot[$input.attr("data-field")] = input.value ? `${input.value}:00` : "";
		$input.closest(".tts-slot").find(".tts-duration").text(tts_duration(slot.from_time, slot.to_time) || "–");
		this.opts.on_change && this.opts.on_change();
	}

	make_venue_control($el) {
		const slot = this.slots_for($el.attr("data-day") || null)[cint($el.attr("data-idx"))];
		const control = frappe.ui.form.make_control({
			df: {
				fieldtype: "Link",
				options: "Venue Master",
				fieldname: "venue",
				placeholder: __("Venue (optional)"),
				get_query: () => ({ filters: { is_active: 1 } }),
				onchange: () => {
					const venue = control.get_value() || "";
					if (venue === (slot.venue || "")) return;
					slot.venue = venue;
					this.opts.on_venue_change && this.opts.on_venue_change();
					this.opts.on_change && this.opts.on_change();
				},
			},
			parent: $el,
			render_input: true,
			only_input: true,
		});
		control.set_value(slot.venue || "");
		control.$input && control.$input.attr("aria-label", __("Venue"));
		this.availability.attach(control, slot, $el.attr("data-day") || null);
	}

	/** Availability args: one slot in the shape parse_schedule reads, or null
	 * until its dates and times are complete (the server would refuse it). */
	availability_payload(slot, day) {
		const start_date = this.opts.get_start_date();
		const repeat = this.opts.get_repeat() || "Never";
		const repeats_till = repeat === "Never" ? null : this.opts.get_repeats_till();
		if (!start_date || !slot.from_time || !slot.to_time || slot.to_time <= slot.from_time) return null;
		if (repeat !== "Never" && !slcm.timetable.valid_repeat_range(start_date, repeats_till)) return null;
		const schedule = {
			start_date,
			repeat,
			repeats_till,
			skip_holidays: cint(this.opts.skip_weekly_off()),
			slots: [{ day, from_time: slot.from_time, to_time: slot.to_time }],
		};
		return { schedule };
	}

	/* ---------- Markup ---------- */

	chips_html() {
		const off = this.off_days();
		const chips = TTS_DAYS.map((d) => {
			const disabled = off.includes(d.key);
			const active = !disabled && this.days[d.key]?.selected;
			const tip = disabled ? __("Weekly off - untick 'Holidays & Weekly Offs' to enable") : __(d.key);
			return `<button type="button" class="tts-chip ${active ? "active" : ""}" data-day="${d.key}"
				title="${tip}" aria-pressed="${active ? "true" : "false"}" ${disabled ? "disabled" : ""}>${__(d.short)}</button>`;
		}).join("");
		return `<div class="tts-chips-bar">
			<span class="tts-chips-label" id="tts-days-label">${__("Weekdays")}</span>
			<div class="tts-chips" role="group" aria-labelledby="tts-days-label">${chips}</div>
		</div>`;
	}

	no_day_html() {
		return `<div class="tts-empty">${__("Select one or more weekdays above to set class times.")}</div>`;
	}

	day_card_html(day, label) {
		const key = day || "";
		const copy = day && this.selected_days().length > 1
			? `<button type="button" class="tts-link-btn tts-copy-slots" data-day="${key}">${tts_icon("copy")} ${__("Copy to all days")}</button>`
			: "";
		return `<div class="tts-day">
			<div class="tts-day-head">
				<span class="tts-day-title">${label}</span>
				<div class="tts-day-actions">
					<button type="button" class="tts-link-btn tts-add-slot" data-day="${key}">${tts_icon("plus")} ${__("Add Slot")}</button>
					${copy}
				</div>
			</div>
			<div class="tts-slots">${this.slot_rows_html(day)}</div>
		</div>`;
	}

	slot_rows_html(day) {
		const slots = this.slots_for(day);
		const key = day || "";
		return slots.map((s, idx) => `
			<div class="tts-slot">
				<input type="time" class="tts-time" data-day="${key}" data-idx="${idx}" data-field="from_time"
					value="${(s.from_time || "").slice(0, 5)}" aria-label="${__("Start Time")}">
				<span class="tts-arrow" aria-hidden="true">→</span>
				<input type="time" class="tts-time" data-day="${key}" data-idx="${idx}" data-field="to_time"
					value="${(s.to_time || "").slice(0, 5)}" aria-label="${__("End Time")}">
				<span class="tts-duration">${tts_duration(s.from_time, s.to_time) || "–"}</span>
				<div class="tts-venue" data-day="${key}" data-idx="${idx}"></div>
				<button type="button" class="tts-icon-btn tts-remove-slot" data-day="${key}" data-idx="${idx}"
					aria-label="${__("Remove slot")}" title="${__("Remove slot")}" ${slots.length <= 1 ? "disabled" : ""}>${tts_icon("x")}</button>
			</div>`).join("");
	}

	/* ---------- State ---------- */

	is_weekly() {
		return this.opts.get_repeat() === "Weekly";
	}

	off_days() {
		return this.opts.skip_weekly_off() ? TTS_WEEKLY_OFF : [];
	}

	selected_days() {
		const off = this.off_days();
		return TTS_DAYS.filter((d) => !off.includes(d.key) && this.days[d.key]?.selected).map((d) => d.key);
	}

	slots_for(day) {
		return day ? this.get_day(day).slots : this.common_slots;
	}

	get_day(day) {
		if (!this.days[day]) {
			// A new day starts with the times of an already selected one
			const template = this.selected_days().map((d) => this.days[d].slots)[0] || [TTS_DEFAULT_SLOT];
			this.days[day] = { selected: false, slots: template.map((s) => ({ ...s })) };
		}
		return this.days[day];
	}
};

/** Next slot after `last`: same length, starting when it ends (same venue). */
function tts_next_slot(last) {
	if (!(last && last.from_time && last.to_time)) return { ...TTS_DEFAULT_SLOT };
	const length = moment(last.to_time, "HH:mm:ss").diff(moment(last.from_time, "HH:mm:ss"), "minutes");
	const from = moment(last.to_time, "HH:mm:ss");
	const to = from.clone().add(length, "minutes");
	if (length <= 0 || !to.isSame(from, "day")) return { ...TTS_DEFAULT_SLOT };
	return { from_time: from.format("HH:mm:ss"), to_time: to.format("HH:mm:ss"), venue: last.venue || "" };
}

function tts_overlap(slots) {
	return slots.find((a, i) => slots.some((b, j) => j > i && a.day === b.day && a.from_time < b.to_time && b.from_time < a.to_time));
}

function tts_duration(from_t, to_t) {
	if (!from_t || !to_t) return "";
	const diff = moment(to_t, "HH:mm:ss").diff(moment(from_t, "HH:mm:ss"), "minutes");
	if (diff <= 0) return "";
	const h = Math.floor(diff / 60), m = diff % 60;
	return h && m ? `${h}h ${m}m` : h ? `${h}h` : `${m}m`;
}

function tts_icon(name) {
	const paths = {
		plus: `<line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line>`,
		x: `<line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line>`,
		copy: `<rect x="9" y="9" width="13" height="13" rx="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>`,
	};
	return `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">${paths[name]}</svg>`;
}

function tts_add_style() {
	if (document.getElementById("tts-style")) return;
	$(`<style id="tts-style">
		.tts {
			--tts-brand: #7a1030; --tts-brand-tint: #fbf1f4; --tts-brand-text: #7a1030; --tts-ring: #efcdd8;
		}
		[data-theme="dark"] .tts {
			--tts-brand: #9c1f45; --tts-brand-tint: rgba(236, 130, 160, 0.10); --tts-brand-text: #f2a7bc; --tts-ring: rgba(236, 130, 160, 0.30);
		}
		.tts-help { font-size: 13px; color: var(--text-muted); margin: 0 0 12px; }
		.tts-chips-bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
		.tts-chips-label { font-size: 13px; font-weight: 500; color: var(--text-color); }
		.tts-chips {
			display: inline-flex; flex-wrap: wrap; gap: 3px; padding: 3px; border-radius: 9px;
			background: var(--control-bg); border: 1px solid var(--border-color);
		}
		.tts-chip {
			border: none; background: transparent; padding: 6px 14px; border-radius: 6px; cursor: pointer;
			font-size: 13px; font-weight: 500; color: var(--text-muted); transition: background 0.15s, color 0.15s;
		}
		.tts-chip:hover:not(:disabled) { color: var(--text-color); background: var(--fg-color, #fff); }
		.tts-chip.active { background: var(--tts-brand); color: #fff; font-weight: 600; }
		.tts-chip:disabled { opacity: 0.4; cursor: not-allowed; text-decoration: line-through; }
		.tts-chip:focus-visible, .tts-link-btn:focus-visible, .tts-icon-btn:focus-visible {
			outline: 2px solid var(--tts-brand); outline-offset: 1px;
		}
		.tts-days { display: flex; flex-direction: column; gap: 10px; }
		.tts-day { border: 1px solid var(--border-color); border-radius: 10px; padding: 12px 14px; }
		.tts-day-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
		.tts-day-title { font-size: 13px; font-weight: 600; color: var(--text-color); }
		.tts-day-actions { display: flex; gap: 6px; }
		.tts-slots { display: flex; flex-direction: column; gap: 8px; }
		.tts-slot { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
		.tts-time {
			height: 32px; width: 124px; padding: 4px 8px; font-size: 13px; border-radius: 7px;
			border: 1px solid var(--border-color); background: var(--control-bg); color: var(--text-color);
		}
		.tts-time:focus { outline: none; border-color: var(--tts-brand); box-shadow: 0 0 0 2px var(--tts-ring); }
		.tts-arrow { color: var(--text-muted); }
		.tts-duration {
			flex-shrink: 0; min-width: 52px; text-align: center; padding: 3px 8px; border-radius: 6px;
			font-size: 12px; font-weight: 500; color: var(--text-muted); background: var(--control-bg);
		}
		.tts-venue { flex: 1 1 200px; min-width: 180px; max-width: 300px; }
		.tts-venue .form-group { margin: 0 !important; }
		.tts-venue input { height: 32px !important; font-size: 13px !important; border-radius: 7px !important; }
		.tts-link-btn {
			display: inline-flex; align-items: center; gap: 4px; padding: 3px 6px; border: none; border-radius: 6px;
			background: transparent; color: var(--tts-brand-text); font-size: 12px; font-weight: 500; cursor: pointer;
		}
		.tts-link-btn:hover { background: var(--tts-brand-tint); }
		.tts-icon-btn {
			flex-shrink: 0; width: 28px; height: 28px; display: inline-flex; align-items: center; justify-content: center;
			border: none; border-radius: 6px; background: transparent; color: var(--text-muted); cursor: pointer;
		}
		.tts-icon-btn:hover:not(:disabled) { background: var(--red-50, #fee2e2); color: var(--red-600, #dc2626); }
		.tts-icon-btn:disabled { opacity: 0.3; cursor: not-allowed; }
		.tts-empty {
			padding: 20px; text-align: center; font-size: 13px; color: var(--text-muted);
			border: 1px dashed var(--border-color); border-radius: 9px;
		}
		.tts-note:empty { display: none; }
		.tts-note { margin-top: 10px; }
		.tts-note .tts-warn {
			padding: 8px 12px; border-radius: 8px; font-size: 13px;
			background: var(--yellow-50, #fffbeb); color: var(--yellow-800, #92400e); border: 1px solid var(--yellow-200, #fde68a);
		}
		@media (max-width: 640px) {
			.tts-venue { flex-basis: 100%; max-width: none; }
		}
	</style>`).appendTo("head");
}
