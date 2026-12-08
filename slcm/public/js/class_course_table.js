// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

// Courses table of the Create Class dialog: one row per class to create.
// Each row: Course (link), Course Type and Credit (from the course), and the
// class's faculty - several per class, picked with "Add faculty".
// Server side: slcm.slcm.doctype.classes.classes.get_course_details

frappe.provide("slcm.class_courses");

slcm.class_courses.Table = class {
	constructor($wrapper) {
		this.$wrapper = $wrapper;
		this.rows = [];
		this.details = {}; // course -> {course_name, course_type, credit}
		this.faculty_names = {}; // faculty id -> display name
		ccc_inject_css();
		this.make();
		this.add_row();
	}

	/** [{course, credit, faculty: [Faculty]}] for rows with a course. */
	get_values() {
		return this.rows
			.filter((r) => r.course)
			.map((r) => ({ course: r.course, credit: r.credit, faculty: r.faculty.slice() }));
	}

	make() {
		this.$wrapper.html(`
			<div class="ccc">
				<div class="ccc-head" role="row">
					<div class="ccc-col-course" role="columnheader">${__("Course")}</div>
					<div class="ccc-col-type" role="columnheader">${__("Course Type")}</div>
					<div class="ccc-col-credit" role="columnheader">${__("Credit")}</div>
					<div class="ccc-col-faculty" role="columnheader">${__("Faculty")}</div>
					<div class="ccc-col-remove"></div>
				</div>
				<div class="ccc-body" role="rowgroup"></div>
				<div class="ccc-empty">${__("No courses yet. Add a course to create its class.")}</div>
				<button type="button" class="btn btn-xs btn-default ccc-add">
					${frappe.utils.icon("add", "xs")} ${__("Add course")}
				</button>
			</div>`);
		this.$body = this.$wrapper.find(".ccc-body");
		this.$wrapper.find(".ccc-add").on("click", () => this.add_row(true));
	}

	add_row(focus) {
		const row = { id: frappe.utils.get_random(6), course: "", course_type: "", credit: null, faculty: [] };
		this.rows.push(row);
		row.$el = $(`
			<div class="ccc-row" role="row">
				<div class="ccc-col-course ccc-course-field"></div>
				<div class="ccc-col-type ccc-type"></div>
				<div class="ccc-col-credit ccc-credit"></div>
				<div class="ccc-col-faculty">
					<div class="ccc-chips"></div>
					<button type="button" class="btn btn-xs btn-default ccc-faculty-btn"></button>
				</div>
				<div class="ccc-col-remove">
					<button type="button" class="btn btn-xs btn-link ccc-remove" aria-label="${__("Remove course")}"
						title="${__("Remove course")}">${frappe.utils.icon("close", "sm")}</button>
				</div>
			</div>`).appendTo(this.$body);

		row.control = frappe.ui.form.make_control({
			parent: row.$el.find(".ccc-course-field"),
			df: {
				fieldtype: "Link", fieldname: "course", options: "Course", placeholder: __("Select course"),
				get_query: () => ({ filters: { status: "Active" } }),
				onchange: () => this.on_course_change(row),
			},
			render_input: true,
			only_input: true,
		});
		row.$el.find(".ccc-faculty-btn").on("click", () => this.pick_faculty(row));
		row.$el.find(".ccc-remove").on("click", () => this.remove_row(row));
		this.render_row(row);
		this.toggle_empty();
		if (focus) row.control.$input.trigger("focus");
	}

	remove_row(row) {
		this.rows = this.rows.filter((r) => r !== row);
		row.$el.remove();
		this.toggle_empty();
	}

	toggle_empty() {
		this.$wrapper.find(".ccc-empty").toggle(!this.rows.length);
		this.$wrapper.find(".ccc-head").toggle(!!this.rows.length);
	}

	on_course_change(row) {
		const course = row.control.get_value() || "";
		if (course === row.course) return;
		Object.assign(row, { course, course_type: "", credit: null });
		this.render_row(row);
		if (!course) return;
		this.load_details([course]).then(() => {
			if (row.course !== course) return; // changed again meanwhile
			const d = this.details[course] || {};
			Object.assign(row, { course_type: d.course_type || "", credit: d.credit });
			this.render_row(row);
		});
	}

	load_details(courses) {
		const missing = courses.filter((c) => !this.details[c]);
		if (!missing.length) return Promise.resolve();
		return frappe
			.call({
				method: "slcm.slcm.doctype.classes.classes.get_course_details",
				args: { courses: missing },
			})
			.then(({ message }) => Object.assign(this.details, message || {}));
	}

	render_row(row) {
		const dash = `<span class="ccc-muted">—</span>`;
		row.$el.find(".ccc-type").html(row.course_type ? frappe.utils.escape_html(__(row.course_type)) : dash);
		row.$el.find(".ccc-credit").html(row.credit != null && row.credit !== "" ? cint(row.credit) : dash);
		row.$el.find(".ccc-chips").html(row.faculty
			.map((f) => `<span class="ccc-chip">${frappe.utils.escape_html(this.faculty_names[f] || f)}</span>`)
			.join(""));
		row.$el.find(".ccc-faculty-btn").html(row.faculty.length
			? `${frappe.utils.icon("edit", "xs")} ${__("Edit")}`
			: `${frappe.utils.icon("add", "xs")} ${__("Add faculty")}`)
			.attr("aria-label", row.faculty.length ? __("Edit faculty") : __("Add faculty"));
	}

	// Table MultiSelect of Class Faculty: the same field as on the class
	pick_faculty(row) {
		frappe.model.with_doctype("Class Faculty", () => {
			const d = new frappe.ui.Dialog({
				title: row.course
					? __("Faculty for {0}", [(this.details[row.course] || {}).course_name || row.course])
					: __("Faculty"),
				fields: [{
					fieldname: "faculty", fieldtype: "Table MultiSelect", options: "Class Faculty",
					label: __("Faculty"),
					description: __("Every faculty added can teach this class and mark its attendance."),
				}],
				primary_action_label: __("Done"),
				primary_action: ({ faculty }) => {
					const ids = [...new Set((faculty || []).map((r) => String(r.faculty)).filter(Boolean))];
					this.load_faculty_names(ids).then(() => {
						row.faculty = ids;
						this.render_row(row);
						d.hide();
					});
				},
			});
			d.set_value("faculty", row.faculty.map((f) => ({ faculty: f })));
			d.show();
		});
	}

	load_faculty_names(ids) {
		const missing = ids.filter((f) => !this.faculty_names[f]);
		if (!missing.length) return Promise.resolve();
		return frappe.db
			.get_list("Faculty", {
				filters: { name: ["in", missing] },
				fields: ["name", "first_name", "last_name"],
				limit: missing.length,
			})
			.then((list) => list.forEach((f) => {
				this.faculty_names[String(f.name)] = [f.first_name, f.last_name].filter(Boolean).join(" ") || String(f.name);
			}));
	}
};

