// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/* --------------------------------------------------------------------
   Combine Class Dialog: select multiple Classes, review their faculty and
   combined student roster, edit session faculty, and schedule one shared
   Time Table + Attendance Session series (reflected in Student & Faculty
   portals).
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
		this.venue_capacity = null;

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

				// Section 3: Two-column Frappe layout matching Create Time Table
				{ fieldtype: "Section Break", fieldname: "sb_schedule", label: __("Session Details & Schedule") },
				{
					fieldname: "title",
					fieldtype: "Data",
					label: __("Title"),
					reqd: 1,
					onchange: () => {
						if (!me._setting_title) {
							const val = (me.dialog.get_value("title") || "").trim();
							me.title_edited = Boolean(val && val !== me.last_suggested_title);
						}
					},
				},
				{
					fieldname: "venue",
					fieldtype: "Link",
					label: __("Venue"),
					options: "Venue Master",
					description: __("Optional. Leave empty if the room is not fixed yet."),
					onchange: () => me.on_venue_change(),
				},
				{ fieldname: "venue_hint_html", fieldtype: "HTML" },
				{
					fieldname: "color",
					fieldtype: "Color",
					label: __("Time Table Color"),
					description: __("Colour of these classes on the calendars."),
				},
				{ fieldtype: "Column Break", fieldname: "cb_schedule_time" },
				{
					fieldname: "schedule_date",
					fieldtype: "Date",
					label: __("Schedule Date"),
					reqd: 1,
					default: frappe.datetime.get_today(),
					description: __("Date of the first combined session."),
					onchange: () => me.update_footer_summary(),
				},
				{ fieldname: "from_time", fieldtype: "Data", hidden: 1 },
				{ fieldname: "from_time_html", fieldtype: "HTML" },
				{ fieldtype: "Data", fieldname: "to_time", hidden: 1 },
				{ fieldname: "to_time_html", fieldtype: "HTML" },

				// Section 4: Two-column Frappe Repeat options
				{ fieldtype: "Section Break", fieldname: "sb_repeat", label: __("Repeat") },
				{
					fieldname: "repeat_frequency",
					fieldtype: "Select",
					label: __("Repeat"),
					options: ["Never", "Daily", "Weekly", "Monthly"].join("\n"),
					default: "Weekly",
					onchange: () => me.on_repeat_change(),
				},
				{ fieldtype: "Column Break", fieldname: "cb_repeat" },
				{
					fieldname: "repeats_till",
					fieldtype: "Date",
					label: __("Repeats Till"),
					depends_on: "eval:doc.repeat_frequency != 'Never'",
					mandatory_depends_on: "eval:doc.repeat_frequency != 'Never'",
					onchange: () => me.update_footer_summary(),
				},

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

		// Time pickers (matching Create Time Table)
		this.render_time_picker("from_time", __("From Time"));
		this.render_time_picker("to_time", __("To Time"));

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

		["sb_classes", "sb_faculty_roster", "sb_schedule", "sb_repeat", "sb_term"].forEach((s) => {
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
			const rows = (this.plan && this.plan.dates) || [];
			const create_count = rows.filter((r) => r.status === "ok" || r.status === "faculty_warn").length;
			const has_errors = Boolean(this.plan && this.plan.errors && this.plan.errors.length);
			const can_create = create_count > 0 && !has_errors;
			const primary_label = can_create
				? __("Schedule {0} {1}", [create_count, create_count === 1 ? __("Session") : __("Sessions")])
				: __("Fix Errors to Schedule");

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
			this.render_venue_hint();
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
				this.render_venue_hint();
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

	render_time_picker(fieldname, label) {
		const opts = (values, placeholder) =>
			(placeholder ? `<option value="">${placeholder}</option>` : "") +
			values.map((v) => `<option value="${v}">${v}</option>`).join("");
		const hours = Array.from({ length: 12 }, (_, i) => String(i + 1));
		const minutes = Array.from({ length: 12 }, (_, i) => String(i * 5).padStart(2, "0"));
		const $w = this.dialog.fields_dict[`${fieldname}_html`].$wrapper;
		$w.html(`<div class="form-group">
			<label class="control-label reqd">${label}</label>
			<div class="ccd-time-pick">
				<select class="form-control ccd-tp-hour" aria-label="${label} ${__("Hour")}">${opts(hours, __("Hour"))}</select>
				<span class="ccd-tp-sep">:</span>
				<select class="form-control ccd-tp-minute" aria-label="${label} ${__("Minute")}">${opts(minutes, __("Min"))}</select>
				<select class="form-control ccd-tp-ampm" aria-label="${label} ${__("AM/PM")}">${opts(["AM", "PM"])}</select>
			</div>
		</div>`);
		$w.on("change", "select", () => {
			const h = $w.find(".ccd-tp-hour").val();
			const m = $w.find(".ccd-tp-minute").val();
			const ap = $w.find(".ccd-tp-ampm").val();
			let value = "";
			if (h && m && ap) {
				const hh = (cint(h) % 12) + (ap === "PM" ? 12 : 0);
				value = `${String(hh).padStart(2, "0")}:${m}:00`;
			}
			this.dialog.set_value(fieldname, value);
			this.update_footer_summary();
		});
	}

	on_repeat_change() {
		const freq = this.dialog.get_value("repeat_frequency");
		if (freq && freq !== "Never" && !this.dialog.get_value("repeats_till") && this.info && this.info.term_end_date) {
			this.dialog.set_value("repeats_till", this.info.term_end_date);
		}
		this.update_footer_summary();
	}

	on_venue_change() {
		const venue = this.dialog.get_value("venue");
		if (!venue) {
			this.venue_capacity = null;
			this.render_venue_hint();
			this.update_footer_summary();
			return;
		}
		frappe.db.get_value("Venue Master", venue, "capacity", (r) => {
			if (this.dialog.get_value("venue") !== venue) return;
			this.venue_capacity = r && r.capacity ? cint(r.capacity) : null;
			this.render_venue_hint();
			this.update_footer_summary();
		});
	}

	render_venue_hint() {
		const $w = this.dialog.fields_dict.venue_hint_html.$wrapper;
		const total = (this.info && this.info.students && this.info.students.length) || 0;
		if (!this.venue_capacity || !total) {
			$w.empty();
			return;
		}
		if (this.venue_capacity < total) {
			$w.html(`<div class="ccd-banner warn mb-2" role="status">${__("Venue capacity ({0}) is smaller than the combined roster ({1} students).", [this.venue_capacity, total])}</div>`);
		} else {
			$w.html(`<div class="ccd-banner ok mb-2" role="status">${__("Venue capacity: {0} seats ({1} students in combined roster).", [this.venue_capacity, total])}</div>`);
		}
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
				<p class="help-box small text-muted mb-0 mt-2">${__("Combined sessions must fall within the overlapping term dates. Holidays and weekly offs are automatically skipped.")}</p>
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
		if (!v.from_time || !v.to_time) {
			frappe.msgprint(__("Please select both From Time and To Time."));
			return null;
		}
		if (v.to_time <= v.from_time) {
			frappe.msgprint(__("To Time must be after From Time."));
			return null;
		}
		const faculty = (v.faculty || []).map((r) => r.faculty).filter(Boolean);
		if (!faculty.length) {
			frappe.msgprint(__("Please select at least one Session Faculty."));
			return null;
		}
		if (v.repeat_frequency !== "Never" && v.repeats_till && v.repeats_till < v.schedule_date) {
			frappe.msgprint(__("Repeats Till cannot be before Schedule Date."));
			return null;
		}
		return {
			combined_classes: this.class_names,
			faculty,
			title: (v.title || "").trim(),
			venue: v.venue || "",
			color: v.color || "",
			schedule_date: v.schedule_date,
			from_time: v.from_time,
			to_time: v.to_time,
			repeat_frequency: v.repeat_frequency || "Never",
			repeats_till: v.repeat_frequency !== "Never" ? v.repeats_till : null,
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
				__("Checking holidays, venue, and faculty availability..."),
				() => frappe.call({ method: CC_METHOD + "preview_combine_class", args: { data: payload } }),
				{ note: false }
			)
			.then((res) => {
				this.is_busy = false;
				if (!res) return;
				this.payload = payload;
				this.plan = res;
				this.preview_filter = "all";
				this.render_preview();
				this.set_view("preview");
			});
	}

	render_preview() {
		const { dates = [], errors = [] } = this.plan || {};
		const p = this.payload || {};
		const students_total = (this.info && this.info.students && this.info.students.length) || 0;
		const faculty_labels = (p.faculty || [])
			.map((f) => frappe.utils.get_link_title?.("Faculty", f) || (this.info?.faculty_names?.[f]) || f)
			.join(", ");

		const create_count = dates.filter((d) => d.status === "ok" || d.status === "faculty_warn").length;
		const warn_count = dates.filter((d) => d.status === "faculty_warn").length;
		const skip_count = dates.filter((d) => d.status === "holiday" || d.status === "venue").length;

		this.dialog.fields_dict.preview_html.$wrapper.html(`
			<div class="ccd-sum-grid">
				<div class="ccd-sum-item ccd-sum-primary">
					<div class="ccd-sum-label">${__("Sessions to Create")}</div>
					<div class="ccd-sum-value">${create_count}</div>
				</div>
				<div class="ccd-sum-item">
					<div class="ccd-sum-label">${__("Combined Classes")}</div>
					<div class="ccd-sum-value">${p.combined_classes.length}</div>
				</div>
				<div class="ccd-sum-item">
					<div class="ccd-sum-label">${__("Combined Roster")}</div>
					<div class="ccd-sum-value">${students_total}</div>
				</div>
				<div class="ccd-sum-item">
					<div class="ccd-sum-label">${__("Skipped Dates")}</div>
					<div class="ccd-sum-value">${skip_count}</div>
				</div>
			</div>

			<div class="ccd-term-card mb-3">
				<div class="ccd-preview-meta-title">${CC_ESC(p.title)}</div>
				<div class="ccd-muted mt-1">
					${cc_time(p.from_time)} – ${cc_time(p.to_time)}
					· ${CC_ESC(p.venue || __("No venue fixed"))}
					· ${CC_ESC(faculty_labels || "—")}
					· ${CC_ESC(p.repeat_frequency === "Never" ? __("One-time") : __(p.repeat_frequency))}
					(${cc_date(p.schedule_date)}${p.repeats_till ? ` → ${cc_date(p.repeats_till)}` : ""})
				</div>
			</div>

			${errors.length ? `<div class="ccd-banner bad" role="alert">${errors.map(CC_ESC).join("<br>")}</div>` : ""}
			${!errors.length && warn_count ? `<div class="ccd-banner warn" role="status">${__("{0} date(s) have faculty overlap warnings. Sessions will still be created.", [warn_count])}</div>` : ""}
			${!errors.length && !warn_count && create_count > 0 ? `<div class="ccd-banner ok" role="status">${__("Ready to schedule {0} combined session(s) for {1} students.", [create_count, students_total])}</div>` : ""}

			<div class="ccd-roster-top mb-2">
				<label class="control-label mb-0">${__("Date-by-Date Schedule")}</label>
				<div class="ccd-roster-filters inline">
					<button type="button" class="ccd-filter-pill ccd-preview-filter ${this.preview_filter === "all" ? "active" : ""}" data-filter="all">${__("All")} <span>${dates.length}</span></button>
					<button type="button" class="ccd-filter-pill ccd-preview-filter ${this.preview_filter === "create" ? "active" : ""}" data-filter="create">${__("Will Schedule")} <span>${create_count}</span></button>
					<button type="button" class="ccd-filter-pill ccd-preview-filter ${this.preview_filter === "issues" ? "active" : ""}" data-filter="issues">${__("Skipped / Warnings")} <span>${skip_count + warn_count}</span></button>
				</div>
			</div>
			<div class="ccd-preview-table-wrap"></div>
		`);
		this.render_preview_table();
	}

	render_preview_table() {
		const $wrap = this.dialog.fields_dict.preview_html.$wrapper.find(".ccd-preview-table-wrap");
		const dates = (this.plan && this.plan.dates) || [];
		const filtered = dates.filter((r) => {
			if (this.preview_filter === "create") return r.status === "ok" || r.status === "faculty_warn";
			if (this.preview_filter === "issues") return r.status !== "ok";
			return true;
		});

		const badges = {
			ok: `<span class="ccd-badge ok">${__("Will Schedule")}</span>`,
			faculty_warn: `<span class="ccd-badge warn">${__("Faculty Overlap")}</span>`,
			holiday: `<span class="ccd-badge">${__("Skipped (Holiday)")}</span>`,
			venue: `<span class="ccd-badge bad">${__("Skipped (Conflict)")}</span>`,
		};

		if (!filtered.length) {
			$wrap.html(`<div class="ccd-roster-empty">${__("No dates match the selected filter.")}</div>`);
			return;
		}

		const rows = filtered
			.map(
				(r) => `<tr class="${r.status === "venue" ? "ccd-row-bad" : ""}">
					<td class="text-nowrap" style="font-weight:600;">${CC_ESC(r.date_fmt)}</td>
					<td>${badges[r.status] || CC_ESC(r.status)}</td>
					<td class="ccd-muted">${CC_ESC(r.note || "—")}</td>
				</tr>`
			)
			.join("");

		$wrap.html(`
			<div class="ccd-table-scroll">
				<table class="ccd-table">
					<thead>
						<tr>
							<th style="width:150px;">${__("Date")}</th>
							<th style="width:180px;">${__("Status")}</th>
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
					indicator: "green",
					primary_action: {
						label: __("Open in Time Table"),
						action: () => {
							frappe.hide_msgprint();
							frappe.set_route("Form", "Time Table", res.name);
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
		const from_t = this.dialog.get_value("from_time");
		const to_t = this.dialog.get_value("to_time");
		if (from_t && to_t) parts.push(`${cc_time(from_t)} – ${cc_time(to_t)}`);
		const repeat = this.dialog.get_value("repeat_frequency");
		if (repeat) parts.push(repeat === "Never" ? __("One-time") : __(repeat));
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
		.ccd-dialog .ccd-time-pick { display: flex; align-items: center; gap: 8px; }
		.ccd-dialog .ccd-time-pick select { flex: 1 1 0; min-width: 0; }
		.ccd-dialog .ccd-tp-sep { font-weight: 600; color: var(--text-muted); }

		/* Preview KPI grid & status badges */
		.ccd-dialog .ccd-sum-grid {
			display: grid;
			grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
			gap: 10px;
			margin-bottom: 12px;
		}
		.ccd-dialog .ccd-sum-item {
			border: 1px solid var(--border-color);
			border-radius: var(--border-radius, 8px);
			padding: 10px 14px;
			background: var(--card-bg, #fff);
		}
		.ccd-dialog .ccd-sum-item.ccd-sum-primary {
			background: var(--subtle-fg, var(--control-bg));
		}
		.ccd-dialog .ccd-sum-label {
			font-size: 11px;
			font-weight: 600;
			text-transform: uppercase;
			color: var(--text-muted);
		}
		.ccd-dialog .ccd-sum-value { font-size: 18px; font-weight: 700; margin-top: 2px; color: var(--text-color); }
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
