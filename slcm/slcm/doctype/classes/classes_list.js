// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.provide("slcm.classes");

frappe.listview_settings["Classes"] = {
	onload(listview) {
		if (frappe.model.can_create("Time Table")) {
			listview.page.add_inner_button(
				__("Combine Class"),
				() => slcm.classes.open_combine_class(listview.get_checked_items(true), listview),
				__("Action")
			);
			listview.page.add_inner_button(
				__("Bulk Time Table"),
				() => new BulkTimeTableDialog(listview.get_checked_items(true)).show(),
				__("Action")
			);
			add_bulk_tt_style();
		}
		if (frappe.model.can_get_report("Classes")) {
			listview.page.add_inner_button(
				__("Student Changes Report"),
				() => frappe.set_route("query-report", "Class Student Changes"),
				__("Action")
			);
		}
	},
};

/* --------------------------------------------------------------------
   Bulk Time Table: creates recurring sessions for one Class, with one or
   more time slots per day, an optional venue per slot, and a preview.
-------------------------------------------------------------------- */
const BTT_METHOD = "slcm.slcm.doctype.time_table.bulk_schedule";
const BTT_DAYS = [
	{ key: "Monday", short: "Mon" },
	{ key: "Tuesday", short: "Tue" },
	{ key: "Wednesday", short: "Wed" },
	{ key: "Thursday", short: "Thu" },
	{ key: "Friday", short: "Fri" },
	{ key: "Saturday", short: "Sat" },
	{ key: "Sunday", short: "Sun" },
];
const BTT_OFF_DAYS = ["Sunday"]; // Institutional default weekly off
const BTT_DEFAULT_SLOT = { from_time: "09:00:00", to_time: "10:00:00", venue: "" };

class BulkTimeTableDialog {
	constructor(class_names) {
		this.classes = [];
		this.days = {};
		this.common_slots = [{ ...BTT_DEFAULT_SLOT }];
		this.skip = { skip_holidays: 1, skip_exams: 1, skip_others: 0 };
		this.view = "config"; // "config" | "review"
		this.plan = null;
		this.args = null;
		this.busy = false;

		this.make();
		this.prefill_class(class_names || []);
		this.set_default_day();
	}

	prefill_class(class_names) {
		// One class per run: a single ticked class is used, several are ignored
		if (class_names.length === 1) {
			this.set_class(class_names[0]);
		} else if (class_names.length > 1) {
			frappe.show_alert({
				message: __("Bulk Time Table schedules one class at a time. Select the class to schedule."),
				indicator: "orange",
			});
		}
	}

	show() {
		this.dialog.show();
	}

	make() {
		const me = this;
		this.dialog = new frappe.ui.Dialog({
			title: __("Bulk Time Table"),
			size: "extra-large",
			fields: [
				{ fieldname: "steps_html", fieldtype: "HTML" },

				// Step 1: Setup sections with proper Frappe Section Breaks & Column Breaks
				{ fieldtype: "Section Break", fieldname: "sb_classes", label: __("Class") },
				{ fieldname: "classes_html", fieldtype: "HTML" },

				{ fieldtype: "Section Break", fieldname: "sb_schedule", label: __("Date & Recurrence") },
				{
					fieldname: "start_date",
					fieldtype: "Date",
					label: __("Start Date"),
					reqd: 1,
					default: frappe.datetime.get_today(),
					description: __("Date of the first session."),
					onchange: () => {
						me.set_default_day();
						me.update_footer_summary();
					},
				},
				{ fieldtype: "Column Break", fieldname: "cb_repeat" },
				{
					fieldname: "repeat",
					fieldtype: "Select",
					label: __("Repeat Frequency"),
					options: ["Weekly", "Daily", "Monthly", "Never"].join("\n"),
					default: "Weekly",
					onchange: () => {
						me.render_slots();
						me.update_footer_summary();
					},
				},
				{ fieldtype: "Column Break", fieldname: "cb_till" },
				{
					fieldname: "repeats_till",
					fieldtype: "Date",
					label: __("Repeats Till"),
					depends_on: "eval:doc.repeat != 'Never'",
					mandatory_depends_on: "eval:doc.repeat != 'Never'",
					description: __("Defaulted to the Academic Term end."),
					onchange: () => me.update_footer_summary(),
				},

				{ fieldtype: "Section Break", fieldname: "sb_slots", label: __("Time Slots & Schedule") },
				{ fieldname: "slots_html", fieldtype: "HTML" },

				{ fieldtype: "Section Break", fieldname: "sb_skip", label: __("Calendar Exclusions") },
				{
					fieldname: "skip_holidays",
					fieldtype: "Check",
					label: __("Holidays & Weekly Offs"),
					default: 1,
					description: __("Skip institutional holidays and Sundays (untick to schedule make-up sessions)."),
					onchange: () => {
						me.skip.skip_holidays = cint(me.dialog.get_value("skip_holidays"));
						me.render_slots();
					},
				},
				{ fieldtype: "Column Break", fieldname: "cb_skip_exams" },
				{
					fieldname: "skip_exams",
					fieldtype: "Check",
					label: __("Exam Periods"),
					default: 1,
					description: __("Skip scheduled exam periods marked in the Institutional Calendar."),
					onchange: () => {
						me.skip.skip_exams = cint(me.dialog.get_value("skip_exams"));
					},
				},
				{ fieldtype: "Column Break", fieldname: "cb_skip_others" },
				{
					fieldname: "skip_others",
					fieldtype: "Check",
					label: __("Events & Other Days"),
					default: 0,
					description: __("Skip orientation, university events, and special non-teaching days."),
					onchange: () => {
						me.skip.skip_others = cint(me.dialog.get_value("skip_others"));
					},
				},

				// Step 2: Review & Create
				{ fieldtype: "Section Break", fieldname: "sb_review", label: __("Schedule Preview") },
				{ fieldname: "preview_html", fieldtype: "HTML" },
			],
		});

		const $w = this.dialog.$wrapper.addClass("btt-dialog");

		// Footer live summary
		this.dialog.footer.removeClass("hide");
		this.$footer_summary = $(`<div class="btt-footer-summary" aria-live="polite"></div>`).prependTo(this.dialog.footer);

		// Busy guard & Esc back to Setup
		const hide = this.dialog.hide.bind(this.dialog);
		this.dialog.hide = (...args) => (this.busy ? slcm.dialog?.nudge_busy?.(this.dialog) : hide(...args));
		$w.on("hide.bs.modal", (e) => {
			if (this.busy) {
				e.preventDefault();
				slcm.dialog?.nudge_busy?.(this.dialog);
			}
		});
		slcm.dialog?.back_on_escape?.(this.dialog, () => {
			if (this.view === "config" || this.busy) return false;
			this.set_view("config");
			return true;
		});

		// Stepper navigation
		$w.on("click", ".btt-step-nav-btn", (e) => {
			const target = $(e.currentTarget).attr("data-view");
			if (target === "config") {
				this.set_view("config");
			} else if (target === "review" && this.plan) {
				this.set_view("review");
			}
		});

		// Classes events
		$w.on("click", ".btt-pick-class", () => this.pick_class());
		$w.on("click", ".btt-remove-class", () => this.clear_class());

		// Schedule & Slots events
		$w.on("click", ".btt-day-chip:not(.disabled)", (e) => this.toggle_day($(e.currentTarget).attr("data-day")));
		$w.on("change", ".btt-slot-time", (e) => this.on_slot_time_change(e.currentTarget));
		$w.on("click", ".btt-add-slot", (e) => this.add_slot($(e.currentTarget).attr("data-day") || null));
		$w.on("click", ".btt-remove-slot", (e) =>
			this.remove_slot($(e.currentTarget).attr("data-day") || null, cint($(e.currentTarget).attr("data-idx"))));
		$w.on("click", ".btt-copy-slots", (e) => this.copy_slots_to_all($(e.currentTarget).attr("data-day")));

		// Review filter events
		$w.on("click", ".btt-filter-pill", (e) => this.render_session_list($(e.currentTarget).attr("data-filter")));

		// Initialize UI
		this.render_top_header();
		this.render_classes();
		this.render_slots();
		this.set_view("config");
	}

	/* ---------- Navigation & Mode ---------- */

	set_view(view) {
		this.view = view;
		const is_config = view === "config";

		["sb_classes", "sb_schedule", "sb_slots", "sb_skip"].forEach((s) => {
			$(this.dialog.fields_dict[s].wrapper).toggle(is_config);
		});
		$(this.dialog.fields_dict.sb_review.wrapper).toggle(!is_config);

		this.render_top_header();
		this.dialog.$wrapper.find(".modal-body").scrollTop(0);

		if (is_config) {
			this.set_actions(
				__("Preview Schedule") + " →",
				() => this.preview(),
				__("Cancel"),
				() => this.dialog.hide()
			);
		} else {
			const { summary } = this.plan || {};
			const can_create = summary && summary.create && summary.create <= summary.max_sessions;
			const primary_label = can_create
				? __("Create {0} {1}", [summary.create, summary.create === 1 ? __("Session") : __("Sessions")])
				: __("Nothing to Create");

			this.set_actions(
				primary_label,
				() => this.create(),
				"← " + __("Back to Setup"),
				() => this.set_view("config")
			);
			this.toggle_primary(Boolean(can_create));
		}
		this.update_footer_summary();
	}

	set_actions(primary_label, primary, secondary_label, secondary) {
		this.dialog.footer.removeClass("hide");
		this.dialog.get_primary_btn().removeClass("hide disabled").prop("disabled", false)
			.text(primary_label).off("click").on("click", primary);
		this.dialog.get_secondary_btn().removeClass("hide").text(secondary_label).off("click").on("click", secondary);
	}

	toggle_primary(enabled) {
		this.dialog.get_primary_btn().prop("disabled", !enabled).toggleClass("disabled", !enabled);
	}

	render_top_header() {
		const is_config = this.view === "config";
		const cls = this.classes[0];
		const pill = cls
			? `<span class="btt-ctx-pill ready" title="${frappe.utils.escape_html(cls.course_name || "")}">${frappe.utils.escape_html(cls.class_name)}</span>`
			: `<span class="btt-ctx-pill">${__("No class selected")}</span>`;

		this.dialog.fields_dict.steps_html.$wrapper.html(`
			<div class="btt-steps-bar" role="navigation" aria-label="${__("Bulk Time Table Steps")}">
				<div class="btt-steps">
					<button type="button" class="btt-step btt-step-nav-btn ${is_config ? "active" : "done"}" data-view="config" ${is_config ? 'aria-current="step"' : ""}>
						<span class="btt-step-no">${is_config ? "1" : "✓"}</span>
						<span class="btt-step-label">${__("Schedule Setup")}</span>
					</button>
					<span class="btt-step-line" aria-hidden="true"></span>
					<button type="button" class="btt-step btt-step-nav-btn ${!is_config ? "active" : ""}" data-view="review" ${!this.plan ? "disabled" : ""} ${!is_config ? 'aria-current="step"' : ""}>
						<span class="btt-step-no">2</span>
						<span class="btt-step-label">${__("Review & Create")}</span>
					</button>
				</div>
				<div class="btt-context-badges">${pill}</div>
			</div>
		`);
	}

	get_start_date() {
		return this.dialog.get_value("start_date") || "";
	}
	get_repeat() {
		return this.dialog.get_value("repeat") || "Weekly";
	}
	get_repeats_till() {
		return this.dialog.get_value("repeats_till") || "";
	}
	set_repeats_till(val) {
		this.dialog.set_value("repeats_till", val);
	}