function ccc_inject_css() {
	if (document.getElementById("ccc-css")) return;
	$(`<style id="ccc-css">
		.ccc { display: flex; flex-direction: column; gap: 8px; }
		.ccc-head, .ccc-row { display: flex; align-items: center; gap: 12px; padding: 0 8px; }
		.ccc-head { font-size: 12px; font-weight: 500; color: var(--text-muted); padding-bottom: 4px;
			border-bottom: 1px solid var(--border-color); }
		.ccc-row { min-height: 48px; padding-top: 6px; padding-bottom: 6px; border-bottom: 1px solid var(--border-color); }
		.ccc-col-course { flex: 1 1 280px; min-width: 0; }
		.ccc-col-type { flex: 0 0 96px; }
		.ccc-col-credit { flex: 0 0 56px; text-align: right; font-variant-numeric: tabular-nums; }
		.ccc-col-faculty { flex: 1 1 260px; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
		.ccc-col-remove { flex: 0 0 28px; display: flex; justify-content: flex-end; }
		.ccc-row .ccc-col-type, .ccc-row .ccc-col-credit { font-size: 14px; color: var(--text-color); }
		.ccc-course-field .frappe-control { margin: 0; }
		.ccc-chips { display: contents; }
		.ccc-chip { display: inline-flex; align-items: center; height: 24px; padding: 0 10px; border-radius: 12px;
			background: var(--subtle-fg, var(--control-bg)); font-size: 13px; color: var(--text-color); }
		.ccc-muted { color: var(--text-light, var(--text-muted)); }
		.ccc-remove { padding: 2px; color: var(--text-muted); }
		.ccc-remove:hover, .ccc-remove:focus-visible { color: var(--red-600, #b02a37); }
		.ccc-empty { padding: 20px 8px; color: var(--text-muted); font-size: 14px; }
		.ccc-add { align-self: flex-start; }
		@media (max-width: 640px) {
			.ccc-head { display: none !important; }
			.ccc-row { flex-wrap: wrap; row-gap: 8px; }
			.ccc-col-course { flex-basis: calc(100% - 40px); }
			.ccc-row .ccc-col-remove { order: 1; }
			.ccc-row .ccc-col-type { order: 2; }
			.ccc-row .ccc-col-credit { order: 3; }
			.ccc-row .ccc-col-faculty { order: 4; }
			.ccc-col-type::before { content: "${__("Type")}: "; color: var(--text-muted); }
			.ccc-row .ccc-col-type, .ccc-row .ccc-col-credit { flex: 0 0 auto; white-space: nowrap; }
			.ccc-col-credit { text-align: left; }
			.ccc-col-credit::before { content: "${__("Credit")}: "; color: var(--text-muted); }
			.ccc-col-faculty { flex-basis: 100%; }
		}
	</style>`).appendTo("head");
}
