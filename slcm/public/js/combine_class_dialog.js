// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/* --------------------------------------------------------------------
   Combine Class Dialog: select multiple Classes, review their faculty and
   combined student roster, edit session faculty, and schedule shared
   Time Table + Attendance Session series - one per time slot, laid out with
   the slot editor shared with Bulk Time Table (reflected in Student &
   Faculty portals).
   Server side: slcm.slcm.doctype.time_table.combined_class
-------------------------------------------------------------------- */

frappe.provide("slcm.classes");

const CC_METHOD = "slcm.slcm.doctype.time_table.combined_class.";
const CC_ESC = (v) => frappe.utils.escape_html(v == null ? "" : String(v));

function cc_date(d) {
	return d ? frappe.datetime.str_to_user(d) : "";
}

function cc_time(t) {
	if (!t) return "";
	const [h, m] = String(t).split(":").map(Number);
	return `${h % 12 || 12}:${String(m || 0).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

function cc_faculty_rows(ids) {
	return (ids || []).map((f) => ({ faculty: String(f) }));
}

slcm.classes.open_combine_class = (class_names, listview) => {
	slcm.classes.inject_btt_style?.();
	cc_inject_css();
	Promise.resolve(frappe.model.with_doctype("Class Faculty")).finally(() => {
		new slcm.classes.CombineClassDialog(class_names || [], listview).show();
	});
};

slcm.classes.CombineClassDialog = class CombineClassDialog {
	constructor(initial_classes, listview) {
		this.listview = listview || null;
		this.class_names = [...new Set((initial_classes || []).filter(Boolean))];
		this.info = null;
		this.plan = null;
		this.payload = null;
		this.view = "setup"; // "setup" | "preview"
		this.is_busy = false;
		this.loading_info = false;
		this.load_error = null;
		this.request_no = 0;

		this.student_query = "";
		this.student_class_filter = "all";
		this.preview_filter = "all";
		this.title_edited = false;
		this.faculty_edited = false;
		this.last_suggested_title = "";
		this.capacity_request = 0;

		this.make();
		if (this.class_names.length) {
			this.load_info();
		} else {
			this.render_classes();
			this.render_faculty_reset();
			this.render_students();
			this.render_term();
			this.update_footer_summary();
		}
	}

	show() {
		this.dialog.show();
	}

	make() {
		const me = this;
		this.dialog = new frappe.ui.Dialog({
			title: __("Combine Class"),
			size: "extra-large",
			fields: [
				{ fieldname: "steps_html", fieldtype: "HTML" },

				// Section 1: Classes to Combine (full width inside section)
				{ fieldtype: "Section Break", fieldname: "sb_classes", label: __("Classes to Combine") },
				{ fieldname: "classes_html", fieldtype: "HTML" },

				// Section 2: Two-column Frappe layout -> Left: Session Faculty, Right: Combined Roster
				{ fieldtype: "Section Break", fieldname: "sb_faculty_roster", label: __("Session Faculty & Student Roster") },
				{
					fieldname: "faculty",
					fieldtype: "Table MultiSelect",
					label: __("Session Faculty"),
					options: "Class Faculty",
					reqd: 1,
					description: __("Auto-filled from the selected classes' faculty. Edit anyone taking this combined session; the first listed is the lead faculty."),
					onchange: () => {
						if (!me._setting_faculty) me.faculty_edited = true;
						me.render_faculty_reset();
						me.update_footer_summary();
					},
				},
				{ fieldname: "faculty_actions_html", fieldtype: "HTML" },
				{ fieldtype: "Column Break", fieldname: "cb_roster" },
				{ fieldname: "students_html", fieldtype: "HTML" },

				// Section 3: Session details
				{ fieldtype: "Section Break", fieldname: "sb_schedule", label: __("Session Details") },
				{
					fieldname: "title",
					fieldtype: "Data",
					label: __("Title"),
					reqd: 1,
					length: 500,
					onchange: () => {
						if (!me._setting_title) {
							const val = (me.dialog.get_value("title") || "").trim();
							me.title_edited = Boolean(val && val !== me.last_suggested_title);
						}
					},
				},
				{ fieldtype: "Column Break", fieldname: "cb_schedule_color" },
				{
					fieldname: "color",
					fieldtype: "Color",
					label: __("Time Table Color"),
					description: __("Colour of these classes on the calendars."),
				},

				// Section 4: Date & Recurrence, Time Slots, Exclusions (as in Bulk Time Table)
				{ fieldtype: "Section Break", fieldname: "sb_dates", label: __("Date & Recurrence") },
				{
					fieldname: "schedule_date",
					fieldtype: "Date",
					label: __("Start Date"),
					reqd: 1,
					default: frappe.datetime.get_today(),
					description: __("Date of the first combined session. If that day is not free, the schedule starts on the next free date."),
					onchange: () => {
						me.slots?.set_default_day();
						me.update_footer_summary();
					},
				},
				{ fieldtype: "Column Break", fieldname: "cb_repeat" },
				{
					fieldname: "repeat_frequency",
					fieldtype: "Select",
					label: __("Repeat Frequency"),
					options: ["Weekly", "Daily", "Monthly", "Never"].join("\n"),
					default: "Weekly",
					onchange: () => me.on_repeat_change(),
				},
				{ fieldtype: "Column Break", fieldname: "cb_till" },
				{
					fieldname: "repeats_till",
					fieldtype: "Date",
					label: __("Repeats Till"),
					depends_on: "eval:doc.repeat_frequency != 'Never'",
					mandatory_depends_on: "eval:doc.repeat_frequency != 'Never'",
					onchange: () => me.update_footer_summary(),
				},
				{ fieldtype: "Section Break", fieldname: "sb_slots", label: __("Time Slots & Schedule") },
				{ fieldname: "slots_html", fieldtype: "HTML" },
				...slcm.timetable.exclusion_fields(() => me.slots?.render()),

				// Section 5: Two-column Term window & Institutional Calendar Holidays
				{ fieldtype: "Section Break", fieldname: "sb_term", label: __("Academic Term & Holidays") },
				{ fieldname: "term_html", fieldtype: "HTML" },
				{ fieldtype: "Column Break", fieldname: "cb_holidays" },
				{ fieldname: "holidays_html", fieldtype: "HTML" },

				// Step 2: Preview & Create
				{ fieldtype: "Section Break", fieldname: "sb_preview" },
				{ fieldname: "preview_html", fieldtype: "HTML" },
			],
		});

		const $w = this.dialog.$wrapper.addClass("ccd-dialog");

		// Footer summary pill positioned cleanly in Frappe's modal footer
		this.dialog.footer.removeClass("hide");
		this.$footer_summary = $(`<div class="ccd-footer-summary" aria-live="polite"></div>`).prependTo(this.dialog.footer);

		// Busy guard & Esc to return to step 1
		const hide = this.dialog.hide.bind(this.dialog);
		this.dialog.hide = (...args) => (this.is_busy ? this.nudge_busy() : hide(...args));
		$w.on("hide.bs.modal", (e) => {
			if (this.is_busy) {
				e.preventDefault();
				this.nudge_busy();
			}
		});
		slcm.dialog?.back_on_escape(this.dialog, () => {
			if (this.view === "setup" || this.is_busy) return false;
			this.set_view("setup");
			return true;
		});

		// Step navigation
		$w.on("click", ".ccd-step-btn", (e) => {
			const target = $(e.currentTarget).attr("data-view");
			if (target === "setup") this.set_view("setup");
			else if (target === "preview" && this.plan) this.set_view("preview");
		});

		// Classes events
		$w.on("click", ".ccd-add-classes", () => this.pick_classes());
		$w.on("click", ".ccd-remove-class", (e) => this.remove_class($(e.currentTarget).attr("data-class")));
		$w.on("click", ".ccd-retry-load", () => this.load_info());
		$w.on("click", ".ccd-reset-faculty", () => this.reset_faculty());

		// Roster search & filter events
		$w.on("input", ".ccd-stu-search", (e) => {
			this.student_query = (e.currentTarget.value || "").trim().toLowerCase();
			this.render_students_table();
		});
		$w.on("click", ".ccd-stu-filter", (e) => {
			this.student_class_filter = $(e.currentTarget).attr("data-class") || "all";
			this.render_students();
		});

		// Preview table filter events
		$w.on("click", ".ccd-preview-filter", (e) => {
			this.preview_filter = $(e.currentTarget).attr("data-filter") || "all";
			this.render_preview_table();
		});

		this.slots = new slcm.timetable.SlotEditor({
			$wrapper: this.dialog.fields_dict.slots_html.$wrapper,
			get_repeat: () => this.dialog.get_value("repeat_frequency"),
			get_start_date: () => this.dialog.get_value("schedule_date"),
			get_repeats_till: () => this.dialog.get_value("repeats_till"),
			skip_weekly_off: () => cint(this.dialog.get_value("skip_holidays")),
			on_change: () => this.update_footer_summary(),
			on_venue_change: () => this.check_capacity(),
		});

		this.render_steps();
		this.set_view("setup");
	}

	nudge_busy() {
		this.dialog.$wrapper.find(".slcm-busy-card").addClass("nudge");
		setTimeout(() => this.dialog.$wrapper.find(".slcm-busy-card").removeClass("nudge"), 350);
	}

	/* ---------- View & Navigation ---------- */

	set_view(view) {
		this.view = view;
		const is_setup = view === "setup";

		["sb_classes", "sb_faculty_roster", "sb_schedule", "sb_dates", "sb_slots", "sb_skip", "sb_term"].forEach((s) => {
			$(this.dialog.fields_dict[s].wrapper).toggle(is_setup);
		});
		$(this.dialog.fields_dict.sb_preview.wrapper).toggle(!is_setup);

		this.render_steps();
		this.dialog.$wrapper.find(".modal-body").scrollTop(0);

		if (is_setup) {
			this.set_actions(
				__("Preview Schedule") + " →",
				() => this.preview(),
				__("Cancel"),
				() => this.dialog.hide()
			);
		} else {
			const summary = (this.plan && this.plan.summary) || {};
			const create_count = summary.create || 0;
			const can_create = create_count > 0 && create_count <= summary.max_sessions;
			const primary_label = can_create
				? __("Schedule {0} {1}", [create_count, create_count === 1 ? __("Session") : __("Sessions")])
				: __("Nothing to Schedule");

			this.set_actions(
				primary_label,
				() => this.create(),
				"← " + __("Back to Setup"),
				() => this.set_view("setup")
			);
			this.toggle_primary(can_create);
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

	render_steps() {
		const is_setup = this.view === "setup";
		const class_count = this.class_names.length;
		const student_count = (this.info && this.info.students && this.info.students.length) || 0;

		this.dialog.fields_dict.steps_html.$wrapper.html(`
			<div class="ccd-steps-bar" role="navigation" aria-label="${__("Combine Class Steps")}">
				<div class="ccd-steps">
					<button type="button" class="ccd-step ccd-step-btn ${is_setup ? "active" : "done"}" data-view="setup" ${is_setup ? 'aria-current="step"' : ""}>
						<span class="ccd-step-no">${is_setup ? "1" : "✓"}</span>
						<span class="ccd-step-label">${__("Classes, Roster & Schedule")}</span>
					</button>
					<span class="ccd-step-line" aria-hidden="true"></span>
					<button type="button" class="ccd-step ccd-step-btn ${!is_setup ? "active" : ""}" data-view="preview" ${!this.plan ? "disabled" : ""} ${!is_setup ? 'aria-current="step"' : ""}>
						<span class="ccd-step-no">2</span>
						<span class="ccd-step-label">${__("Preview & Schedule")}</span>
					</button>
				</div>
				<div class="ccd-context-badges">
					<span class="ccd-ctx-pill ${class_count >= 2 ? "ready" : ""}">${class_count} ${class_count === 1 ? __("Class") : __("Classes")}</span>
					${student_count ? `<span class="ccd-ctx-pill ready">${student_count} ${student_count === 1 ? __("Student") : __("Students")}</span>` : ""}
				</div>
			</div>
		`);
	}

	/* ---------- Step 1: Class Selection & Info Loading ---------- */

	pick_classes() {
		const Picker = slcm.classes.ClassPicker;
		if (!Picker) {
			frappe.msgprint(__("Class Picker is not loaded. Refresh the page and try again."));
			return;
		}
		const default_term = (this.info && this.info.classes && this.info.classes[0] && this.info.classes[0].academic_term) || "";
		new Picker({
			added: this.class_names,
			default_term,
			on_add: (names) => this.add_classes(names),
		}).show();
	}

	add_classes(names) {
		const existing = new Set(this.class_names);
		const added = (names || []).filter((n) => n && !existing.has(n));
		if (!added.length) return;
		this.class_names.push(...added);
		this.plan = null;
		this.load_info();
	}

	remove_class(name) {
		this.class_names = this.class_names.filter((c) => c !== name);
		if (this.student_class_filter === name) this.student_class_filter = "all";
		this.plan = null;
		if (!this.class_names.length) {
			this.info = null;
			this.load_error = null;
			this.apply_info_defaults();
			this.render_steps();
			this.render_classes();
			this.render_faculty_reset();
			this.render_students();
			this.render_term();
			this.check_capacity();
			this.update_footer_summary();
			return;
		}
		this.load_info();
	}

	reset_faculty() {
		this.faculty_edited = false;
		this.apply_info_defaults();
		this.render_faculty_reset();
	}

	load_info() {
		const req = ++this.request_no;
		this.loading_info = true;
		this.load_error = null;
		this.render_classes();
		this.render_students();

		frappe.call({
			method: CC_METHOD + "get_combine_classes_info",
			args: { class_names: this.class_names },
			callback: (r) => {
				if (req !== this.request_no) return;
				this.loading_info = false;
				this.info = r.message || null;
				this.apply_info_defaults();
				this.render_steps();
				this.render_classes();
				this.render_faculty_reset();
				this.render_students();
				this.limit_dates_to_term();
				this.render_term();
				this.check_capacity();
				this.update_footer_summary();
			},
			error: () => {
				if (req !== this.request_no) return;
				this.loading_info = false;
				this.load_error = __("Could not load details for the selected classes.");
				this.render_classes();
				this.render_students();
			},
		});
	}

	apply_info_defaults() {
		const info = this.info;
		if (!info || !info.classes || !info.classes.length) {
			if (!this.title_edited) {
				this._setting_title = true;
				this.last_suggested_title = "";
				Promise.resolve(this.dialog.set_value("title", "")).finally(() => {
					this._setting_title = false;
				});
			}
			if (!this.faculty_edited) {
				this._setting_faculty = true;
				Promise.resolve(this.dialog.set_value("faculty", [])).finally(() => {
					this._setting_faculty = false;
				});
			}
			return;
		}

		// Auto-fill title unless the user typed a custom title
		if (!this.title_edited) {
			this._setting_title = true;
			this.last_suggested_title = info.suggested_title || "";
			Promise.resolve(this.dialog.set_value("title", this.last_suggested_title)).finally(() => {
				this._setting_title = false;
			});
		}

		// Pre-fill Session Faculty from selected classes (preserving manual edits)
		if (!this.faculty_edited) {
			const facs = info.faculty || [];
			Promise.all(
				facs.map((f) => {
					const label = info.faculty_names && info.faculty_names[f];
					if (label) frappe.utils.add_link_title("Faculty", f, label);
					return frappe.utils.fetch_link_title("Faculty", f);
				})
			)
				.catch(() => null)
				.then(() => {
					if (this.faculty_edited) return;
					this._setting_faculty = true;
					Promise.resolve(this.dialog.set_value("faculty", cc_faculty_rows(facs))).finally(() => {
						this._setting_faculty = false;
						this.render_faculty_reset();
						this.update_footer_summary();
					});
				});
		}

		// Constrain default dates to overlapping term dates
		const { term_start_date: start, term_end_date: end, has_overlap } = info;
		if (has_overlap && start && end) {
			const today = frappe.datetime.get_today();
			const cur_start = this.dialog.get_value("schedule_date");
			if (!cur_start || cur_start < start || cur_start > end) {
				const first = today < start ? start : today > end ? start : today;
				this.dialog.set_value("schedule_date", first);
			}
			if (!this.dialog.get_value("repeats_till") || this.dialog.get_value("repeats_till") > end) {
				this.dialog.set_value("repeats_till", end);
			}
		}
	}

	render_faculty_reset() {
		const $w = this.dialog.fields_dict.faculty_actions_html.$wrapper;
		const default_facs = (this.info && this.info.faculty) || [];
		if (!this.faculty_edited || !default_facs.length) {
			$w.empty();
			return;
		}
		$w.html(`
			<div class="ccd-faculty-reset-row">
				<button type="button" class="btn btn-xs btn-default ccd-reset-faculty">
					${__("Reset to classes' faculty ({0})", [default_facs.length])}
				</button>
			</div>
		`);
	}

	render_classes() {
		const $area = this.dialog.fields_dict.classes_html.$wrapper;
		const classes = (this.info && this.info.classes) || [];
		const count = this.class_names.length;

		let body = "";
		if (this.loading_info) {
			body = `<div class="ccd-state-box" role="status" aria-live="polite">
				<div class="slcm-spinner" style="margin:0 auto 10px;"></div>
				<div class="ccd-state-title">${__("Loading class details, faculty, and combined student roster...")}</div>
			</div>`;
		} else if (this.load_error) {
			body = `<div class="ccd-banner bad" role="alert">
				<span>${CC_ESC(this.load_error)}</span>
				<button type="button" class="btn btn-xs btn-default ccd-retry-load">${__("Retry")}</button>
			</div>`;
		} else if (!count) {
			body = `<div class="ccd-empty-box">
				<div class="ccd-empty-title">${__("No classes selected yet")}</div>
				<div class="ccd-empty-desc">${__("Select 2 or more classes to view their assigned faculty, combine their student rosters, and schedule one shared session.")}</div>
				<button type="button" class="btn btn-sm btn-primary ccd-add-classes mt-3">
					+ ${__("Add Classes")}
				</button>
			</div>`;
		} else {
			const items = classes
				.map((c) => {
					const group = c.section ? `${__("Sec")} ${c.section}` : c.group_name || "";
					const fac_pills = (c.faculty_items || []).length
						? c.faculty_items
								.map((f) => `<span class="ccd-pill" title="${CC_ESC(f.faculty)}">${CC_ESC(f.faculty_name)}</span>`)
								.join("")
						: `<span class="ccd-muted">${__("No faculty assigned")}</span>`;
					const term_range =
						c.term_start_date && c.term_end_date
							? `${cc_date(c.term_start_date)} – ${cc_date(c.term_end_date)}`
							: "";

					return `<div class="ccd-class-item" data-class="${CC_ESC(c.name)}">
						<div class="ccd-class-main">
							<div class="ccd-class-title-row">
								<span class="ccd-class-course">${CC_ESC(c.course_name)}</span>
								<span class="ccd-stu-badge">${c.student_count} ${c.student_count === 1 ? __("student") : __("students")}</span>
							</div>
							<div class="ccd-class-meta-row">
								<span class="ccd-id-pill">${CC_ESC(c.name)}</span>
								${group ? `<span class="ccd-sec-pill">${CC_ESC(group)}</span>` : ""}
								${c.programme_name ? `<span class="ccd-muted">${CC_ESC(c.programme_name)}</span>` : ""}
								${c.term_name ? `<span class="ccd-muted">· ${CC_ESC(c.term_name)}${term_range ? ` (${CC_ESC(term_range)})` : ""}</span>` : ""}
							</div>
						</div>
						<div class="ccd-class-faculty">
							<div class="ccd-sub-label">${__("Class Faculty")}</div>
							<div class="ccd-fac-chips">${fac_pills}</div>
						</div>
						<div class="ccd-class-remove">
							<button type="button" class="btn btn-xs btn-default ccd-remove-btn ccd-remove-class" data-class="${CC_ESC(c.name)}" aria-label="${__("Remove {0}", [c.name])}" title="${__("Remove class")}">
								×
							</button>
						</div>
					</div>`;
				})
				.join("");

			const min_hint =
				count === 1
					? `<div class="ccd-banner warn mt-2 mb-0" role="status">
						<span>${__("Select at least one more class (minimum 2 classes required for a combined session).")}</span>
					</div>`
					: "";

			const term_warn =
				this.info && this.info.term_warning
					? `<div class="ccd-banner ${this.info.has_overlap ? "warn" : "bad"} mt-2 mb-0" role="alert">
						<span>${CC_ESC(this.info.term_warning)}</span>
					</div>`
					: "";

			body = `<div class="ccd-class-list">${items}</div>${min_hint}${term_warn}`;
		}

		$area.html(`
			<div class="ccd-classes-toolbar">
				<span class="ccd-toolbar-help">${__("Pick 2+ classes to share one Time Table slot and combined Attendance Session.")}</span>
				<button type="button" class="btn btn-sm btn-default ccd-add-classes">
					+ ${__("Add Classes")}
				</button>
			</div>
			${body}
		`);
	}

	render_students() {
		const $area = this.dialog.fields_dict.students_html.$wrapper;
		const students = (this.info && this.info.students) || [];
		const classes = (this.info && this.info.classes) || [];

		if (this.loading_info) {
			$area.html(`
				<div class="form-group">
					<label class="control-label">${__("Combined Student Roster")}</label>
					<div class="ccd-roster-card"><div class="ccd-roster-empty">${__("Loading student roster...")}</div></div>
				</div>
			`);
			return;
		}

		if (!this.class_names.length) {
			$area.html(`
				<div class="form-group">
					<label class="control-label">${__("Combined Student Roster")}</label>
					<div class="ccd-roster-card"><div class="ccd-roster-empty">${__("Select classes above to preview the combined student roster.")}</div></div>
				</div>
			`);
			return;
		}

		const pills = [
			`<button type="button" class="ccd-filter-pill ccd-stu-filter ${this.student_class_filter === "all" ? "active" : ""}" data-class="all">${__("All")} <span>${students.length}</span></button>`,
			...classes.map((c) => {
				const short = c.section ? `${__("Sec")} ${c.section}` : c.group_name || c.name;
				return `<button type="button" class="ccd-filter-pill ccd-stu-filter ${this.student_class_filter === c.name ? "active" : ""}" data-class="${CC_ESC(c.name)}" title="${CC_ESC(c.course_name)}">${CC_ESC(short)} <span>${c.student_count}</span></button>`;
			}),
		].join("");

		$area.html(`
			<div class="form-group" role="region" aria-label="${__("Combined Student Roster")}">
				<div class="ccd-roster-top">
					<label class="control-label mb-0">${__("Combined Student Roster")} <span class="ccd-count-pill">${students.length}</span></label>
					<input type="search" class="form-control input-xs ccd-stu-search" value="${CC_ESC(this.student_query)}" placeholder="${__("Search student or ID...")}" autocomplete="off" aria-label="${__("Search combined student roster")}">
				</div>
				<div class="ccd-roster-card">
					<div class="ccd-roster-filters">${pills}</div>
					<div class="ccd-roster-table-wrap"></div>
				</div>
				<p class="help-box small text-muted">${__("Read-only preview from all selected classes. Attendance still counts toward each student's own class.")}</p>
			</div>
		`);
		this.render_students_table();
	}

	render_students_table() {
		const $wrap = this.dialog.fields_dict.students_html.$wrapper.find(".ccd-roster-table-wrap");
		const students = (this.info && this.info.students) || [];
		const q = this.student_query;
		const cls_filter = this.student_class_filter;

		const filtered = students.filter((s) => {
			if (cls_filter !== "all" && !(s.all_classes || [s.class_name]).includes(cls_filter)) return false;
			if (!q) return true;
			return [s.student_name, s.student_id, s.student, s.class_label, s.class_name]
				.some((v) => String(v || "").toLowerCase().includes(q));
		});

		if (!students.length) {
			$wrap.html(`<div class="ccd-roster-empty">${__("No enrolled students found in the selected classes.")}</div>`);
			return;
		}
		if (!filtered.length) {
			$wrap.html(`<div class="ccd-roster-empty">${__("No students match your current filter.")}</div>`);
			return;
		}

		const rows = filtered
			.map(
				(s, idx) => `<tr>
					<td class="text-muted">${idx + 1}</td>
					<td><div class="ccd-stu-name">${CC_ESC(s.student_name)}</div></td>
					<td class="ccd-id-cell">${CC_ESC(s.student_id || s.student)}</td>
					<td>
						<div class="ccd-stu-classes">
							${(s.class_labels || [s.class_label]).map((lbl, i) => `<span class="ccd-sec-pill" title="${CC_ESC((s.all_classes || [s.class_name])[i] || "")}">${CC_ESC(lbl)}</span>`).join(" ")}
						</div>
					</td>
				</tr>`
			)
			.join("");

		$wrap.html(`
			<table class="ccd-table ccd-stu-table">
				<thead>
					<tr>
						<th style="width:40px;">#</th>
						<th>${__("Student")}</th>
						<th style="width:125px;">${__("ID")}</th>
						<th>${__("Class")}</th>
					</tr>
				</thead>
				<tbody>${rows}</tbody>
			</table>
		`);
	}

	/* ---------- Schedule Controls ---------- */

	on_repeat_change() {
		const freq = this.dialog.get_value("repeat_frequency");
		if (freq && freq !== "Never" && !this.dialog.get_value("repeats_till") && this.info && this.info.term_end_date) {
			this.dialog.set_value("repeats_till", this.info.term_end_date);
		}
		this.slots?.render();
		this.update_footer_summary();
	}

	/** Warn under the slots about any chosen venue with fewer seats than the
	 * combined roster. */
	check_capacity() {
		const venues = this.slots ? this.slots.venues() : [];
		const total = (this.info && this.info.students && this.info.students.length) || 0;
		const req = ++this.capacity_request;
		if (!venues.length || !total) {
			this.slots?.set_note("");
			return;
		}
		frappe.db.get_list("Venue Master", { filters: { name: ["in", venues] }, fields: ["name", "capacity"], limit: venues.length })
			.then((rows) => {
				if (req !== this.capacity_request) return;
				const small = rows.filter((r) => cint(r.capacity) && cint(r.capacity) < total);
				this.slots.set_note(small.length
					? `<div class="tts-warn" role="status">${__("Fewer seats than the combined roster ({0} students): {1}", [
						total, small.map((r) => `${CC_ESC(r.name)} (${cint(r.capacity)})`).join(", ")])}</div>`
					: "");
			});
	}

	limit_dates_to_term() {
		const { term_start_date: start, term_end_date: end, has_overlap } = this.info || {};
		if (!(has_overlap && start && end)) return;
		["schedule_date", "repeats_till"].forEach((f) => {
			const dp = this.dialog.fields_dict[f].datepicker;
			if (dp) dp.update({ minDate: frappe.datetime.str_to_obj(start), maxDate: frappe.datetime.str_to_obj(end) });
		});
		this.dialog.set_df_property(
			"repeats_till",
			"description",
			__("Last date of the series, within the term ({0} – {1}).", [cc_date(start), cc_date(end)])
		);
	}

	render_term() {
		const $term = this.dialog.fields_dict.term_html.$wrapper;
		const $holidays = this.dialog.fields_dict.holidays_html.$wrapper;
		const info = this.info;
		if (!info || !info.classes || !info.classes.length) {
			$term.html(`<p class="text-muted small mb-0">${__("Select classes to view their overlapping Academic Term window.")}</p>`);
			$holidays.empty();
			return;
		}

		const { term_name, term_start_date: start, term_end_date: end, holidays = [] } = info;
		const range = start && end ? `${cc_date(start)} – ${cc_date(end)}` : "";
		$term.html(`
			<div class="ccd-term-card">
				<div class="ccd-sub-label">${__("Academic Term")}</div>
				<div class="ccd-term-name">${CC_ESC(term_name || "—")}</div>
				${range ? `<div class="ccd-term-range">${CC_ESC(range)}</div>` : ""}
				<p class="help-box small text-muted mb-0 mt-2">${__("Combined sessions must fall within the overlapping term dates. Holidays and weekly offs are skipped unless unticked under Calendar Exclusions.")}</p>
			</div>
		`);

		if (!holidays.length) {
			$holidays.html(`
				<div class="form-group mb-0">
					<label class="control-label">${__("Holidays in this term")}</label>
					<div class="ccd-roster-empty ccd-holidays-empty">${__("No holidays recorded in the Institutional Calendar for this term.")}</div>
				</div>
			`);
			return;
		}

		const rows = holidays
			.map((h) => {
				const same = h.start_date === h.end_date;
				const dates = same ? cc_date(h.start_date) : `${cc_date(h.start_date)} – ${cc_date(h.end_date)}`;
				return `<tr><td class="text-nowrap">${dates}</td><td>${CC_ESC(h.name1)}</td></tr>`;
			})
			.join("");

		$holidays.html(`
			<div class="form-group mb-0">
				<label class="control-label">${__("Holidays in this term ({0})", [holidays.length])}</label>
				<div class="ccd-holidays-wrap">
					<table class="ccd-table">
						<thead><tr><th>${__("Date")}</th><th>${__("Holiday")}</th></tr></thead>
						<tbody>${rows}</tbody>
					</table>
				</div>
			</div>
		`);
	}

	/* ---------- Step 2: Preview & Create ---------- */

	collect_payload() {
		if (this.class_names.length < 2) {
			frappe.msgprint(__("Please select at least 2 classes to combine."));
			return null;
		}
		if (this.info && !this.info.has_overlap) {
			frappe.msgprint(__("The selected classes do not have overlapping Academic Term dates."));
			return null;
		}
		const v = this.dialog.get_values();
		if (!v) return null;
		const faculty = (v.faculty || []).map((r) => r.faculty).filter(Boolean);
		if (!faculty.length) {
			frappe.msgprint(__("Please select at least one Session Faculty."));
			return null;
		}
		const repeat = v.repeat_frequency || "Never";
		if (repeat !== "Never" && v.repeats_till && v.repeats_till < v.schedule_date) {
			frappe.msgprint(__("Repeats Till cannot be before the Start Date."));
			return null;
		}
		const { slots, error } = this.slots.values();
		if (error) {
			frappe.msgprint(error);
			return null;
		}
		return {
			combined_classes: this.class_names,
			faculty,
			title: (v.title || "").trim(),
			color: v.color || "",
			start_date: v.schedule_date,
			repeat,
			repeats_till: repeat !== "Never" ? v.repeats_till : null,
			slots,
			...slcm.timetable.exclusion_values(this.dialog),
		};
	}

	preview() {
		if (this.is_busy) return;
		const payload = this.collect_payload();
		if (!payload) return;

		this.is_busy = true;
		slcm.dialog
			.run_busy(
				this.dialog,
				__("Checking holidays, venues, and faculty availability..."),
				() => frappe.call({ method: CC_METHOD + "preview_combine_class", args: { data: payload } }),
				{ note: false }
			)
			.then((res) => {
				this.is_busy = false;
				if (!res) return;
				this.payload = payload;
				this.plan = res;
				this.preview_filter = res.summary.skipped || res.summary.warnings ? "issues" : "all";
				this.render_preview();
				this.set_view("preview");
			});
	}

	render_preview() {
		const { summary, sessions } = this.plan;
		const p = this.payload;
		const students_total = (this.info && this.info.students && this.info.students.length) || 0;
		const faculty_labels = p.faculty
			.map((f) => frappe.utils.get_link_title?.("Faculty", f) || this.info?.faculty_names?.[f] || f)
			.join(", ");
		const range = p.repeat === "Never"
			? cc_date(p.start_date)
			: `${cc_date(summary.start_date)} → ${cc_date(summary.end_date)}`;
		const stat = (num, label, tone) => `<div class="ccd-ov-stat ${tone || ""}"><div class="ccd-ov-num">${num}</div><div class="ccd-ov-label">${label}</div></div>`;

		this.dialog.fields_dict.preview_html.$wrapper.html(`
			<div class="ccd-overview">
				<div class="ccd-ov-info">
					<div class="ccd-preview-meta-title">${CC_ESC(p.title)}</div>
					<div class="ccd-muted mt-1">
						${CC_ESC(p.repeat === "Never" ? __("One-time") : __(p.repeat))} · ${range} · ${CC_ESC(faculty_labels || "—")}
					</div>
				</div>
				<div class="ccd-ov-stats">
					${stat(summary.create, __("To schedule"), "primary")}
					${stat(summary.warnings, __("Warnings"), summary.warnings ? "warning" : "")}
					${stat(summary.skipped, __("Skipped"))}
					${stat(students_total, __("Students"))}
				</div>
			</div>

			${this.preview_banner_html(summary, students_total)}

			<div class="ccd-week-card">
				<div class="ccd-week-head">
					<div class="ccd-preview-meta-title">${__("Week Preview")}</div>
					<div class="ccd-muted">${__("How the combined sessions fall in a week. Nothing is saved until you schedule.")}</div>
				</div>
				<div class="ccd-week-preview"></div>
			</div>

			<div class="ccd-roster-top mb-2 mt-3">
				<label class="control-label mb-0">${__("Session-by-Session Schedule")}</label>
				<div class="ccd-roster-filters inline">
					<button type="button" class="ccd-filter-pill ccd-preview-filter" data-filter="all">${__("All")} <span>${sessions.length}</span></button>
					<button type="button" class="ccd-filter-pill ccd-preview-filter" data-filter="create">${__("Will Schedule")} <span>${summary.create}</span></button>
					<button type="button" class="ccd-filter-pill ccd-preview-filter" data-filter="issues">${__("Skipped / Warnings")} <span>${summary.skipped + summary.warnings}</span></button>
				</div>
			</div>
			<div class="ccd-preview-table-wrap"></div>
		`);
		new slcm.timetable.WeekPreview({
			$wrapper: this.dialog.$wrapper.find(".ccd-week-preview"),
			sessions,
			start_date: summary.start_date,
			end_date: summary.end_date,
		});
		this.render_preview_table();
	}

	preview_banner_html(summary, students_total) {
		if (!summary.create) {
			return `<div class="ccd-banner bad" role="alert">${__("Every date was skipped. Go back to setup and change the dates, slots or exclusions.")}</div>`;
		}
		if (summary.create > summary.max_sessions) {
			return `<div class="ccd-banner bad" role="alert">${__("This would schedule {0} sessions; the limit is {1}. Please shorten the date range.", [summary.create, summary.max_sessions])}</div>`;
		}
		if (summary.warnings) {
			return `<div class="ccd-banner warn" role="status">${__("{0} session(s) have faculty overlap warnings. They will still be scheduled.", [summary.warnings])}</div>`;
		}
		return `<div class="ccd-banner ok" role="status">${__("Ready to schedule {0} combined session(s) for {1} students.", [summary.create, students_total])}</div>`;
	}

	render_preview_table() {
		const $wrap = this.dialog.fields_dict.preview_html.$wrapper;
		$wrap.find(".ccd-preview-filter").each((_, el) => $(el).toggleClass("active", $(el).attr("data-filter") === this.preview_filter));
		const sessions = (this.plan && this.plan.sessions) || [];
		const filtered = sessions.filter((s) => {
			if (this.preview_filter === "create") return s.status !== "skipped";
			if (this.preview_filter === "issues") return s.status !== "ok";
			return true;
		});
		if (!filtered.length) {
			$wrap.find(".ccd-preview-table-wrap").html(`<div class="ccd-roster-empty">${__("No sessions match the selected filter.")}</div>`);
			return;
		}

		const badges = {
			ok: `<span class="ccd-badge ok">${__("Will Schedule")}</span>`,
			warning: `<span class="ccd-badge warn">${__("Faculty Overlap")}</span>`,
			skipped: `<span class="ccd-badge">${__("Skipped")}</span>`,
		};
		const rows = filtered
			.map((s) => `<tr>
				<td class="text-nowrap"><b>${cc_date(s.date)}</b><div class="ccd-muted">${__(s.weekday)}</div></td>
				<td class="text-nowrap">${cc_time(s.from_time)} – ${cc_time(s.to_time)}</td>
				<td>${CC_ESC(s.venue || "—")}</td>
				<td>${badges[s.status] || CC_ESC(s.status)}</td>
				<td class="ccd-muted">${CC_ESC(s.reason || "—")}</td>
			</tr>`)
			.join("");
		$wrap.find(".ccd-preview-table-wrap").html(`
			<div class="ccd-table-scroll">
				<table class="ccd-table">
					<thead>
						<tr>
							<th style="width:130px;">${__("Date")}</th>
							<th style="width:170px;">${__("Time")}</th>
							<th style="width:150px;">${__("Venue")}</th>
							<th style="width:140px;">${__("Status")}</th>
							<th>${__("Note")}</th>
						</tr>
					</thead>
					<tbody>${rows}</tbody>
				</table>
			</div>
		`);
	}

	create() {
		if (this.is_busy || !this.payload) return;
		this.is_busy = true;
		this.toggle_primary(false);

		slcm.dialog
			.run_busy(
				this.dialog,
				__("Creating Combined Class Time Table & Attendance Sessions..."),
				() => frappe.call({ method: CC_METHOD + "create_combine_class", args: { data: this.payload } }),
				{
					phases: [{ label: "Scheduling", text: __("Scheduling combined sessions..."), unit: __("{0} of {1}"), from: 0, to: 100 }],
				}
			)
			.then((res) => {
				this.is_busy = false;
				if (!res) {
					this.toggle_primary(true);
					return;
				}
				this.dialog.hide();
				this.listview?.refresh();
				frappe.msgprint({
					title: __("Combined Class Scheduled"),
					message: __("Created <b>{0}</b> combined session(s) across <b>{1}</b> classes. Attendance Sessions are ready and visible in both Student and Faculty portals.", [
						res.sessions,
						this.payload.combined_classes.length,
					]),
					indicator: res.warnings ? "orange" : "green",
					primary_action: {
						label: __("Open in Time Table"),
						action: () => {
							frappe.hide_msgprint();
							if (res.roots.length > 1) {
								frappe.route_options = { name: ["in", res.roots] };
								frappe.set_route("List", "Time Table");
							} else {
								frappe.set_route("Form", "Time Table", res.name);
							}
						},
					},
				});
			});
	}

	update_footer_summary() {
		if (!this.$footer_summary) return;
		const parts = [];
		const n = this.class_names.length;
		const stu = (this.info && this.info.students && this.info.students.length) || 0;
		parts.push(`<b>${n}</b> ${n === 1 ? __("Class") : __("Classes")}`);
		if (stu) parts.push(`<b>${stu}</b> ${__("Students")}`);
		const repeat = this.dialog.get_value("repeat_frequency");
		if (repeat) parts.push(repeat === "Never" ? __("One-time") : __(repeat));
		if (this.slots) parts.push(this.slots.summary_text());
		this.$footer_summary.html(parts.join(" · "));
	}
};

function cc_inject_css() {
	if (document.getElementById("ccd-modern-style")) return;
	$(`<style id="ccd-modern-style">
		/* Frappe-aligned dialog shell with expanded height */
		.ccd-dialog .modal-dialog {
			max-width: 1120px;
			width: 95vw;
			margin: 1.25rem auto;
		}
		.ccd-dialog .modal-content {
			min-height: 84vh;
			max-height: 92vh;
			display: flex;
			flex-direction: column;
		}
		.ccd-dialog .modal-body {
			flex: 1 1 auto;
			overflow-y: auto;
			padding: 16px 24px 24px;
		}
		.ccd-dialog .modal-footer {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 12px;
			flex-wrap: wrap;
		}
		.ccd-dialog .ccd-footer-summary {
			font-size: 12.5px;
			color: var(--text-muted);
			margin-right: auto;
		}
		.ccd-dialog .form-section {
			padding-top: 12px;
			padding-bottom: 8px;
		}
		.ccd-dialog .form-section .section-head {
			font-size: 13px;
			font-weight: 600;
			color: var(--heading-color, var(--text-color));
			padding-bottom: 6px;
		}

		/* Stepper bar matching SLCM Create Time Table pattern */
		.ccd-dialog .ccd-steps-bar {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 12px;
			flex-wrap: wrap;
			padding: 2px 0 14px;
			margin-bottom: 4px;
			border-bottom: 1px solid var(--border-color);
		}
		.ccd-dialog .ccd-steps {
			display: flex;
			align-items: center;
			flex: 1 1 auto;
			min-width: 260px;
			overflow-x: auto;
		}
		.ccd-dialog .ccd-step {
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
		.ccd-dialog .ccd-step:disabled {
			opacity: 0.5;
			cursor: not-allowed;
		}
		.ccd-dialog .ccd-step-no {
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
		.ccd-dialog .ccd-step-label { font-size: 13px; font-weight: 600; }
		.ccd-dialog .ccd-step.active { color: var(--text-color); }
		.ccd-dialog .ccd-step.active .ccd-step-no {
			background: var(--primary);
			border-color: var(--primary);
			color: #fff;
		}
		.ccd-dialog .ccd-step.done .ccd-step-no {
			background: var(--green-500, #22c55e);
			border-color: transparent;
			color: #fff;
		}
		.ccd-dialog .ccd-step-line {
			flex: 1 1 24px;
			max-width: 72px;
			min-width: 20px;
			height: 1px;
			background: var(--border-color);
			margin: 0 10px;
		}
		.ccd-dialog .ccd-context-badges { display: flex; gap: 6px; flex-wrap: wrap; }
		.ccd-dialog .ccd-ctx-pill {
			padding: 2px 10px;
			border-radius: 999px;
			font-size: 11.5px;
			font-weight: 600;
			background: var(--control-bg);
			border: 1px solid var(--border-color);
			color: var(--text-muted);
		}
		.ccd-dialog .ccd-ctx-pill.ready {
			background: var(--subtle-fg, var(--control-bg));
			color: var(--text-color);
		}

		/* Selected Classes */
		.ccd-dialog .ccd-classes-toolbar {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 12px;
			flex-wrap: wrap;
			margin-bottom: 10px;
		}
		.ccd-dialog .ccd-toolbar-help { font-size: 12.5px; color: var(--text-muted); }
		.ccd-dialog .ccd-class-list { display: flex; flex-direction: column; gap: 8px; }
		.ccd-dialog .ccd-class-item {
			display: grid;
			grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr) 32px;
			gap: 12px;
			align-items: center;
			padding: 10px 14px;
			background: var(--card-bg, #fff);
			border: 1px solid var(--border-color);
			border-radius: var(--border-radius, 8px);
		}
		.ccd-dialog .ccd-class-title-row {
			display: flex;
			align-items: center;
			gap: 8px;
			flex-wrap: wrap;
		}
		.ccd-dialog .ccd-class-course {
			font-weight: 600;
			font-size: 13.5px;
			color: var(--text-color);
		}
		.ccd-dialog .ccd-class-meta-row {
			display: flex;
			align-items: center;
			gap: 6px;
			flex-wrap: wrap;
			margin-top: 4px;
		}
		.ccd-dialog .ccd-id-pill {
			font-family: var(--font-family-monospace, monospace);
			font-size: 11.5px;
			font-weight: 600;
			padding: 1px 7px;
			border-radius: 6px;
			background: var(--control-bg);
			color: var(--text-color);
		}
		.ccd-dialog .ccd-sec-pill {
			font-size: 11.5px;
			font-weight: 600;
			padding: 1px 8px;
			border-radius: 999px;
			background: var(--subtle-fg, var(--control-bg));
			border: 1px solid var(--border-color);
			color: var(--text-color);
			white-space: nowrap;
		}
		.ccd-dialog .ccd-stu-badge {
			font-size: 11.5px;
			font-weight: 600;
			padding: 1px 8px;
			border-radius: 999px;
			background: var(--control-bg);
			color: var(--text-muted);
		}
		.ccd-dialog .ccd-sub-label {
			font-size: 11px;
			font-weight: 600;
			text-transform: uppercase;
			letter-spacing: 0.03em;
			color: var(--text-muted);
			margin-bottom: 4px;
		}
		.ccd-dialog .ccd-fac-chips { display: flex; flex-wrap: wrap; gap: 5px; }
		.ccd-dialog .ccd-pill {
			padding: 1px 8px;
			border-radius: 999px;
			font-size: 11.5px;
			background: var(--control-bg);
			border: 1px solid var(--border-color);
			white-space: nowrap;
		}
		.ccd-dialog .ccd-remove-btn {
			width: 28px;
			height: 28px;
			padding: 0;
			font-size: 16px;
			line-height: 1;
		}
		.ccd-dialog .ccd-muted { font-size: 12px; color: var(--text-muted); }

		/* States & Banners */
		.ccd-dialog .ccd-state-box,
		.ccd-dialog .ccd-empty-box {
			padding: 26px 16px;
			text-align: center;
			border: 1px dashed var(--border-color);
			border-radius: var(--border-radius, 8px);
			background: var(--subtle-fg, var(--control-bg));
		}
		.ccd-dialog .ccd-state-title,
		.ccd-dialog .ccd-empty-title {
			font-size: 14px;
			font-weight: 600;
			color: var(--text-color);
		}
		.ccd-dialog .ccd-empty-desc {
			font-size: 12.5px;
			color: var(--text-muted);
			max-width: 480px;
			margin: 4px auto 0;
		}
		.ccd-dialog .ccd-banner {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 10px;
			padding: 9px 12px;
			border-radius: var(--border-radius, 8px);
			font-size: 12.5px;
		}
		.ccd-dialog .ccd-banner.ok { background: var(--green-highlight-color, #e6f4ea); color: var(--green-700, #166534); }
		.ccd-dialog .ccd-banner.warn { background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e); }
		.ccd-dialog .ccd-banner.bad { background: var(--red-highlight-color, #fdecea); color: var(--red-600, #b02a37); }
		.ccd-dialog .ccd-faculty-reset-row { margin-top: -6px; margin-bottom: 10px; }

		/* Combined Student Roster & Preview Tables */
		.ccd-dialog .ccd-roster-top {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 10px;
			flex-wrap: wrap;
			margin-bottom: 6px;
		}
		.ccd-dialog .ccd-count-pill {
			display: inline-block;
			margin-left: 4px;
			padding: 1px 7px;
			border-radius: 999px;
			font-size: 11px;
			font-weight: 600;
			background: var(--control-bg);
			color: var(--text-color);
		}
		.ccd-dialog .ccd-stu-search { max-width: 220px; }
		.ccd-dialog .ccd-roster-card {
			border: 1px solid var(--border-color);
			border-radius: var(--border-radius, 8px);
			background: var(--card-bg, #fff);
			overflow: hidden;
		}
		.ccd-dialog .ccd-roster-filters {
			display: flex;
			flex-wrap: wrap;
			gap: 4px;
			padding: 6px 10px;
			border-bottom: 1px solid var(--border-color);
			background: var(--subtle-fg, var(--control-bg));
		}
		.ccd-dialog .ccd-roster-filters.inline {
			padding: 0;
			border-bottom: none;
			background: transparent;
		}
		.ccd-dialog .ccd-filter-pill {
			border: 1px solid transparent;
			background: transparent;
			padding: 3px 9px;
			border-radius: 6px;
			font-size: 11.5px;
			color: var(--text-muted);
			cursor: pointer;
		}
		.ccd-dialog .ccd-filter-pill span { opacity: 0.75; margin-left: 2px; }
		.ccd-dialog .ccd-filter-pill.active {
			background: var(--card-bg, #fff);
			border-color: var(--border-color);
			color: var(--text-color);
			font-weight: 600;
		}
		.ccd-dialog .ccd-roster-table-wrap { max-height: 240px; overflow: auto; }
		.ccd-dialog .ccd-table-scroll {
			max-height: 44vh;
			overflow: auto;
			border: 1px solid var(--border-color);
			border-radius: var(--border-radius, 8px);
		}
		.ccd-dialog .ccd-holidays-wrap {
			max-height: 170px;
			overflow: auto;
			border: 1px solid var(--border-color);
			border-radius: var(--border-radius, 8px);
		}
		.ccd-dialog .ccd-table {
			width: 100%;
			border-collapse: collapse;
			font-size: 12.5px;
		}
		.ccd-dialog .ccd-table th {
			position: sticky;
			top: 0;
			z-index: 1;
			background: var(--subtle-fg, var(--control-bg));
			font-size: 11px;
			font-weight: 600;
			text-transform: uppercase;
			color: var(--text-muted);
		}
		.ccd-dialog .ccd-table th,
		.ccd-dialog .ccd-table td {
			padding: 7px 10px;
			border-bottom: 1px solid var(--border-color);
			text-align: left;
			vertical-align: middle;
		}
		.ccd-dialog .ccd-table tbody tr:last-child td { border-bottom: none; }
		.ccd-dialog .ccd-row-bad td { background: var(--red-highlight-color, #fef2f2); }
		.ccd-dialog .ccd-stu-name { font-weight: 500; color: var(--text-color); }
		.ccd-dialog .ccd-id-cell {
			font-family: var(--font-family-monospace, monospace);
			font-size: 11.5px;
			color: var(--text-muted);
		}
		.ccd-dialog .ccd-stu-classes { display: flex; flex-wrap: wrap; gap: 4px; }
		.ccd-dialog .ccd-roster-empty {
			padding: 18px 12px;
			text-align: center;
			color: var(--text-muted);
			font-size: 12.5px;
		}
		.ccd-dialog .ccd-holidays-empty {
			border: 1px dashed var(--border-color);
			border-radius: var(--border-radius, 8px);
		}

		/* Term & Time controls */
		.ccd-dialog .ccd-term-card {
			padding: 10px 14px;
			border: 1px solid var(--border-color);
			border-radius: var(--border-radius, 8px);
			background: var(--card-bg, #fff);
		}
		.ccd-dialog .ccd-term-name { font-weight: 600; font-size: 13.5px; color: var(--text-color); }
		.ccd-dialog .ccd-term-range { font-size: 12.5px; color: var(--text-muted); margin-top: 2px; }
		/* Preview overview: flat header + inline stats, then the week calendar */
		.ccd-dialog .ccd-overview {
			display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
			padding-bottom: 14px; margin-bottom: 14px; border-bottom: 1px solid var(--border-color);
		}
		.ccd-dialog .ccd-ov-info { min-width: 0; }
		.ccd-dialog .ccd-ov-stats { display: flex; gap: 24px; }
		.ccd-dialog .ccd-ov-stat { text-align: right; }
		.ccd-dialog .ccd-ov-num { font-size: 22px; font-weight: 700; line-height: 1.1; color: var(--text-color); font-variant-numeric: tabular-nums; }
		.ccd-dialog .ccd-ov-label { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
		.ccd-dialog .ccd-ov-stat.primary .ccd-ov-num { color: #7a1030; }
		.ccd-dialog .ccd-ov-stat.warning .ccd-ov-num { color: #d97706; }
		[data-theme="dark"] .ccd-dialog .ccd-ov-stat.primary .ccd-ov-num { color: #f2a7bc; }
		.ccd-dialog .ccd-week-card { border: 1px solid var(--border-color); border-radius: 10px; margin-top: 12px; overflow: hidden; }
		.ccd-dialog .ccd-week-head { padding: 12px 16px 0; }
		@media (max-width: 640px) {
			.ccd-dialog .ccd-ov-stat { text-align: left; }
		}
		.ccd-dialog .ccd-preview-meta-title { font-size: 14px; font-weight: 600; color: var(--text-color); }
		.ccd-dialog .ccd-badge {
			display: inline-block;
			padding: 2px 9px;
			border-radius: 999px;
			font-size: 11px;
			font-weight: 600;
			background: var(--control-bg);
			color: var(--text-muted);
			white-space: nowrap;
		}
		.ccd-dialog .ccd-badge.ok { background: var(--green-highlight-color, #e6f4ea); color: var(--green-700, #166534); }
		.ccd-dialog .ccd-badge.warn { background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e); }
		.ccd-dialog .ccd-badge.bad { background: var(--red-highlight-color, #fdecea); color: var(--red-600, #b02a37); }

		@media (max-width: 767px) {
			.ccd-dialog .modal-content { min-height: 92vh; }
			.ccd-dialog .ccd-class-item { grid-template-columns: 1fr 32px; }
			.ccd-dialog .ccd-class-faculty { grid-column: 1 / 2; }
			.ccd-dialog .ccd-stu-search { max-width: 100%; width: 100%; }
		}
	</style>`).appendTo("head");
}