	update_footer_summary() {
		const $summary = this.$footer_summary || this.dialog.$wrapper.find(".btt-footer-summary");
		if (!$summary.length) return;

		if (this.view === "review") {
			const { summary } = this.plan || {};
			if (summary) {
				$summary.html(`
					<span class="btt-summary-chip btt-chip-success">
						<b>${summary.create}</b> ${__("sessions to create")}
					</span>
					${summary.warnings ? `<span class="btt-summary-chip btt-chip-warning"><b>${summary.warnings}</b> ${__("with warnings")}</span>` : ""}
					${summary.skipped ? `<span class="btt-summary-chip btt-chip-muted"><b>${summary.skipped}</b> ${__("skipped")}</span>` : ""}
				`);
			}
			return;
		}

		const cls = this.classes[0];
		const repeat = this.get_repeat();
		const start = this.get_start_date();
		const till = this.get_repeats_till();

		const days = this.selected_days();
		let total_slots = 0;
		if (repeat === "Weekly") {
			days.forEach((d) => (total_slots += (this.days[d]?.slots || []).length));
		} else {
			total_slots = this.common_slots.length;
		}

		const parts = [];
		parts.push(cls ? `<b>${frappe.utils.escape_html(cls.class_name)}</b>` : __("No class selected"));
		if (repeat === "Weekly") {
			parts.push(`<b>${days.length}</b> ${days.length === 1 ? __("day") : __("days")}/wk · ${total_slots} ${total_slots === 1 ? __("slot") : __("slots")}`);
		} else if (repeat !== "Never") {
			parts.push(`<b>${__(repeat)}</b> (${total_slots} slots)`);
		} else {
			parts.push(__("One-time"));
		}

		if (start) {
			const start_fmt = frappe.datetime.str_to_user(start);
			if (repeat !== "Never" && till) {
				parts.push(`${start_fmt} → ${frappe.datetime.str_to_user(till)}`);
			} else {
				parts.push(start_fmt);
			}
		}

		$summary.html(parts.join(" · "));
	}

	/* ---------- Step 1: Class ---------- */

	pick_class() {
		const current = this.classes[0];
		new BttClassPicker({
			single: true,
			current: current?.class_name,
			default_term: current?.academic_term || "",
			on_add: (names) => this.set_class(names[0]),
		}).show();
	}

	set_class(name) {
		if (!name || this.classes[0]?.class_name === name) return;
		Promise.all([
			frappe.model.with_doctype("Class Faculty"),
			frappe.db.get_value("Classes", name, ["name", "course_name", "course", "section", "group_name", "academic_term"]),
			frappe.db.get_list("Class Faculty", {
				parent_doctype: "Classes",
				filters: { parent: name, parenttype: "Classes" },
				fields: ["faculty", "faculty_name", "idx"],
				order_by: "idx asc",
				limit: 0,
			}),
		]).then(([_, r, faculty_rows]) => {
			const c = r?.message;
			if (!c?.name) return;
			const faculty = [];
			faculty_rows.forEach((f) => {
				if (!f.faculty) return;
				const fid = String(f.faculty);
				if (f.faculty_name) frappe.utils.add_link_title("Faculty", fid, f.faculty_name);
				if (!faculty.includes(fid)) faculty.push(fid);
			});
			// A new class may sit in another term, so its end date wins
			const term_changed = this.classes[0]?.academic_term !== c.academic_term;
			this.classes = [{
				class_name: c.name,
				course_name: c.course_name || c.course,
				group: c.section || c.group_name || "",
				academic_term: c.academic_term,
				faculty,
			}];
			if (term_changed) this.set_repeats_till("");
			this.refresh_class();
			this.default_repeats_till();
		});
	}

	clear_class() {
		this.classes = [];
		this.refresh_class();
	}

	refresh_class() {
		this.render_top_header();
		this.render_classes();
		this.update_footer_summary();
	}

	default_repeats_till() {
		// Term end of the class, used only if it isn't before the Start Date
		// (an old term would give an impossible range)
		const term = this.classes[0]?.academic_term;
		if (!term || this.get_repeats_till()) return;
		frappe.db.get_value("Academic Term", term, "term_end_date").then((r) => {
			const end = r?.message?.term_end_date;
			const start = this.get_start_date();
			if (!end || this.get_repeats_till() || (start && end < start)) return;
			this.set_repeats_till(end);
			this.update_footer_summary();
		});
	}

	render_classes() {
		const $area = this.dialog.fields_dict.classes_html.$wrapper;
		const c = this.classes[0];
		if (!c) {
			$area.html(this.empty_class_html());
			return;
		}
		$area.html(this.class_card_html(c));
		btt_faculty_multiselect_control($area.find('[data-field="faculty"]'), c.faculty, (ids) => {
			c.faculty = ids;
		});
	}

	empty_class_html() {
		return `
			<button type="button" class="btt-class-empty btt-pick-class">
				<span class="btt-class-empty-icon" aria-hidden="true">
					<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
				</span>
				<span class="btt-class-empty-text">
					<span class="btt-empty-title">${__("Select a class")}</span>
					<span class="btt-empty-desc">${__("Search by course or class ID. A class ticked in the list opens here directly.")}</span>
				</span>
			</button>
		`;
	}

	class_card_html(c) {
		const esc = frappe.utils.escape_html;
		return `
			<div class="btt-class-card">
				<div class="btt-class-card-main">
					<div class="btt-class-course-title">${esc(c.course_name || __("Untitled Course"))}</div>
					<div class="btt-class-meta-row">
						<span class="btt-code-pill">${esc(c.class_name)}</span>
						${c.group ? `<span class="btt-section-badge">${__("Sec")} ${esc(c.group)}</span>` : ""}
						${c.academic_term ? `<span class="btt-class-term">${esc(c.academic_term)}</span>` : ""}
					</div>
				</div>
				<div class="btt-class-card-actions">
					<button type="button" class="btn btn-xs btn-default btt-pick-class">${__("Change")}</button>
					<button type="button" class="btt-icon-btn btt-remove-class" aria-label="${__("Remove {0}", [esc(c.class_name)])}" title="${__("Remove class")}">
						<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
					</button>
				</div>
				<div class="btt-class-card-faculty">
					<label class="btt-field-label">${__("Faculty")}</label>
					<div data-field="faculty"></div>
				</div>
			</div>
		`;
	}

	/* ---------- Step 2: Time Slots ---------- */

	is_weekly() {
		return this.get_repeat() === "Weekly";
	}

	off_days() {
		return this.skip.skip_holidays ? BTT_OFF_DAYS : [];
	}

	selected_days() {
		const off = this.off_days();
		return BTT_DAYS.filter((d) => !off.includes(d.key) && this.days[d.key]?.selected).map((d) => d.key);
	}

	slots_for(day) {
		return day ? this.get_day(day).slots : this.common_slots;
	}

	set_default_day() {
		if (!this.dialog) return;
		const start = this.get_start_date();
		if (start && !Object.values(this.days).some((d) => d.selected)) {
			const day = moment(start).format("dddd");
			if (!this.off_days().includes(day)) {
				this.get_day(day).selected = true;
			}
		}
		this.render_slots();
		this.update_footer_summary();
	}

	get_day(day) {
		if (!this.days[day]) {
			const template = this.selected_days().map((d) => this.days[d].slots)[0] || [BTT_DEFAULT_SLOT];
			this.days[day] = { selected: false, slots: template.map((s) => ({ ...s })) };
		}
		return this.days[day];
	}

	toggle_day(day) {
		const d = this.get_day(day);
		d.selected = !d.selected;
		this.render_slots();
		this.update_footer_summary();
	}

	add_slot(day) {
		const slots = this.slots_for(day);
		const last = slots[slots.length - 1];
		let slot = { ...BTT_DEFAULT_SLOT };
		if (last && last.from_time && last.to_time) {
			const length = moment(last.to_time, "HH:mm:ss").diff(moment(last.from_time, "HH:mm:ss"), "minutes");
			const from = moment(last.to_time, "HH:mm:ss");
			const to = from.clone().add(length, "minutes");
			if (length > 0 && to.isSame(from, "day")) {
				slot = { from_time: from.format("HH:mm:ss"), to_time: to.format("HH:mm:ss"), venue: last.venue || "" };
			}
		}
		slots.push(slot);
		this.render_slots();
		this.update_footer_summary();
	}

	remove_slot(day, idx) {
		const slots = this.slots_for(day);
		if (slots.length <= 1) return;
		slots.splice(idx, 1);
		this.render_slots();
		this.update_footer_summary();
	}

	copy_slots_to_all(source) {
		const slots = this.get_day(source).slots;
		this.selected_days().forEach((day) => {
			if (day !== source) this.days[day].slots = slots.map((s) => ({ ...s }));
		});
		this.render_slots();
		this.update_footer_summary();
		frappe.show_alert({
			message: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right:6px;vertical-align:-2px;"><polyline points="20 6 9 17 4 12"></polyline></svg> ${__("Copied {0}'s slots to all active days", [__(source)])}`,
			indicator: "green",
		});
	}

	on_slot_time_change(input) {
		const $input = $(input);
		const slot = this.slots_for($input.attr("data-day") || null)[cint($input.attr("data-idx"))];
		if (slot) {
			slot[$input.attr("data-field")] = input.value ? `${input.value}:00` : "";
			const $row = $input.closest(".btt-slot-item");
			const from = $row.find('[data-field="from_time"]').val();
			const to = $row.find('[data-field="to_time"]').val();
			const dur = btt_calc_duration(from ? `${from}:00` : "", to ? `${to}:00` : "");
			$row.find(".btt-duration-badge").text(dur || "–");
			this.update_footer_summary();
		}
	}

	slot_list_html(day) {
		const slots = this.slots_for(day);
		const key = day || "";
		return slots
			.map((s, idx) => {
				const dur = btt_calc_duration(s.from_time, s.to_time);
				return `
					<div class="btt-slot-item">
						<div class="btt-slot-time-group">
							<div class="btt-time-input-wrap">
								<svg class="btt-time-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
								<input type="time" class="btt-time-input btt-slot-time" data-day="${key}" data-idx="${idx}" data-field="from_time"
									value="${(s.from_time || "").slice(0, 5)}" aria-label="${__("Start Time")}">
							</div>
							<span class="btt-slot-arrow">→</span>
							<div class="btt-time-input-wrap">
								<svg class="btt-time-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
								<input type="time" class="btt-time-input btt-slot-time" data-day="${key}" data-idx="${idx}" data-field="to_time"
									value="${(s.to_time || "").slice(0, 5)}" aria-label="${__("End Time")}">
							</div>
							<span class="btt-duration-badge">${dur || "–"}</span>
						</div>
						<div class="btt-slot-venue-wrap" data-day="${key}" data-idx="${idx}"></div>
						<button type="button" class="btt-icon-btn btt-remove-slot" data-day="${key}" data-idx="${idx}"
							title="${__("Remove slot")}" ${slots.length <= 1 ? "disabled" : ""}>
							<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
						</button>
					</div>
				`;
			})
			.join("");
	}

	day_block_html(day, label) {
		const can_copy = day && this.selected_days().length > 1;
		return `
			<div class="btt-day-card">
				<div class="btt-day-card-head">
					<div class="btt-day-title-pill">
						<span class="btt-day-dot"></span>
						<span class="btt-day-title">${label}</span>
					</div>
					<div class="btt-day-card-actions">
						<button type="button" class="btn btn-xs btt-link-btn btt-add-slot" data-day="${day || ""}">
							<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
							${__("Add Slot")}
						</button>
						${can_copy
				? `<button type="button" class="btn btn-xs btt-link-btn btt-copy-slots" data-day="${day}">
									<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
									${__("Copy to all active days")}
								</button>`
				: ""
			}
					</div>
				</div>
				<div class="btt-day-slots-list">${this.slot_list_html(day)}</div>
			</div>
		`;
	}

	render_slots() {
		if (!this.dialog) return;
		const $area = this.dialog.fields_dict.slots_html.$wrapper;

		let body = "";
		if (this.is_weekly()) {
			const off = this.off_days();
			const chips = BTT_DAYS.map((d) => {
				const disabled = off.includes(d.key);
				const active = !disabled && this.days[d.key]?.selected;
				return `
					<button type="button" class="btt-day-chip ${active ? "active" : ""} ${disabled ? "disabled" : ""}"
						data-day="${d.key}" title="${disabled ? __("Weekly off - untick 'Holidays & Weekly Offs' below to enable") : __(d.key)}">
						<span class="btt-chip-dot"></span>
						<span class="btt-chip-text">${__(d.short)}</span>
					</button>
				`;
			}).join("");

			const days = this.selected_days();
			body = `
				<div class="btt-day-chips-bar">
					<div class="btt-day-chips-label">${__("Select weekdays:")}</div>
					<div class="btt-day-chips-group">${chips}</div>
				</div>
				<div class="btt-days-container">
					${days.map((day) => this.day_block_html(day, __(day))).join("") ||
				`<div class="btt-empty-day-state">
							<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>
							<span>${__("Select one or more weekdays above to set class times.")}</span>
						</div>`
				}
				</div>
			`;
		} else {
			body = `
				<div class="btt-days-container">
					${this.day_block_html(null, __("Recurring Session Time"))}
				</div>
			`;
		}

		$area.html(`
			<div class="btt-slots-toolbar">
				<span class="btt-toolbar-help">${__("Add one or more time slots per day. Venue is optional for each slot.")}</span>
			</div>
			${body}
		`);

		$area.find(".btt-slot-venue-wrap").each((_, el) => {
			const slot = this.slots_for($(el).attr("data-day") || null)[cint($(el).attr("data-idx"))];
			btt_link_control($(el), "Venue Master", __("Venue (optional)"), slot.venue, (v) => (slot.venue = v), { is_active: 1 });
		});
	}

	/* ---------- Step 4: Review & Preview ---------- */

	get_args() {
		const classes = this.classes.map((c) => ({
			class_name: c.class_name,
			faculty: c.faculty || [],
			instructor: (c.faculty && c.faculty[0]) || "",
		}));
		if (!classes.length) {
			frappe.msgprint(__("Please select a Class."));
			return null;
		}

		const start_date = this.get_start_date();
		if (!start_date) {
			frappe.msgprint(__("Please select the Start Date."));
			return null;
		}

		const repeat = this.get_repeat();
		let repeats_till = this.get_repeats_till();
		if (repeat !== "Never") {
			if (!repeats_till) {
				frappe.msgprint(__("Please select the Repeats Till date."));
				return null;
			}
			if (repeats_till < start_date) {
				frappe.msgprint(__("Repeats Till cannot be before the Start Date."));
				return null;
			}
		} else {
			repeats_till = null;
		}

		let slots = [];
		if (repeat === "Weekly") {
			this.selected_days().forEach((day) => this.days[day].slots.forEach((s) => slots.push({ day, ...s })));
			if (!slots.length) {
				frappe.msgprint(__("Please select at least one weekday."));
				return null;
			}
		} else {
			slots = this.common_slots.map((s) => ({ ...s, day: null }));
		}

		if (slots.some((s) => !s.from_time || !s.to_time)) {
			frappe.msgprint(__("Please provide valid start and end times for all slots."));
			return null;
		}
		return {
			classes,
			start_date,
			repeat,
			repeats_till,
			slots,
			...this.skip,
		};
	}

	preview() {
		if (this.busy) return;
		const args = this.get_args();
		if (!args) return;
		this.busy = true;

		const run = slcm.dialog?.run_busy
			? slcm.dialog.run_busy(
				this.dialog,
				__("Checking calendar holidays and conflicts..."),
				() => frappe.call({ method: `${BTT_METHOD}.preview_bulk_schedule`, args: { args } }),
				{ note: false }
			)
			: frappe.call({
				method: `${BTT_METHOD}.preview_bulk_schedule`,
				args: { args },
				freeze: true,
				freeze_message: __("Checking calendar holidays and conflicts..."),
			}).then((r) => (r && r.message) || null);

		run.then((plan) => {
			this.busy = false;
			if (!plan) return;
			this.args = args;
			this.plan = plan;
			this.render_preview();
			this.set_view("review");
		});
	}

	render_preview() {
		const { summary, classes } = this.plan;
		const esc = frappe.utils.escape_html;

		const class_rows = classes
			.map(
				(c) => `
				<tr>
					<td>
						<div class="btt-class-course-title">${esc(c.course || "")}</div>
						<div class="btt-class-meta-row">
							<span class="btt-code-pill">${esc(c.class_name)}</span>
							${c.group ? `<span class="btt-section-badge">${esc(c.group)}</span>` : ""}
						</div>
					</td>
					<td>${esc(c.faculty_name || "–")}</td>
					<td>${esc(c.venue || "–")}</td>
					<td class="text-right"><span class="btt-stat-badge success">${c.create}</span></td>
					<td class="text-right">${c.warnings ? `<span class="btt-stat-badge warning">${c.warnings}</span>` : "–"}</td>
					<td class="text-right">${c.skipped ? `<span class="btt-stat-badge muted">${c.skipped}</span>` : "–"}</td>
				</tr>
			`
			)
			.join("");

		this.dialog.fields_dict.preview_html.$wrapper.html(`
			${this.preview_overview_html(summary, classes[0])}
			${this.preview_alerts_html(summary)}

			<div class="btt-card">
				<div class="btt-card-head">
					<div class="btt-card-head-left">
						<div>
							<div class="btt-card-title">${__("Week Preview")}</div>
							<div class="btt-card-desc">${__("How the sessions fall in a week. Nothing is saved until you create.")}</div>
						</div>
					</div>
				</div>
				<div class="btt-week-preview"></div>
			</div>

			<div class="btt-card mt-3">
				<div class="btt-card-head">
					<div class="btt-card-head-left">
						<div class="btt-card-title">${__("Class Breakdown")}</div>
					</div>
				</div>
				<div class="btt-card-body" style="padding:0;">
					<table class="btt-data-table">
						<thead>
							<tr>
								<th>${__("Class & Course")}</th>
								<th>${__("Faculty")}</th>
								<th>${__("Venue")}</th>
								<th class="text-right">${__("To Create")}</th>
								<th class="text-right">${__("Warnings")}</th>
								<th class="text-right">${__("Skipped")}</th>
							</tr>
						</thead>
						<tbody>${class_rows}</tbody>
					</table>
				</div>
			</div>

			<div class="btt-card mt-3">
				<div class="btt-card-head">
					<div class="btt-card-head-left">
						<div class="btt-card-title">${__("Generated Session Calendar")}</div>
						<div class="btt-card-desc">${__("Inspect individual dates, slots, and conflict reasons.")}</div>
					</div>
					<div class="btt-card-head-right">
						<div class="btt-filter-tabs">
							<button type="button" class="btt-filter-pill" data-filter="all">${__("All")} <span>${this.plan.sessions.length}</span></button>
							<button type="button" class="btt-filter-pill" data-filter="create">${__("To Create")} <span>${summary.create}</span></button>
							<button type="button" class="btt-filter-pill" data-filter="warning">${__("Warnings")} <span>${summary.warnings}</span></button>
							<button type="button" class="btt-filter-pill" data-filter="skipped">${__("Skipped")} <span>${summary.skipped}</span></button>
						</div>
					</div>
				</div>
				<div class="btt-card-body btt-session-explorer-body" style="padding:0;">
					<div class="btt-session-table-scroll"></div>
				</div>
			</div>
		`);

		new slcm.classes.BttWeekPreview({
			$wrapper: this.dialog.$wrapper.find(".btt-week-preview"),
			sessions: this.plan.sessions,
			start_date: summary.start_date,
			end_date: summary.end_date,
		});
		this.render_session_list(summary.skipped ? "skipped" : "create");
	}

	preview_overview_html(summary, cls) {
		const esc = frappe.utils.escape_html;
		const range =
			summary.repeat === "Never"
				? frappe.datetime.str_to_user(summary.start_date)
				: `${frappe.datetime.str_to_user(summary.start_date)} → ${frappe.datetime.str_to_user(summary.end_date)}`;
		const repeat_label = summary.repeat === "Never" ? __("One-time") : __(summary.repeat);
		const stat = (num, label, tone) => `
			<div class="btt-ov-stat ${tone || ""}">
				<div class="btt-ov-num">${num}</div>
				<div class="btt-ov-label">${label}</div>
			</div>`;

		return `
			<div class="btt-overview">
				<div class="btt-ov-info">
					<div class="btt-overview-title">${esc(cls?.course || cls?.class_name || "")}</div>
					<div class="btt-overview-range">
						${cls ? `<span class="btt-code-pill">${esc(cls.class_name)}</span>` : ""}
						<span>${repeat_label} · ${range}</span>
					</div>
				</div>
				<div class="btt-ov-stats">
					${stat(summary.create, __("To create"), "primary")}
					${stat(summary.warnings, __("Warnings"), summary.warnings ? "warning" : "")}
					${stat(summary.skipped, __("Skipped"), "")}
				</div>
			</div>
		`;
	}

	preview_alerts_html(summary) {
		const alerts = [];
		if (summary.create > summary.max_sessions) {
			alerts.push(`<div class="btt-alert danger" role="alert">
				<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
				<span>${__("This run would generate {0} sessions; system limit is {1}. Please shorten the date range.", [summary.create, summary.max_sessions])}</span>
			</div>`);
		}
		if (!summary.create) {
			alerts.push(`<div class="btt-alert danger" role="alert">
				<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
				<span>${__("Every date was skipped. Go back to setup and change the dates, slots or exclusions.")}</span>
			</div>`);
		}
		if (summary.warnings) {
			alerts.push(`<div class="btt-alert warning">
				<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>
				<span>${__("Some sessions have warnings (e.g. faculty teaching another class at the same time, or a non-teaching day). They will still be created, but flagged.")}</span>
			</div>`);
		}
		return alerts.length ? `<div class="btt-alerts">${alerts.join("")}</div>` : "";
	}

	render_session_list(filter) {
		const esc = frappe.utils.escape_html;
		const match = {
			all: () => true,
			create: (s) => s.status !== "skipped",
			warning: (s) => s.status === "warning",
			skipped: (s) => s.status === "skipped",
		}[filter] || (() => true);

		this.dialog.$wrapper.find(".btt-filter-pill").removeClass("active");
		this.dialog.$wrapper.find(`.btt-filter-pill[data-filter="${filter}"]`).addClass("active");

		const labels = {
			ok: `<span class="btt-status-tag success"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"></polyline></svg> ${__("Create")}</span>`,
			warning: `<span class="btt-status-tag warning"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg> ${__("Warning")}</span>`,
			skipped: `<span class="btt-status-tag muted"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg> ${__("Skip")}</span>`,
		};

		const rows = this.plan.sessions.filter(match);
		const $container = this.dialog.$wrapper.find(".btt-session-table-scroll");

		if (!rows.length) {
			$container.html(`<div class="btt-empty-day-state py-4">${__("No sessions matching this filter.")}</div>`);
			return;
		}

		$container.html(`
			<table class="btt-data-table">
				<thead>
					<tr>
						<th>${__("Date & Day")}</th>
						<th>${__("Time Interval")}</th>
						<th>${__("Class")}</th>
						<th>${__("Venue")}</th>
						<th>${__("Status")}</th>
						<th>${__("Note / Reason")}</th>
					</tr>
				</thead>
				<tbody>
					${rows
				.map(
					(s) => `
						<tr>
							<td class="text-nowrap">
								<div style="font-weight:600;">${frappe.datetime.str_to_user(s.date)}</div>
								<div class="text-muted small">${__(s.weekday)}</div>
							</td>
							<td class="text-nowrap font-monospace small">${btt_time(s.from_time)} – ${btt_time(s.to_time)}</td>
							<td>
								<div class="btt-class-course-title">${esc(s.course || "")}</div>
								<div class="btt-class-meta-row"><span class="btt-code-pill">${esc(s.class_name)}</span></div>
							</td>
							<td>${esc(s.venue || "–")}</td>
							<td>${labels[s.status]}</td>
							<td class="btt-note-cell">${esc(s.reason || "–")}</td>
						</tr>
					`
				)
				.join("")}
				</tbody>
			</table>
		`);
	}

	create() {
		const { summary } = this.plan || {};
		if (this.busy || !summary || !summary.create || summary.create > summary.max_sessions) return;
		this.busy = true;
		this.toggle_primary(false);

		const run = slcm.dialog?.run_busy
			? slcm.dialog.run_busy(
				this.dialog,
				__("Generating Time Table sessions..."),
				() => frappe.call({ method: `${BTT_METHOD}.create_bulk_schedule`, args: { args: this.args } }),
				{
					phases: [{ label: "Scheduling", text: __("Creating sessions..."), unit: __("{0} of {1}"), from: 0, to: 100 }],
				}
			)
			: (bind_bulk_tt_progress(),
				frappe.call({
					method: `${BTT_METHOD}.create_bulk_schedule`,
					args: { args: this.args },
					freeze: true,
					freeze_message: __("Generating Time Table sessions..."),
				}).then((r) => (r && r.message) || null));

		run.then((res) => {
			this.busy = false;
			if (!res) {
				this.toggle_primary(true);
				return;
			}
			this.dialog.hide();

			let message = `<div style="font-size:14px;margin-bottom:8px;">${__("Successfully created <b>{0}</b> session(s) for <b>{1}</b> class(es).", [res.created, res.classes.length])}</div>`;
			if (res.skipped) {
				message += `<div class="text-muted small mb-1">• ${__("{0} date(s) skipped due to holidays or exam periods.", [res.skipped])}</div>`;
			}
			if (res.warnings) {
				message += `<div class="text-warning small">• ${__("{0} session(s) created with faculty conflict warnings.", [res.warnings])}</div>`;
			}

			frappe.msgprint({
				title: __("Time Table Generated"),
				message,
				indicator: res.warnings ? "orange" : "green",
				primary_action: {
					label: __("Open in Time Table List"),
					action: () => {
						frappe.hide_msgprint();
						frappe.route_options = { class_name: ["in", res.classes] };
						frappe.set_route("List", "Time Table");
					},
				},
			});
		});
	}
}

/* --------------------------------------------------------------------
   Helpers
-------------------------------------------------------------------- */
function btt_faculty_multiselect_control($parent, values, on_change) {
	let suppress = true;
	const control = frappe.ui.form.make_control({
		df: {
			fieldtype: "Table MultiSelect",
			options: "Class Faculty",
			fieldname: "faculty",
			placeholder: __("Add Faculty..."),
			onchange: () => {
				if (suppress) return;
				const ids = [...new Set((control.get_value() || []).map((r) => String(r.faculty || "")).filter(Boolean))];
				on_change(ids);
			},
		},
		parent: $parent,
		render_input: true,
		only_input: true,
	});
	const rows = (values || []).filter(Boolean).map((f) => ({ faculty: String(f) }));
	Promise.resolve(control.set_value(rows)).finally(() => {
		suppress = false;
	});
	return control;
}

function btt_link_control($parent, doctype, placeholder, value, on_change, filters) {
	const control = frappe.ui.form.make_control({
		df: {
			fieldtype: "Link",
			options: doctype,
			fieldname: frappe.scrub(doctype),
			placeholder,
			get_query: filters ? () => ({ filters }) : null,
			onchange: () => on_change(control.get_value() || ""),
		},
		parent: $parent,
		render_input: true,
		only_input: true,
	});
	control.set_value(value || "");
	return control;
}

function btt_date_control($parent, fieldname, placeholder, value, on_change, reqd) {
	const control = frappe.ui.form.make_control({
		df: {
			fieldtype: "Date",
			fieldname,
			placeholder,
			reqd: reqd ? 1 : 0,
			onchange: () => on_change && on_change(control.get_value() || ""),
		},
		parent: $parent,
		render_input: true,
		only_input: true,
	});
	if (value) control.set_value(value);
	return control;
}

function btt_select_control($parent, fieldname, options, value, on_change) {
	const control = frappe.ui.form.make_control({
		df: {
			fieldtype: "Select",
			fieldname,
			options,
			onchange: () => on_change && on_change(control.get_value() || ""),
		},
		parent: $parent,
		render_input: true,
		only_input: true,
	});
	if (value) control.set_value(value);
	return control;
}

function btt_time(t) {
	return t ? moment(t, "HH:mm:ss").format("hh:mm A") : "-";
}

function btt_calc_duration(from_t, to_t) {
	if (!from_t || !to_t) return "";
	const m_from = moment(from_t, "HH:mm:ss");
	const m_to = moment(to_t, "HH:mm:ss");
	const diff = m_to.diff(m_from, "minutes");
	if (diff <= 0) return "";
	const h = Math.floor(diff / 60);
	const m = diff % 60;
	if (h && m) return `${h}h ${m}m`;
	if (h) return `${h}h`;
	return `${m}m`;
}

/* --------------------------------------------------------------------
   Class picker: search + Term / Programme / Section filters, checkbox
   rows, "select all shown", paging. Classes already in the schedule are
   listed as "Added" and can't be picked twice. The selection survives
   filter changes, so classes can be collected across terms/programmes.
-------------------------------------------------------------------- */
const BTT_PICKER_PAGE = 20;
const BTT_PICKER_FILTERS = [
	{ fieldname: "academic_term", doctype: "Academic Term", placeholder: __("All terms") },
	{ fieldname: "programme", doctype: "Programme", placeholder: __("All programmes") },
	{ fieldname: "section", doctype: "Section", placeholder: __("All sections") },
];

class BttClassPicker {
	constructor({ added, default_term, on_add, single, current }) {
		this.added = new Set(added || []);
		this.on_add = on_add;
		this.single = Boolean(single); // radio rows: exactly one class is picked
		this.selected = new Map(); // name -> row, kept across searches
		if (this.single && current) this.selected.set(current, { name: current });
		this.rows = [];
		this.query = "";
		this.filters = { academic_term: default_term || "", programme: "", section: "" };
		this.limit = BTT_PICKER_PAGE;
		this.request_no = 0;
		this.make();
	}

	show() {
		this.dialog.show();
		this.load();
		setTimeout(() => this.$area.find(".btt-picker-q").trigger("focus"), 300);
	}

	make() {
		this.dialog = new frappe.ui.Dialog({
			title: this.single ? __("Select Class") : __("Add Classes"),
			size: "large",
			fields: [{ fieldname: "picker_html", fieldtype: "HTML" }],
		});
		this.dialog.$wrapper.addClass("btt-dialog btt-picker").toggleClass("btt-picker-single", this.single);
		this.$area = this.dialog.fields_dict.picker_html.$wrapper;

		this.$area.html(`
			<p class="text-muted small mb-3">${this.single ? __("Search and pick the class to schedule.") : __("Search and tick the classes to include.")}</p>
			<div class="btt-picker-filters">
				<div class="btt-picker-search">
					<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
					<input type="search" class="form-control btt-picker-q" placeholder="${__("Search course or class ID...")}" autocomplete="off" aria-label="${__("Search course or class ID")}">
				</div>
				${BTT_PICKER_FILTERS.map((f) => `<div class="btt-picker-filter" data-filter="${f.fieldname}"></div>`).join("")}
			</div>
			<div class="btt-picker-toolbar">
				<label class="btt-picker-all-label">
					<input type="checkbox" class="btt-picker-all">
					<span>${__("Select all shown")}</span>
				</label>
				<span class="btt-picker-status" aria-live="polite"></span>
				<button type="button" class="btt-link-btn btt-picker-reset">${__("Clear filters")}</button>
			</div>
			<div class="btt-picker-list"></div>
			<div class="btt-picker-more"></div>
		`);

		this.make_filter_controls();

		const reload_debounced = frappe.utils.debounce(() => this.reload(), 300);
		this.$area.on("input", ".btt-picker-q", (e) => {
			this.query = (e.currentTarget.value || "").trim();
			reload_debounced();
		});
		this.$area.on("keydown", ".btt-picker-q", (e) => e.key === "Enter" && e.preventDefault());
		this.$area.on("change", ".btt-pick-cb", (e) => this.toggle_row($(e.currentTarget).attr("data-name"), e.currentTarget.checked));
		this.$area.on("change", ".btt-picker-all", (e) => this.toggle_all(e.currentTarget.checked));
		this.$area.on("click", ".btt-picker-more-btn", () => {
			this.limit += BTT_PICKER_PAGE;
			this.load();
		});
		this.$area.on("click", ".btt-picker-reset", () => this.reset_filters());
		this.$area.on("click", ".btt-picker-close", () => this.dialog.hide());

		// Footer: live selection count + actions (bound directly, no form validation needed)
		this.dialog.footer.removeClass("hide");
		this.$selected = $(`<div class="btt-footer-summary btt-picker-selected"></div>`).prependTo(this.dialog.footer);
		this.dialog.get_secondary_btn().removeClass("hide").html(__("Cancel")).off("click").on("click", () => this.dialog.hide());
		this.dialog.get_primary_btn().removeClass("hide").off("click").on("click", () => this.submit());
		this.update_footer();
	}

	reset_filters() {
		this.query = "";
		this.$area.find(".btt-picker-q").val("");
		BTT_PICKER_FILTERS.forEach((f) => (this.filters[f.fieldname] = ""));
		this.make_filter_controls(); // rebuilt so their inputs are emptied too
		this.reload();
	}

	make_filter_controls() {
		BTT_PICKER_FILTERS.forEach((f) => {
			const show_full_name = (value) => value && f.doctype === "Academic Term" && frappe.utils.add_link_title(f.doctype, value, value);
			show_full_name(this.filters[f.fieldname]);
			const control = btt_link_control(
				this.$area.find(`[data-filter="${f.fieldname}"]`).empty(),
				f.doctype,
				f.placeholder,
				this.filters[f.fieldname],
				(value) => {
					if ((this.filters[f.fieldname] || "") === (value || "")) return; // set_value echoes back
					this.filters[f.fieldname] = value || "";
					if (show_full_name(value)) control?.set_formatted_input(value);
					this.reload();
				}
			);
		});
	}

	reload() {
		this.limit = BTT_PICKER_PAGE;
		this.load();
	}

	load() {
		const request_no = ++this.request_no; // only the latest search may render
		const filters = {};
		BTT_PICKER_FILTERS.forEach((f) => {
			if (this.filters[f.fieldname]) filters[f.fieldname] = this.filters[f.fieldname];
		});
		const like = `%${this.query}%`;
		this.$area.find(".btt-picker-status").text(__("Loading..."));

		const args = {
			doctype: "Classes",
			fields: ["name", "course_name", "course", "section", "group_name", "programme", "academic_term", "faculty_name"],
			filters,
			order_by: "modified desc",
			limit_page_length: this.limit + 1, // one extra tells whether there is more
		};
		// Only send or_filters when searching - an explicit null makes the server return nothing
		if (this.query) args.or_filters = [["name", "like", like], ["course_name", "like", like], ["course", "like", like]];

		frappe.call({
			method: "frappe.client.get_list",
			args,
			callback: (r) => {
				if (request_no !== this.request_no) return;
				const rows = r.message || [];
				this.has_more = rows.length > this.limit;
				this.rows = rows.slice(0, this.limit);
				this.render_list();
			},
			error: () => {
				if (request_no === this.request_no) this.$area.find(".btt-picker-status").text("");
			},
		});
	}

	render_list() {
		const esc = frappe.utils.escape_html;
		const $list = this.$area.find(".btt-picker-list");

		if (!this.rows.length) {
			$list.html(`<div class="btt-picker-empty">
				<div class="btt-empty-title">${__("No classes found")}</div>
				<div class="btt-empty-desc">${__("Try a different search or clear the filters.")}</div>
			</div>`);
		} else {
			$list.html(
				this.rows
					.map((c) => {
						const added = this.added.has(c.name);
						const checked = added || this.selected.has(c.name);
						const group = c.section || c.group_name || "";
						const input_type = this.single ? 'type="radio" name="btt-pick-class"' : 'type="checkbox"';
						return `<label class="btt-pick-row ${added ? "is-added" : ""} ${checked && !added ? "is-checked" : ""}">
							<input ${input_type} class="btt-pick-cb" data-name="${esc(c.name)}" ${checked ? "checked" : ""} ${added ? "disabled" : ""}>
							<div class="btt-pick-main">
								<div class="btt-pick-title">${esc(c.course_name || c.course || c.name)}</div>
								<div class="btt-pick-meta">
									<span class="btt-code-pill">${esc(c.name)}</span>
									${group ? `<span class="btt-section-badge">${c.section ? __("Sec") + " " : ""}${esc(group)}</span>` : ""}
									${c.programme ? `<span class="btt-pick-programme" title="${esc(c.programme)}">${esc(c.programme)}</span>` : ""}
								</div>
							</div>
							<div class="btt-pick-side">
								<div class="btt-pick-term">${esc(c.academic_term || "")}</div>
								<div class="btt-pick-faculty">${c.faculty_name ? esc(c.faculty_name) : `<span class="text-muted">${__("No faculty")}</span>`}</div>
							</div>
							${added ? `<span class="btt-pick-added">${__("Added")}</span>` : ""}
						</label>`;
					})
					.join("")
			);
		}

		this.$area.find(".btt-picker-more").html(
			this.has_more ? `<button type="button" class="btn btn-xs btt-outline-btn btt-picker-more-btn">${__("Load more")}</button>` : ""
		);
		this.$area.find(".btt-picker-status").text(
			this.rows.length ? __("{0} shown", [this.rows.length + (this.has_more ? "+" : "")]) : ""
		);
		this.sync_select_all();
	}

	selectable_rows() {
		return this.rows.filter((c) => !this.added.has(c.name));
	}

	toggle_row(name, checked) {
		const row = this.rows.find((c) => c.name === name);
		if (!row || this.added.has(name)) return;
		if (this.single) {
			this.selected.clear();
			this.$area.find(".btt-pick-row").removeClass("is-checked");
		}
		if (checked) this.selected.set(name, row);
		else this.selected.delete(name);
		this.$area.find(`.btt-pick-cb[data-name="${CSS.escape(name)}"]`).closest(".btt-pick-row").toggleClass("is-checked", checked);
		this.sync_select_all();
		this.update_footer();
	}

	toggle_all(checked) {
		this.selectable_rows().forEach((c) => (checked ? this.selected.set(c.name, c) : this.selected.delete(c.name)));
		this.render_list();
		this.update_footer();
	}

	sync_select_all() {
		const rows = this.selectable_rows();
		const picked = rows.filter((c) => this.selected.has(c.name)).length;
		const $all = this.$area.find(".btt-picker-all");
		$all.prop("disabled", !rows.length);
		$all.prop("checked", rows.length > 0 && picked === rows.length);
		$all.prop("indeterminate", picked > 0 && picked < rows.length);
	}

	update_footer() {
		if (this.single) return this.update_single_footer();
		const n = this.selected.size;
		this.$selected.html(
			n
				? `<span class="btt-summary-chip btt-chip-success"><b>${n}</b> ${n === 1 ? __("class selected") : __("classes selected")}</span>`
				: `<span class="btt-summary-text">${__("No classes selected")}</span>`
		);
		this.dialog.get_primary_btn()
			.html(n ? __("Add {0} {1}", [n, n === 1 ? __("Class") : __("Classes")]) : __("Add Classes"))
			.prop("disabled", !n)
			.toggleClass("disabled", !n);
	}

	update_single_footer() {
		const name = this.selected.keys().next().value;
		this.$selected.html(
			name
				? `<span class="btt-summary-chip btt-chip-success">${__("Selected")}: <b>${frappe.utils.escape_html(name)}</b></span>`
				: `<span class="btt-summary-text">${__("No class selected")}</span>`
		);
		this.dialog.get_primary_btn().html(__("Select Class")).prop("disabled", !name).toggleClass("disabled", !name);
	}

	submit() {
		if (!this.selected.size) return;
		this.on_add(Array.from(this.selected.keys()));
		this.dialog.hide();
	}
}

slcm.classes.ClassPicker = BttClassPicker;
slcm.classes.BulkTimeTableDialog = BulkTimeTableDialog;
slcm.classes.inject_btt_style = add_bulk_tt_style;

function bind_bulk_tt_progress() {
	if (frappe.flags.bulk_tt_progress_bound) return;
	frappe.flags.bulk_tt_progress_bound = true;
	frappe.realtime.on("time_table_bulk_progress", (data) => {
		const $msg = $("#freeze .freeze-message");
		if (!$msg.length || !data.total) return;
		const percent = Math.min(100, Math.max(0, cint(data.percent)));
		$msg.html(`
			<div class="lead mb-2" style="font-size:16px;font-weight:600;">${frappe.utils.escape_html(data.label || __("Creating Time Table"))}... ${percent}%</div>
			<div class="progress" style="height:8px;border-radius:4px;min-width:280px;background:rgba(255,255,255,0.2);">
				<div class="progress-bar" style="width:${percent}%;background:#10b981;border-radius:4px;transition:width 0.2s;"></div>
			</div>
			<div class="text-muted small mt-2">${__("{0} of {1} sessions created", [cint(data.done), cint(data.total)])}</div>
		`);
	});
}

function add_bulk_tt_style() {
	if (document.getElementById("btt-modern-style")) return;
	$(`<style id="btt-modern-style">
		/* NLSIU maroon brand, shared by the dialog and the class picker */
		.btt-dialog {
			--btt-brand: #7a1030;
			--btt-brand-hover: #651028;
			--btt-brand-active: #4f0b1f;
			--btt-brand-tint: #fbf1f4;
			--btt-brand-tint-border: #efcdd8;
			--btt-brand-text: #7a1030;
			--btt-brand-shadow: rgba(122, 16, 48, 0.25);
		}
		[data-theme="dark"] .btt-dialog {
			--btt-brand: #9c1f45;
			--btt-brand-hover: #b32853;
			--btt-brand-active: #7a1030;
			--btt-brand-tint: rgba(236, 130, 160, 0.10);
			--btt-brand-tint-border: rgba(236, 130, 160, 0.30);
			--btt-brand-text: #f2a7bc;
			--btt-brand-shadow: rgba(0, 0, 0, 0.4);
		}

		/* ==========================================================================
		   CUSTOM BUTTON: DARK THEME FOR "BULK TIME TABLE"
		   ========================================================================== */
		.btn.btt-dark-btn,
		button[data-label="Bulk%20Time%20Table"],
		button[data-label="Bulk Time Table"] {
			background-color: #0f172a !important;
			background: #0f172a !important;
			color: #ffffff !important;
			border: 1px solid #1e293b !important;
			border-radius: 8px !important;
			font-weight: 500 !important;
			font-size: 13px !important;
			padding: 5px 14px !important;
			display: inline-flex !important;
			align-items: center !important;
			gap: 6px !important;
			box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.18), 0 1px 2px -1px rgba(0, 0, 0, 0.1) !important;
			transition: all 0.15s ease-in-out !important;
			cursor: pointer !important;
		}

		.btn.btt-dark-btn:hover,
		button[data-label="Bulk%20Time%20Table"]:hover,
		button[data-label="Bulk Time Table"]:hover {
			background-color: #1e293b !important;
			background: #1e293b !important;
			border-color: #334155 !important;
			color: #ffffff !important;
			box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.25), 0 2px 4px -2px rgba(0, 0, 0, 0.15) !important;
			transform: translateY(-1px);
		}

		.btn.btt-dark-btn:active,
		button[data-label="Bulk%20Time%20Table"]:active,
		button[data-label="Bulk Time Table"]:active {
			background-color: #020617 !important;
			background: #020617 !important;
			transform: translateY(0);
		}

		.btn.btt-dark-btn svg,
		button[data-label="Bulk%20Time%20Table"] svg,
		button[data-label="Bulk Time Table"] svg {
			stroke: #ffffff !important;
			color: #ffffff !important;
		}

		/* Dark theme system compatibility */
		[data-theme="dark"] .btn.btt-dark-btn,
		[data-theme="dark"] button[data-label="Bulk%20Time%20Table"],
		[data-theme="dark"] button[data-label="Bulk Time Table"] {
			background-color: #18181b !important;
			background: #18181b !important;
			border-color: #3f3f46 !important;
			color: #f4f4f5 !important;
			box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.4) !important;
		}
		[data-theme="dark"] .btn.btt-dark-btn:hover,
		[data-theme="dark"] button[data-label="Bulk%20Time%20Table"]:hover,
		[data-theme="dark"] button[data-label="Bulk Time Table"]:hover {
			background-color: #27272a !important;
			background: #27272a !important;
			border-color: #52525b !important;
		}

		/* ==========================================================================
		   FRAPPE-NATIVE DIALOG SHELL WITH EXPANDED HEIGHT
		   ========================================================================== */
		.btt-dialog .modal-dialog {
			max-width: 1120px;
			width: 95vw;
			margin: 1.25rem auto;
		}
		.btt-dialog .modal-content {
			min-height: 84vh;
			max-height: 92vh;
			display: flex;
			flex-direction: column;
		}
		.btt-dialog.btt-picker .modal-dialog {
			max-width: 900px;
		}
		.btt-dialog.btt-picker .modal-content {
			min-height: 70vh;
			max-height: 88vh;
		}
		.btt-dialog .modal-header,
		.btt-dialog .modal-footer {
			flex-shrink: 0;
		}
		.btt-dialog .modal-body {
			flex: 1 1 auto;
			overflow-y: auto;
			padding: 18px 24px 24px;
		}
		.btt-dialog .modal-footer {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 12px;
			flex-wrap: wrap;
		}
		.btt-dialog .btt-footer-summary {
			font-size: 12.5px;
			color: var(--text-muted);
			margin-right: auto;
		}
		.btt-dialog .form-section {
			padding-top: 12px;
			padding-bottom: 8px;
		}
		.btt-dialog .form-section .section-head {
			font-size: 13px;
			font-weight: 600;
			color: var(--heading-color, var(--text-color));
			padding-bottom: 6px;
		}

		/* ==========================================================================
		   STEPPER BAR & TOOLBARS
		   ========================================================================== */
		.btt-steps-bar {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 12px;
			flex-wrap: wrap;
			padding: 4px 0 14px;
			margin-bottom: 4px;
			border-bottom: 1px solid var(--border-color);
		}
		.btt-steps {
			display: flex;
			align-items: center;
			flex: 1 1 auto;
			min-width: 240px;
			overflow-x: auto;
		}
		.btt-step {
			display: inline-flex;
			align-items: center;
			gap: 8px;
			background: transparent;
			border: none;
			padding: 2px 4px;
			color: var(--text-muted);
			white-space: nowrap;
			cursor: pointer;
		}
		.btt-step:disabled { opacity: 0.5; cursor: not-allowed; }
		.btt-step-no {
			width: 24px;
			height: 24px;
			border-radius: 50%;
			display: inline-flex;
			align-items: center;
			justify-content: center;
			font-size: 11.5px;
			font-weight: 700;
			border: 1px solid var(--border-color);
			background: var(--control-bg);
		}
		.btt-step-label { font-size: 13px; font-weight: 600; }
		.btt-step.active { color: var(--text-color); }
		.btt-step.active .btt-step-no { background: var(--primary); border-color: var(--primary); color: #fff; }
		.btt-step.done .btt-step-no { background: var(--green-500, #22c55e); border-color: transparent; color: #fff; }
		.btt-step-line { flex: 1 1 24px; max-width: 72px; min-width: 20px; height: 1px; background: var(--border-color); margin: 0 10px; }
		.btt-context-badges { display: flex; gap: 6px; flex-wrap: wrap; }
		.btt-ctx-pill {
			padding: 2px 10px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
			background: var(--control-bg); border: 1px solid var(--border-color); color: var(--text-muted);
		}
		.btt-ctx-pill.ready { background: var(--subtle-fg, var(--control-bg)); color: var(--text-color); }
		.btt-classes-toolbar,
		.btt-slots-toolbar {
			display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 10px;
		}
		.btt-toolbar-help { font-size: 12.5px; color: var(--text-muted); }

		/* ==========================================================================
		   CARD SYSTEM (100% Full Width Containers)
		   ========================================================================== */
		.btt-card {
			background: var(--card-bg, #ffffff);
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 12px;
			margin-bottom: 18px;
			overflow: visible; /* Link dropdowns (Faculty / Venue) must not be clipped */
			position: relative;
			box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.04);
			width: 100% !important;
			display: block !important;
		}
		.btt-card-head {
			padding: 13px 18px;
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 12px;
			border-bottom: 1px solid var(--border-color, #f1f5f9);
			background: var(--card-subtle-bg, #ffffff);
			border-radius: 12px 12px 0 0;
		}
		[data-theme="dark"] .btt-card-head {
			background: var(--card-bg);
			border-bottom-color: var(--border-color);
		}
		.btt-card-head-left {
			display: flex;
			align-items: center;
			gap: 10px;
		}
		.btt-card-icon-pill {
			width: 30px;
			height: 30px;
			border-radius: 8px;
			background: var(--control-bg, #f1f5f9);
			color: var(--text-color, #0f172a);
			display: flex;
			align-items: center;
			justify-content: center;
			flex-shrink: 0;
		}
		.btt-card-title {
			font-size: 13.5px;
			font-weight: 600;
			color: var(--text-color, #0f172a);
			display: flex;
			align-items: center;
			gap: 6px;
		}
		.btt-card-desc {
			font-size: 12px;
			color: var(--text-muted, #64748b);
			margin-top: 1px;
		}
		.btt-count-chip {
			display: inline-block;
			padding: 1px 7px;
			border-radius: 10px;
			font-size: 11px;
			font-weight: 600;
			background: #f1f5f9;
			color: #334155;
		}
		[data-theme="dark"] .btt-count-chip {
			background: #27272a;
			color: #e4e4e7;
		}
		.btt-card-body {
			padding: 18px 20px;
		}
		.btt-card-foot-tip {
			padding: 9px 18px;
			background: var(--control-bg, #f8fafc);
			border-top: 1px solid var(--border-color, #f1f5f9);
			font-size: 11.5px;
			color: var(--text-muted, #64748b);
			display: flex;
			align-items: center;
			gap: 6px;
			border-radius: 0 0 12px 12px;
		}
		[data-theme="dark"] .btt-card-foot-tip {
			background: rgba(255,255,255,0.02);
			border-top-color: var(--border-color);
		}

		/* ==========================================================================
		   CLASSES TABLE & EMPTY STATE
		   ========================================================================== */
		.btt-table-wrap {
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 10px;
			overflow: visible;
			width: 100%;
		}
		.btt-table-head {
			display: grid;
			grid-template-columns: minmax(220px, 1.2fr) minmax(280px, 1.8fr) 36px;
			gap: 14px;
			padding: 10px 16px;
			background: var(--control-bg, #f8fafc);
			font-size: 11px;
			font-weight: 600;
			letter-spacing: 0.04em;
			text-transform: uppercase;
			color: var(--text-muted, #64748b);
			border-bottom: 1px solid var(--border-color, #e2e8f0);
			align-items: center;
			border-radius: 10px 10px 0 0;
		}
		/* The card / row holding an open dropdown sits above its neighbours */
		.btt-card:focus-within { z-index: 3; }
		.btt-table-row:focus-within { position: relative; z-index: 2; }
		.btt-dialog .awesomplete > [role="listbox"] {
			z-index: 1080 !important;
			max-height: 248px;
			overflow-y: auto;
			min-width: 100%;
			border-radius: 10px;
			border: 1px solid var(--border-color, #e2e8f0);
			box-shadow: 0 12px 28px -6px rgba(15, 23, 42, 0.22);
		}
		.btt-table-rows {
			display: flex;
			flex-direction: column;
		}
		.btt-table-row {
			display: grid;
			grid-template-columns: minmax(220px, 1.2fr) minmax(280px, 1.8fr) 36px;
			gap: 14px;
			align-items: center;
			padding: 10px 16px;
			border-top: 1px solid var(--border-color, #f1f5f9);
			transition: background 0.1s;
		}
		.btt-table-row:first-child {
			border-top: none;
		}
		.btt-table-row:hover {
			background: var(--control-bg, #fbfcfd);
		}
		[data-theme="dark"] .btt-table-row:hover {
			background: rgba(255,255,255,0.02);
		}
		.btt-class-course-title {
			font-size: 13.5px;
			font-weight: 600;
			color: var(--text-color, #0f172a);
			overflow: hidden;
			text-overflow: ellipsis;
			white-space: nowrap;
		}
		.btt-class-meta-row {
			display: flex;
			align-items: center;
			gap: 6px;
			margin-top: 3px;
		}
		.btt-code-pill {
			font-family: SFMono-Regular, Menlo, Monaco, Consolas, monospace;
			font-size: 11px;
			background: var(--control-bg, #f1f5f9);
			color: var(--text-muted, #475569);
			padding: 1px 6px;
			border-radius: 4px;
			border: 1px solid var(--border-color, #e2e8f0);
		}
		.btt-section-badge {
			font-size: 10.5px;
			font-weight: 600;
			padding: 1px 7px;
			border-radius: 10px;
			background: var(--btt-brand-tint);
			color: var(--btt-brand-text);
		}
		.btt-col-faculty .form-group,
		.btt-slot-venue-wrap .form-group {
			margin: 0 !important;
		}
		.btt-col-faculty .table-multiselect {
			min-height: 36px;
			height: auto !important;
			padding: 4px 8px;
			border-radius: 7px !important;
			font-size: 12.5px !important;
		}
		.btt-slot-venue-wrap input {
			height: 34px !important;
			border-radius: 7px !important;
			font-size: 12.5px !important;
		}

		.btt-empty-state {
			text-align: center;
			padding: 36px 16px;
			border: 1.5px dashed var(--border-color, #e2e8f0);
			border-radius: 10px;
			background: var(--control-bg, #fafafa);
		}
		[data-theme="dark"] .btt-empty-state {
			background: rgba(255,255,255,0.01);
		}
		.btt-empty-icon-wrap {
			width: 52px;
			height: 52px;
			border-radius: 50%;
			background: var(--card-bg, #ffffff);
			border: 1px solid var(--border-color, #e2e8f0);
			display: inline-flex;
			align-items: center;
			justify-content: center;
			color: var(--text-muted, #64748b);
			margin-bottom: 12px;
			box-shadow: 0 1px 3px rgba(0,0,0,0.04);
		}
		.btt-empty-title {
			font-size: 14px;
			font-weight: 600;
			color: var(--text-color, #0f172a);
		}
		.btt-empty-desc {
			font-size: 12.5px;
			color: var(--text-muted, #64748b);
			max-width: 440px;
			margin: 4px auto 0;
			line-height: 1.45;
		}

		/* ==========================================================================
		   DATE & RECURRENCE 3-COLUMN GRID
		   ========================================================================== */
		.btt-dates-grid {
			display: grid;
			grid-template-columns: repeat(3, minmax(0, 1fr));
			gap: 20px;
			align-items: flex-start;
			width: 100%;
		}
		.btt-field-col {
			display: flex;
			flex-direction: column;
		}
		.btt-field-label {
			display: block;
			font-size: 12px;
			font-weight: 600;
			color: var(--text-color, #0f172a);
			margin-bottom: 6px;
		}
		.btt-field-input .form-group {
			margin: 0 !important;
		}
		.btt-field-input input,
		.btt-field-input select {
			height: 34px !important;
			border-radius: 7px !important;
			font-size: 12.5px !important;
			width: 100% !important;
		}
		.btt-field-help {
			font-size: 11.5px;
			color: var(--text-muted, #64748b);
			margin-top: 4px;
		}

		/* ==========================================================================
		   SLOTS & DAY SELECTOR
		   ========================================================================== */
		.btt-day-chips-bar {
			display: flex;
			align-items: center;
			gap: 14px;
			margin-bottom: 16px;
			flex-wrap: wrap;
		}
		.btt-day-chips-label {
			font-size: 12px;
			font-weight: 600;
			color: var(--text-muted, #64748b);
		}
		.btt-day-chips-group {
			display: inline-flex;
			background: var(--control-bg, #f1f5f9);
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 9px;
			padding: 3px;
			gap: 3px;
			flex-wrap: wrap;
		}
		.btt-day-chip {
			border: none;
			background: transparent;
			padding: 6px 14px;
			border-radius: 6px;
			font-size: 12px;
			font-weight: 500;
			color: var(--text-muted, #475569);
			display: inline-flex;
			align-items: center;
			gap: 6px;
			cursor: pointer;
			transition: all 0.15s;
		}
		.btt-day-chip:hover:not(.disabled) {
			color: var(--text-color, #0f172a);
			background: rgba(255,255,255,0.7);
		}
		.btt-day-chip.active {
			background: var(--btt-brand);
			color: #ffffff;
			font-weight: 600;
			box-shadow: 0 1px 3px var(--btt-brand-shadow);
		}
		.btt-day-chip.disabled {
			opacity: 0.4;
			cursor: not-allowed;
			text-decoration: line-through;
		}
		.btt-chip-dot {
			width: 5px;
			height: 5px;
			border-radius: 50%;
			background: currentColor;
			opacity: 0.6;
		}

		.btt-days-container {
			display: flex;
			flex-direction: column;
			gap: 12px;
			width: 100%;
		}
		.btt-day-card {
			background: var(--card-bg, #ffffff);
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 10px;
			padding: 13px 16px;
			width: 100%;
		}
		.btt-day-card-head {
			display: flex;
			align-items: center;
			justify-content: space-between;
			margin-bottom: 11px;
		}
		.btt-day-title-pill {
			display: inline-flex;
			align-items: center;
			gap: 7px;
			font-size: 13px;
			font-weight: 600;
			color: var(--text-color, #0f172a);
		}
		.btt-day-dot {
			width: 8px;
			height: 8px;
			border-radius: 50%;
			background: var(--btt-brand);
		}
		.btt-day-card-actions {
			display: flex;
			align-items: center;
			gap: 12px;
		}
		.btt-day-slots-list {
			display: flex;
			flex-direction: column;
			gap: 8px;
			width: 100%;
		}
		.btt-slot-item {
			display: flex;
			align-items: center;
			gap: 12px;
			flex-wrap: wrap;
		}
		.btt-slot-time-group {
			display: inline-flex;
			align-items: center;
			gap: 8px;
		}
		.btt-time-input-wrap {
			position: relative;
			display: inline-flex;
			align-items: center;
		}
		.btt-time-icon {
			position: absolute;
			left: 9px;
			color: var(--text-muted, #94a3b8);
			pointer-events: none;
		}
		.btt-time-input {
			height: 33px;
			width: 140px; /* fits "09:00 AM" next to both clock icons */
			padding: 4px 8px 4px 28px;
			border: 1px solid var(--border-color, #cbd5e1);
			border-radius: 7px;
			font-size: 12.5px;
			background: var(--control-bg, #ffffff);
			color: var(--text-color, #0f172a);
			transition: border-color 0.15s, box-shadow 0.15s;
		}
		.btt-time-input:focus {
			outline: none;
			border-color: var(--btt-brand);
			box-shadow: 0 0 0 2px var(--btt-brand-tint-border);
		}
		.btt-slot-arrow {
			color: var(--text-muted, #94a3b8);
			font-size: 13px;
			font-weight: 600;
		}
		.btt-duration-badge {
			display: inline-block;
			padding: 3px 8px;
			border-radius: 6px;
			font-size: 11px;
			font-weight: 600;
			background: var(--control-bg, #f1f5f9);
			color: var(--text-muted, #475569);
			border: 1px solid var(--border-color, #e2e8f0);
			min-width: 48px;
			text-align: center;
		}
		.btt-slot-venue-wrap {
			flex: 1 1 220px;
			min-width: 190px;
			max-width: 280px;
		}
		.btt-empty-day-state {
			display: flex;
			align-items: center;
			justify-content: center;
			gap: 10px;
			padding: 24px;
			border: 1px dashed var(--border-color, #e2e8f0);
			border-radius: 9px;
			color: var(--text-muted, #64748b);
			font-size: 13px;
		}

		/* ==========================================================================
		   SWITCH / TOGGLES
		   ========================================================================== */
		.btt-toggle-switch-wrap {
			display: inline-flex;
			align-items: center;
			gap: 8px;
			margin: 0;
			cursor: pointer;
			user-select: none;
		}
		.btt-toggle-input {
			display: none;
		}
		.btt-toggle-track {
			position: relative;
			width: 32px;
			height: 18px;
			border-radius: 10px;
			background: var(--gray-400, #cbd5e1);
			transition: background 0.15s ease-in-out;
			display: inline-block;
			flex-shrink: 0;
		}
		.btt-toggle-track::after {
			content: "";
			position: absolute;
			top: 2px;
			left: 2px;
			width: 14px;
			height: 14px;
			border-radius: 50%;
			background: #ffffff;
			box-shadow: 0 1px 2px rgba(0,0,0,0.2);
			transition: transform 0.15s ease-in-out;
		}
		.btt-toggle-input:checked + .btt-toggle-track {
			background: var(--btt-brand);
		}
		.btt-toggle-input:checked + .btt-toggle-track::after {
			transform: translateX(14px);
		}
		.btt-toggle-label {
			font-size: 12.5px;
			font-weight: 500;
			color: var(--text-color, #0f172a);
		}

		/* ==========================================================================
		   EXCLUSIONS ("SKIP") 3-COLUMN GRID
		   ========================================================================== */
		.btt-skip-grid {
			display: grid;
			grid-template-columns: repeat(3, minmax(0, 1fr));
			gap: 16px;
			width: 100%;
		}
		.btt-skip-card {
			display: flex;
			gap: 12px;
			align-items: flex-start;
			padding: 14px 16px;
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 10px;
			background: var(--card-bg, #ffffff);
			cursor: pointer;
			transition: all 0.15s;
		}
		.btt-skip-card:hover {
			border-color: #cbd5e1;
		}
		.btt-skip-card.checked {
			border-color: var(--btt-brand);
			background: var(--btt-brand-tint);
		}
		.btt-skip-icon-wrap {
			width: 32px;
			height: 32px;
			border-radius: 8px;
			background: var(--control-bg, #f1f5f9);
			color: var(--text-color, #0f172a);
			display: flex;
			align-items: center;
			justify-content: center;
			flex-shrink: 0;
			margin-top: 1px;
		}
		.btt-skip-body {
			flex: 1;
			min-width: 0;
		}
		.btt-skip-title-row {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 8px;
		}
		.btt-skip-title {
			font-size: 13px;
			font-weight: 600;
			color: var(--text-color, #0f172a);
		}
		.btt-skip-help {
			font-size: 11.5px;
			color: var(--text-muted, #64748b);
			margin-top: 4px;
			line-height: 1.4;
		}

		/* ==========================================================================
		   REVIEW & PREVIEW VIEW
		   ========================================================================== */
		.btt-review-overview-card {
			background: var(--control-bg, #f8fafc);
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 12px;
			padding: 18px 20px;
			margin-bottom: 16px;
			width: 100%;
		}
		.btt-overview-head {
			display: flex;
			align-items: flex-start;
			justify-content: space-between;
			gap: 16px;
			margin-bottom: 18px;
			flex-wrap: wrap;
		}
		.btt-overview-title {
			font-size: 16px;
			font-weight: 700;
			color: var(--text-color, #0f172a);
		}
		.btt-overview-range {
			font-size: 13px;
			color: var(--text-muted, #64748b);
			margin-top: 2px;
		}
		.btt-overview-slots {
			display: flex;
			gap: 6px;
			flex-wrap: wrap;
		}
		.btt-meta-pill {
			display: inline-block;
			padding: 3px 10px;
			border-radius: 6px;
			font-size: 12px;
			background: var(--card-bg, #ffffff);
			border: 1px solid var(--border-color, #e2e8f0);
			color: var(--text-color, #0f172a);
		}

		.btt-stats-grid {
			display: grid;
			grid-template-columns: repeat(4, minmax(0, 1fr));
			gap: 12px;
		}
		.btt-stat-card {
			background: var(--card-bg, #ffffff);
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 10px;
			padding: 12px 16px;
			box-shadow: 0 1px 2px rgba(0,0,0,0.03);
		}
		.btt-stat-num {
			font-size: 26px;
			font-weight: 800;
			line-height: 1.1;
			color: var(--text-color, #0f172a);
		}
		.btt-stat-label {
			font-size: 12px;
			color: var(--text-muted, #64748b);
			margin-top: 4px;
		}
		.btt-stat-card.primary {
			background: linear-gradient(135deg, var(--btt-brand) 0%, var(--btt-brand-active) 100%);
			border-color: var(--btt-brand);
		}
		.btt-stat-card.primary .btt-stat-num {
			color: #ffffff;
		}
		.btt-stat-card.primary .btt-stat-label {
			color: rgba(255, 255, 255, 0.75);
		}
		.btt-stat-card.warning .btt-stat-num {
			color: #d97706;
		}

		.btt-alert {
			display: flex;
			align-items: center;
			gap: 10px;
			padding: 10px 14px;
			border-radius: 8px;
			font-size: 12.5px;
			margin-top: 14px;
			line-height: 1.4;
		}
		.btt-alert.warning {
			background: #fffbeb;
			color: #92400e;
			border: 1px solid #fde68a;
		}
		[data-theme="dark"] .btt-alert.warning {
			background: rgba(217, 119, 6, 0.15);
			color: #fbbf24;
			border-color: rgba(251, 191, 36, 0.3);
		}
		.btt-alert.danger {
			background: #fef2f2;
			color: #991b1b;
			border: 1px solid #fecaca;
		}
		[data-theme="dark"] .btt-alert.danger {
			background: rgba(239, 68, 68, 0.15);
			color: #f87171;
			border-color: rgba(248, 113, 113, 0.3);
		}

		/* Data table in Preview */
		.btt-data-table {
			width: 100%;
			font-size: 12.5px;
			border-collapse: collapse;
		}
		.btt-data-table th {
			font-size: 11px;
			font-weight: 600;
			letter-spacing: 0.04em;
			text-transform: uppercase;
			color: var(--text-muted, #64748b);
			padding: 9px 14px;
			background: var(--control-bg, #f8fafc);
			border-bottom: 1px solid var(--border-color, #e2e8f0);
			position: sticky;
			top: 0;
			z-index: 1;
		}
		.btt-data-table td {
			padding: 10px 14px;
			border-top: 1px solid var(--border-color, #f1f5f9);
			vertical-align: top;
		}
		.btt-data-table tbody tr:first-child td {
			border-top: none;
		}
		.btt-stat-badge {
			display: inline-block;
			padding: 2px 7px;
			border-radius: 6px;
			font-size: 11px;
			font-weight: 600;
		}
		.btt-stat-badge.success {
			background: #ecfdf5;
			color: #059669;
		}
		.btt-stat-badge.warning {
			background: #fffbeb;
			color: #d97706;
		}
		.btt-stat-badge.muted {
			background: #f1f5f9;
			color: #64748b;
		}
		[data-theme="dark"] .btt-stat-badge.success {
			background: rgba(16, 185, 129, 0.2);
			color: #34d399;
		}

		.btt-filter-tabs {
			display: inline-flex;
			background: var(--control-bg, #f1f5f9);
			border: 1px solid var(--border-color, #e2e8f0);
			border-radius: 7px;
			padding: 2px;
			gap: 2px;
		}
		.btt-filter-pill {
			border: none;
			background: transparent;
			padding: 3px 9px;
			font-size: 11.5px;
			border-radius: 5px;
			color: var(--text-muted, #64748b);
			cursor: pointer;
		}
		.btt-filter-pill span {
			opacity: 0.75;
			margin-left: 2px;
		}
		.btt-filter-pill.active {
			background: var(--card-bg, #ffffff);
			color: var(--text-color, #0f172a);
			font-weight: 600;
			box-shadow: 0 1px 2px rgba(0,0,0,0.06);
		}
		.btt-session-table-scroll {
			max-height: 320px;
			overflow-y: auto;
		}
		.btt-status-tag {
			display: inline-flex;
			align-items: center;
			gap: 4px;
			padding: 2px 8px;
			border-radius: 6px;
			font-size: 11px;
			font-weight: 600;
			white-space: nowrap;
		}
		.btt-status-tag.success {
			background: #ecfdf5;
			color: #059669;
		}
		.btt-status-tag.warning {
			background: #fffbeb;
			color: #d97706;
		}
		.btt-status-tag.muted {
			background: #f1f5f9;
			color: #64748b;
		}
		[data-theme="dark"] .btt-status-tag.success {
			background: rgba(16, 185, 129, 0.2);
			color: #34d399;
		}
		.btt-note-cell {
			font-size: 12px;
			color: var(--text-muted, #64748b);
			line-height: 1.4;
		}

		/* ==========================================================================
		   BUTTONS & FOOTER CONTROLS
		   ========================================================================== */
		.btt-primary-btn {
			background: var(--btt-brand) !important;
			color: #ffffff !important;
			border: 1px solid var(--btt-brand) !important;
			border-radius: 8px !important;
			font-weight: 500 !important;
			box-shadow: 0 1px 2px rgba(0,0,0,0.1) !important;
		}
		.btt-primary-btn:hover:not(:disabled) {
			background: var(--btt-brand-hover) !important;
			border-color: var(--btt-brand-hover) !important;
		}
		.btt-outline-btn {
			background: var(--card-bg, #ffffff) !important;
			color: var(--text-color, #0f172a) !important;
			border: 1px solid var(--border-color, #cbd5e1) !important;
			border-radius: 7px !important;
			font-weight: 500 !important;
			font-size: 12px !important;
			padding: 4px 10px !important;
		}
		.btt-outline-btn:hover {
			background: var(--control-bg, #f8fafc) !important;
		}
		.btt-link-btn {
			background: transparent !important;
			border: none !important;
			color: var(--btt-brand-text) !important;
			font-size: 12px !important;
			font-weight: 500 !important;
			display: inline-flex !important;
			align-items: center !important;
			gap: 4px !important;
			padding: 2px 6px !important;
		}
		.btt-link-btn:hover {
			text-decoration: underline !important;
		}
		.btt-icon-btn {
			background: transparent;
			border: none;
			color: var(--text-muted, #94a3b8);
			padding: 5px;
			border-radius: 6px;
			display: inline-flex;
			align-items: center;
			justify-content: center;
			cursor: pointer;
			transition: all 0.15s;
		}
		.btt-icon-btn:hover:not(:disabled) {
			background: #fee2e2;
			color: #dc2626;
		}
		[data-theme="dark"] .btt-icon-btn:hover:not(:disabled) {
			background: rgba(220, 38, 38, 0.2);
			color: #f87171;
		}
		.btt-icon-btn:disabled {
			opacity: 0.3;
			cursor: not-allowed;
		}

		/* Modal footer summary */
		.btt-footer-summary {
			font-size: 12.5px;
			color: var(--text-muted, #64748b);
			display: flex;
			align-items: center;
			gap: 8px;
		}
		.btt-summary-chip {
			display: inline-block;
			padding: 2px 8px;
			border-radius: 6px;
			font-size: 11.5px;
		}
		.btt-summary-chip.btt-chip-success {
			background: #ecfdf5;
			color: #059669;
		}
		[data-theme="dark"] .btt-summary-chip.btt-chip-success {
			background: rgba(16, 185, 129, 0.14);
			color: #6ee7b7;
		}
		[data-theme="dark"] .btt-summary-chip.btt-chip-warning {
			background: rgba(217, 119, 6, 0.16);
			color: #fcd34d;
		}
		.btt-summary-chip.btt-chip-warning {
			background: #fffbeb;
			color: #d97706;
		}
		.btt-summary-chip.btt-chip-muted {
			background: #f1f5f9;
			color: #64748b;
		}

		/* Dialog Primary Button */
		.btt-dialog .btn-primary {
			background-color: var(--btt-brand) !important;
			background: var(--btt-brand) !important;
			border-color: var(--btt-brand) !important;
			color: #ffffff !important;
			border-radius: 8px !important;
			font-weight: 500 !important;
			padding: 6px 16px !important;
			box-shadow: 0 1px 2px rgba(0,0,0,0.12) !important;
			display: inline-flex !important;
			align-items: center !important;
		}
		.btt-dialog .btn-primary:hover:not(:disabled) {
			background-color: var(--btt-brand-hover) !important;
			background: var(--btt-brand-hover) !important;
			border-color: var(--btt-brand-hover) !important;
		}
		.btt-dialog .btn-primary:active:not(:disabled) {
			background-color: var(--btt-brand-active) !important;
			background: var(--btt-brand-active) !important;
		}

		/* ==========================================================================
		   CLASS PICKER
		   ========================================================================== */
		.btt-picker .modal-dialog { max-width: 880px !important; }
		.btt-picker .modal-body { padding: 20px 24px 12px !important; }
		.btt-picker-head {
			display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
			padding-bottom: 16px; margin-bottom: 16px; border-bottom: 1px solid var(--border-color, #e2e8f0);
		}
		.btt-picker-filters {
			display: grid; grid-template-columns: minmax(0, 1.6fr) repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px;
		}
		.btt-picker-filter .form-group { margin: 0 !important; }
		.btt-picker-filter input, .btt-picker-search input { height: 36px !important; border-radius: 8px !important; font-size: 13px !important; }
		.btt-picker-search { position: relative; }
		.btt-picker-search svg { position: absolute; left: 11px; top: 50%; transform: translateY(-50%); color: var(--text-muted, #64748b); pointer-events: none; z-index: 2; }
		.btt-picker-search input { padding-left: 32px !important; }
		.btt-picker-search input:focus { border-color: var(--btt-brand) !important; box-shadow: 0 0 0 2px var(--btt-brand-tint-border) !important; }
		.btt-picker-toolbar {
			display: flex; align-items: center; gap: 12px; padding: 8px 2px; font-size: 12.5px; color: var(--text-muted, #64748b);
		}
		.btt-picker-all-label { display: inline-flex; align-items: center; gap: 8px; margin: 0; cursor: pointer; color: var(--text-color, #0f172a); font-weight: 500; }
		.btt-picker-status { margin-left: auto; }
		.btt-picker .btt-pick-cb, .btt-picker .btt-picker-all { width: 16px; height: 16px; margin: 0; accent-color: var(--btt-brand); cursor: pointer; }
		.btt-picker input[type="checkbox"]:checked { background-color: var(--btt-brand); border-color: var(--btt-brand); }
		.btt-picker-list {
			border: 1px solid var(--border-color, #e2e8f0); border-radius: 12px; max-height: 46vh; overflow-y: auto;
			background: var(--card-bg, #ffffff);
		}
		.btt-pick-row {
			display: grid; grid-template-columns: 18px minmax(0, 1fr) minmax(0, 220px) auto; gap: 14px; align-items: center;
			padding: 12px 16px; margin: 0; cursor: pointer; font-weight: normal;
			border-top: 1px solid var(--border-color, #f1f5f9); transition: background 0.1s;
		}
		.btt-pick-row:first-child { border-top: none; }
		.btt-pick-row:hover { background: var(--control-bg, #f8fafc); }
		.btt-pick-row.is-checked { background: var(--btt-brand-tint); box-shadow: inset 3px 0 0 var(--btt-brand); }
		.btt-pick-row.is-added { cursor: default; opacity: 0.65; }
		.btt-pick-row.is-added:hover { background: transparent; }
		.btt-pick-title { font-weight: 600; font-size: 13.5px; color: var(--text-color, #0f172a); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		.btt-pick-meta { display: flex; align-items: center; gap: 6px; margin-top: 4px; min-width: 0; flex-wrap: wrap; }
		.btt-pick-programme { font-size: 12px; color: var(--text-muted, #64748b); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 320px; }
		.btt-pick-side { text-align: right; min-width: 0; }
		.btt-pick-term { font-size: 12px; font-weight: 500; color: var(--text-color, #0f172a); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
		.btt-pick-faculty { font-size: 12px; color: var(--text-muted, #64748b); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
		.btt-pick-added {
			font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 10px;
			background: var(--control-bg, #f1f5f9); color: var(--text-muted, #64748b);
		}
		.btt-picker-empty { padding: 40px 16px; text-align: center; }
		.btt-picker-more { text-align: center; padding: 10px 0 2px; }
		.btt-picker-more:empty { display: none; }
		@media (max-width: 768px) {
			.btt-picker-filters { grid-template-columns: 1fr 1fr; }
			.btt-picker-search { grid-column: 1 / -1; }
			.btt-pick-row { grid-template-columns: 18px minmax(0, 1fr) auto; }
			.btt-pick-side { display: none; }
		}

		.btt-picker-single .btt-picker-all-label { visibility: hidden; }

		/* ==========================================================================
		   SINGLE CLASS: EMPTY PICKER + SELECTED CARD
		   ========================================================================== */
		.btt-class-empty {
			display: flex; align-items: center; gap: 14px; width: 100%; text-align: left;
			padding: 16px 18px; border: 1.5px dashed var(--border-color, #e2e8f0); border-radius: 10px;
			background: transparent; cursor: pointer; transition: border-color 0.15s, background 0.15s;
		}
		.btt-class-empty:hover, .btt-class-empty:focus-visible {
			border-color: var(--btt-brand); background: var(--btt-brand-tint); outline: none;
		}
		.btt-class-empty-icon {
			width: 36px; height: 36px; border-radius: 8px; flex-shrink: 0;
			display: inline-flex; align-items: center; justify-content: center;
			background: var(--btt-brand-tint); color: var(--btt-brand-text);
		}
		.btt-class-empty-text { display: flex; flex-direction: column; gap: 2px; }
		.btt-class-empty-text .btt-empty-desc { margin: 0; max-width: none; }
		.btt-class-card {
			display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 12px 16px; align-items: start;
			padding: 14px 16px; border: 1px solid var(--border-color, #e2e8f0); border-radius: 10px;
		}
		.btt-class-card-main { min-width: 0; }
		.btt-class-card-actions { display: flex; align-items: center; gap: 6px; }
		.btt-class-card-faculty { grid-column: 1 / -1; }
		.btt-class-card-faculty .form-group { margin: 0 !important; }
		.btt-class-card-faculty .table-multiselect {
			min-height: 36px; height: auto !important; padding: 4px 8px; border-radius: 7px !important; font-size: 13px !important;
		}
		.btt-class-term { font-size: 12px; color: var(--text-muted, #64748b); }

		/* ==========================================================================
		   PREVIEW OVERVIEW (flat header + inline stats)
		   ========================================================================== */
		.btt-overview {
			display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
			padding: 4px 0 16px; margin-bottom: 16px; border-bottom: 1px solid var(--border-color, #e2e8f0);
		}
		.btt-ov-info { min-width: 0; }
		.btt-overview .btt-overview-range { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 4px; }
		.btt-ov-stats { display: flex; gap: 28px; }
		.btt-ov-stat { text-align: right; }
		.btt-ov-num { font-size: 22px; font-weight: 700; line-height: 1.1; color: var(--text-color, #0f172a); font-variant-numeric: tabular-nums; }
		.btt-ov-label { font-size: 12px; color: var(--text-muted, #64748b); margin-top: 2px; }
		.btt-ov-stat.primary .btt-ov-num { color: var(--btt-brand-text); }
		.btt-ov-stat.warning .btt-ov-num { color: #d97706; }
		.btt-alerts { display: flex; flex-direction: column; gap: 8px; margin-bottom: 16px; }
		.btt-alerts .btt-alert { margin-top: 0; }

		@keyframes btt-spin {
			from { transform: rotate(0deg); }
			to { transform: rotate(360deg); }
		}
		.btt-spin {
			animation: btt-spin 1s linear infinite;
		}

		/* Responsive */
		@media (max-width: 820px) {
			.btt-table-head { display: none; }
			.btt-table-row { grid-template-columns: 1fr 36px; }
			.btt-table-row .btt-col-faculty { grid-column: 1 / 2; }
			.btt-slot-venue-wrap { width: 100%; max-width: 100%; flex-basis: 100%; }
			.btt-stats-grid { grid-template-columns: 1fr 1fr; }
			.btt-ov-stats { gap: 20px; }
			.btt-ov-stat { text-align: left; }
		}
	</style>`).appendTo("head");
}
