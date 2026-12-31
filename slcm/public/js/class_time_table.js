// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

// Classes form → Time Table → Create Time Table / View Time Table.
// Server side: slcm.slcm.doctype.classes.class_time_table

frappe.provide("slcm.class_time_table");

const CTT_METHOD = "slcm.slcm.doctype.classes.class_time_table.";
const CTT_WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

// Edit dialog, Apply Changes To: the server's scope (update / delete_class_time_table)
const CTT_SCOPE_THIS = "this";
const CTT_SCOPE_FUTURE = "future";

const CTT_STEPS = [
	// s1_slots / sb_skip exist only when creating (edit keeps one time + venue)
	{ label: __("Schedule"), sections: ["s1", "s1_repeat", "s1_slots", "sb_skip", "s1_term"] },
	{ label: __("Preview"), sections: ["s_preview"] },
	{ label: __("Class Participation"), sections: ["s2", "s2_weeks", "s2_upload", "s2_preview"] },
	{ label: __("Summary"), sections: ["s3"] },
];
// Position of each step in CTT_STEPS
const CTT_STEP = { SCHEDULE: 0, PREVIEW: 1, CP: 2, SUMMARY: 3 };

// Calendar colours by attendance state of a session
const CTT_STATES = {
	marked: { label: __("Attendance marked"), color: "#16a34a" },
	pending: { label: __("Held, not marked"), color: "#d97706" },
	upcoming: { label: __("Upcoming"), color: "#2563eb" },
	cancelled: { label: __("Cancelled"), color: "#9ca3af" },
};

// Session Status of a Time Table entry (set on the server)
const CTT_SESSION_STATUS_COLORS = {
	Scheduled: "#2563eb",
	Completed: "#16a34a",
	Cancelled: "#dc2626",
	Swapped: "#7c3aed",
};

function ctt_status_badge(status) {
	if (!status) return "";
	const color = CTT_SESSION_STATUS_COLORS[status] || "#6b7280";
	return `<span class="ctt-status" style="background:${color}">${__(status)}</span>`;
}

// Class Participation records at most this many class hours per week
const CTT_MAX_CP_HOURS = 6;

const ctt_esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));

function ctt_time(t) {
	if (!t) return "";
	const [h, m] = String(t).split(":").map(Number);
	return `${h % 12 || 12}:${String(m || 0).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

/** Dark or white text, whichever reads on the given background colour. */
function ctt_text_color(bg) {
	const hex = String(bg || "").replace("#", "");
	if (!/^[0-9a-f]{6}$/i.test(hex)) return "#fff";
	const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
	return 0.299 * r + 0.587 * g + 0.114 * b > 160 ? "#1f2937" : "#fff";
}

/* Red (destructive) buttons that work on both Frappe versions in use: newer
 * desks draw dialog buttons as Espresso es-buttons (coloured through
 * data-theme; Bootstrap's .btn-danger clashes with them), older ones as
 * Bootstrap .btn buttons and have no frappe.ui.button. */
function ctt_danger_button(label) {
	if (typeof frappe.ui.button === "function") {
		return frappe.ui.button({ label, variant: "solid", theme: "red", css_class: "ctt-delete-btn", loading_label: "" });
	}
	return $(`<button type="button" class="btn btn-danger btn-sm ctt-delete-btn"></button>`).text(label);
}

function ctt_make_danger($btn) {
	if ($btn.hasClass("es-button")) $btn.attr("data-theme", "red");
	else $btn.removeClass("btn-primary").addClass("btn-danger");
}

function ctt_set_button_label($btn, label) {
	const $label = $btn.find(".es-button__label");
	if ($label.length) $label.text(label);
	else $btn.text(label);
}

function ctt_date(d) {
	return d ? frappe.datetime.str_to_user(d) : "";
}

function ctt_download_base64(content, filename, mime) {
	const bytes = Uint8Array.from(atob(content), (c) => c.charCodeAt(0));
	const url = URL.createObjectURL(new Blob([bytes], { type: mime }));
	const a = Object.assign(document.createElement("a"), { href: url, download: filename });
	document.body.appendChild(a);
	a.click();
	a.remove();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** RFID Swipe Report (public/js/rfid_swipe_report.js, shared with the Time Table form). */
function ctt_swipe_report(class_name, opts) {
	frappe.require("/assets/slcm/js/rfid_swipe_report.js", () => slcm.rfid_swipe_report.open(class_name, opts));
}

/** The Class Participation weeks: dates, classes, students and their names.
 * Full width, scrolling inside its box (about 8 weeks in view). */
function ctt_weeks_table(weeks) {
	const rows = weeks.map((w, i) => {
		const warn = !w.classes
			? `<span class="ctt-badge bad">${__("No class")}</span>`
			: w.classes > CTT_MAX_CP_HOURS
				? `<span class="ctt-badge warn">${__("Only {0} recorded", [CTT_MAX_CP_HOURS])}</span>`
				: "";
		const names = w.students.map((st) =>
			`<span class="ctt-pill" title="${ctt_esc(st.student_id)}">${ctt_esc(st.student_name || st.student)}</span>`).join("");
		return `<tr class="${w.classes ? "" : "ctt-row-bad"}">
			<td><b>${__("Week {0}", [i + 1])}</b></td>
			<td class="ctt-nowrap">${ctt_date(w.start_date)} – ${ctt_date(w.end_date)}</td>
			<td class="ctt-nowrap">${w.classes} ${warn}</td>
			<td><b>${w.students.length}</b></td>
			<td><div class="ctt-names">${names}</div></td>
		</tr>`;
	}).join("");
	return `<div class="ctt-table-wrap ctt-weeks-wrap"><table class="ctt-table ctt-weeks-table">
		<thead><tr><th>${__("Week")}</th><th>${__("Dates")}</th><th>${__("Classes")}</th><th>${__("Students")}</th><th>${__("Names")}</th></tr></thead>
		<tbody>${rows}</tbody>
	</table></div>`;
}

function ctt_class_label(cls) {
	return [cls.course_name, cls.section || cls.group_name].filter(Boolean).join(" - ");
}

function ctt_load_info(class_name) {
	// The dialog's Faculty multiselect needs the Class Faculty meta
	return Promise.all([
		frappe.call({
			method: CTT_METHOD + "get_class_time_table_info",
			args: { class_name },
			freeze: true,
		}),
		frappe.model.with_doctype("Class Faculty"),
	]).then(([r]) => r.message);
}

/** Faculty IDs (as strings, in order, no repeats) from multiselect rows. */
function ctt_faculty_ids(rows) {
	return [...new Set((rows || []).map((r) => String(r.faculty || "")).filter(Boolean))];
}

function ctt_faculty_rows(ids) {
	return (ids || []).map((f) => ({ faculty: String(f) }));
}

slcm.class_time_table.open_create = (frm) => {
	ctt_inject_css();
	ctt_load_info(frm.doc.name).then((info) => {
		if (!info.students.length) {
			frappe.msgprint(__("Class {0} has no enrolled students yet. Add students before creating its Time Table.", [frm.doc.name]));
			return;
		}
		new slcm.class_time_table.CreateWizard(frm, info);
	});
};

slcm.class_time_table.open_view = (frm) => {
	ctt_inject_css();
	ctt_load_info(frm.doc.name).then((info) => {
		if (!info.entry_count) {
			frappe.confirm(
				__("Class {0} has no Time Table yet. Create one now?", [frm.doc.name]),
				() => new slcm.class_time_table.CreateWizard(frm, info)
			);
			return;
		}
		new slcm.class_time_table.CalendarView(frm, info);
	});
};

/* ======================= Create Time Table wizard ======================= */

/** Edit one session of the calendar: the Create dialog's Schedule step, filled
 * with the session, saved for this session or this and the following ones.
 * host: the dialog it is opened from, which shows the loading card. */
slcm.class_time_table.open_edit = (frm, info, time_table, on_saved, host) => {
	ctt_inject_css();
	const load = () => frappe.call({ method: CTT_METHOD + "get_session_for_edit", args: { time_table }, freeze: !host });
	const loaded = host
		? slcm.dialog.run_busy(host, __("Opening the session..."), load, { note: false })
		: load().then((r) => r.message);
	loaded.then((session) => {
		if (session) new slcm.class_time_table.CreateWizard(frm, info, { ...session, on_saved });
	});
};

/** Time Table form → Edit Session: the same Edit dialog as the class calendar
 * (this session or this and the following, Cancel Session, Delete). A rebuild
 * or delete can remove this entry: then the form goes to its class. */
slcm.class_time_table.open_edit_from_form = (frm) => {
	const { name, class_name, combined_classes } = frm.doc;
	const target_class = class_name || (combined_classes && combined_classes[0] && combined_classes[0].class_name);
	if (!target_class) return;
	slcm.class_time_table.edit_session(name, target_class, () => ctt_after_form_change(frm, name, target_class), frm);
};

/** The Edit dialog for one session, opened from anywhere (Time Table form, the
 * Time Table page). class_name: the session's class, or the first of a
 * combined session's classes. frm is optional: edit mode does not use it. */
slcm.class_time_table.edit_session = (time_table, class_name, on_saved, frm = null) => {
	ctt_inject_css();
	ctt_load_info(class_name).then((info) => {
		slcm.class_time_table.open_edit(frm, info, time_table, on_saved);
	});
};

/** Time Table form → Cancel Session. */
slcm.class_time_table.cancel_from_form = (frm) => {
	const { name, class_name, combined_classes } = frm.doc;
	const target_class = class_name || (combined_classes && combined_classes[0] && combined_classes[0].class_name);
	slcm.class_time_table.cancel_session(ctt_session_slot(frm.doc), () => ctt_after_form_change(frm, name, target_class));
};

function ctt_after_form_change(frm, name, class_name) {
	frappe.db.exists("Time Table", name).then((exists) => {
		if (exists) frm.reload_doc();
		else if (class_name) frappe.set_route("Form", "Classes", class_name);
		else frappe.set_route("List", "Time Table");
	});
}

/** What the Cancel Session dialog shows of a Time Table entry. */
function ctt_session_slot(doc) {
	return {
		name: doc.name,
		title: doc.title,
		date_fmt: ctt_date(doc.schedule_date),
		from_time: doc.from_time,
		to_time: doc.to_time,
		venue: doc.venue,
	};
}

/** Cancel one session, with a reason; its slot is freed. on_done runs once
 * the server has cancelled it. */
slcm.class_time_table.cancel_session = (session, on_done) => {
	ctt_inject_css();
	const slot = `${session.date_fmt}, ${ctt_time(session.from_time)} – ${ctt_time(session.to_time)}${session.venue ? `, ${session.venue}` : ""}`;
	const d = new frappe.ui.Dialog({
		title: __("Cancel Session"),
		fields: [
			{ fieldtype: "HTML", options: `<div class="ctt-dialog"><div class="ctt-banner warn">
				<b>${ctt_esc(session.title)}</b><br>${ctt_esc(slot)}<br>
				${__("Only this session is cancelled. It stays on the calendar as Cancelled, its venue and faculty slot becomes free for other classes, and it is removed from Google Calendar. This cannot be undone.")}
			</div></div>` },
			{ fieldtype: "Small Text", fieldname: "reason", label: __("Reason"), reqd: 1 },
		],
		primary_action_label: __("Cancel Session"),
		primary_action: ({ reason }) => {
			frappe.confirm(__("Cancel the session on {0}?", [session.date_fmt]), () => {
				slcm.dialog.run_busy(d, __("Cancelling the session..."), () => frappe.call({
					method: CTT_METHOD + "cancel_class_session",
					args: { time_table: session.name, reason },
				})).then((done) => {
					if (!done) return;
					d.hide();
					frappe.show_alert({ message: __("Session on {0} cancelled.", [session.date_fmt]), indicator: "green" }, 6);
					on_done && on_done();
				});
			});
		},
	});
	ctt_make_danger(d.get_primary_btn());
	d.show();
};

slcm.class_time_table.CreateWizard = class CreateWizard {
	constructor(frm, info, edit) {
		this.frm = frm;
		this.info = info;
		this.cls = info.class;
		this.edit = edit || null;  // get_session_for_edit + on_saved, in edit mode
		this.scope = CTT_SCOPE_THIS; // edit mode: Apply Changes To
		this.step = 0;
		this.plan = null;       // {summary, sessions} from preview_class_time_table
		this.schedule_key = null;
		this.weeks = [];        // [{start_date, end_date, students: [row]}]
		this.upload = null;     // {assign: {student: week no}, problems, file_url} from an uploaded split
		this.is_busy = false;

		this.make_dialog();
		this.set_defaults();
		this.show_step(0);
		this.d.show();
	}

	make_dialog() {
		const me = this;
		this.d = new frappe.ui.Dialog({
			title: this.edit ? __("Edit Time Table") : __("Create Time Table"),
			size: "extra-large",
			fields: [
				{ fieldtype: "HTML", fieldname: "steps_html" },

				// 1. Schedule
				...(this.edit ? this.edit_schedule_fields() : this.create_schedule_fields()),
				{ fieldtype: "Section Break", fieldname: "s1_term" },
				{ fieldtype: "HTML", fieldname: "term_html" },

				// 2. Preview: every session of the schedule, and why any is skipped
				{ fieldtype: "Section Break", fieldname: "s_preview" },
				{ fieldtype: "HTML", fieldname: "preview_html" },

				// 3. Class Participation
				{ fieldtype: "Section Break", fieldname: "s2" },
				{ fieldtype: "Select", fieldname: "create_cp", label: __("Create Class Participation?"),
					options: "Yes\nNo", default: "No", onchange: () => me.on_cp_toggle() },
				{ fieldtype: "Column Break" },
				{ fieldtype: "HTML", fieldname: "cp_help" },
				{ fieldtype: "Section Break", fieldname: "s2_weeks", label: __("Weeks") },
				{ fieldtype: "Date", fieldname: "cp_start_date", label: __("Start Date"), onchange: () => me.on_cp_dates_change() },
				{ fieldtype: "Date", fieldname: "cp_end_date", label: __("End Date"), onchange: () => me.on_cp_dates_change() },
				{ fieldtype: "Column Break" },
				{ fieldtype: "Int", fieldname: "cp_weeks", label: __("Number of Weeks"), non_negative: 1,
					description: __("Teaching weeks between the dates (weeks with at least one class; holiday weeks are left out). Enter fewer to use only the first ones, one week per group."),
					onchange: () => me.render_weeks() },
				{ fieldtype: "Select", fieldname: "split_method", label: __("Split Students"),
					options: ["Group", "One-by-one", "Random", "Upload"].join("\n"), default: "Group",
					description: __("Group: alphabetical blocks, A–F in week 1, G–L in week 2 ... One-by-one: 1st student to week 1, 2nd to week 2 ... Random: shuffled, so name order favours no one. Upload: set each student's week in an Excel sheet. Week sizes differ by at most one student."),
					onchange: () => me.on_split_method_change() },
				{ fieldtype: "Button", fieldname: "split_btn", label: __("Split Students by Week"),
					depends_on: "eval:doc.split_method != 'Upload'", click: () => me.render_weeks(true) },
				{ fieldtype: "Section Break", fieldname: "s2_upload", label: __("Upload the Week Split") },
				{ fieldtype: "HTML", fieldname: "cp_upload_help" },
				{ fieldtype: "Button", fieldname: "cp_download", label: __("Download Excel Template"), click: () => me.download_cp_template() },
				{ fieldtype: "Column Break" },
				{ fieldtype: "Attach", fieldname: "cp_file", label: __("Upload Filled Template"),
					description: __("Upload the template after filling in Week No for every student."),
					onchange: () => me.read_cp_upload() },
				{ fieldtype: "Section Break", fieldname: "s2_preview" },
				{ fieldtype: "HTML", fieldname: "cp_preview_html" },

				// 4. Summary
				{ fieldtype: "Section Break", fieldname: "s3" },
				{ fieldtype: "HTML", fieldname: "summary_html" },
			],
			primary_action_label: __("Next"),
			primary_action: () => me.next(),
			secondary_action_label: __("Back"),
			secondary_action: () => me.back(),
		});
		this.d.$wrapper.addClass("ctt-dialog");

		if (this.edit) this.add_edit_actions();

		// While a request runs the dialog cannot be closed (close button, Esc,
		// clicking outside), so the outcome is always seen in it.
		const hide = this.d.hide.bind(this.d);
		this.d.hide = (...args) => (this.is_busy ? this.nudge_busy() : hide(...args));
		this.d.$wrapper.on("hide.bs.modal", (e) => {
			if (this.is_busy) {
				e.preventDefault();
				this.nudge_busy();
			}
		});

		// Esc goes back a step; on the first step it closes (unless busy, above)
		slcm.dialog.back_on_escape(this.d, () => {
			if (this.step === CTT_STEP.SCHEDULE || this.is_busy) return false;
			this.back();
			return true;
		});
	}

	/** Create: Date & Recurrence, then weekday time slots with an optional
	 * venue each and the Calendar Exclusions, as in Bulk Time Table. */
	create_schedule_fields() {
		const me = this;
		return [
			{ fieldtype: "Section Break", fieldname: "s1" },
			{ fieldtype: "Data", fieldname: "title", label: __("Title"), reqd: 1, length: 500 },
			{ fieldtype: "Table MultiSelect", fieldname: "faculty", label: __("Faculty"), options: "Class Faculty", reqd: 1,
				description: __("Filled with the class's faculty. Remove anyone who does not take these sessions; the first is the lead faculty.") },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Color", fieldname: "color", label: __("Time Table Color"),
				description: __("Colour of these classes on the calendars.") },
			{ fieldtype: "Section Break", fieldname: "s1_repeat", label: __("Date & Recurrence") },
			{ fieldtype: "Date", fieldname: "schedule_date", label: __("Start Date"), reqd: 1,
				description: __("Date of the first class. If that day is not free, the schedule starts on the next free date."),
				onchange: () => {
					me.slots?.set_default_day();
					me.on_schedule_change();
				} },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Select", fieldname: "repeat_frequency", label: __("Repeat"),
				options: ["Weekly", "Daily", "Monthly", "Never"].join("\n"), default: "Weekly",
				onchange: () => me.on_repeat_change() },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Date", fieldname: "repeats_till", label: __("Repeats Till"),
				depends_on: "eval:doc.repeat_frequency != 'Never'",
				mandatory_depends_on: "eval:doc.repeat_frequency != 'Never'",
				onchange: () => me.on_repeat_change() },
			{ fieldtype: "Section Break", fieldname: "s1_slots", label: __("Time Slots & Schedule") },
			{ fieldtype: "HTML", fieldname: "slots_html" },
			...slcm.timetable.exclusion_fields(() => {
				me.slots?.render();
				me.on_schedule_change();
			}),
		];
	}

	/** Edit: one session's (or the series') date, time and venue, unchanged. */
	edit_schedule_fields() {
		const me = this;
		return [
			{ fieldtype: "Section Break", fieldname: "s1" },
			{ fieldtype: "HTML", fieldname: "apply_to_html" },
			{ fieldtype: "Data", fieldname: "title", label: __("Title"), reqd: 1, length: 500 },
			{ fieldtype: "Table MultiSelect", fieldname: "faculty", label: __("Faculty"), options: "Class Faculty", reqd: 1,
				description: __("Filled with the class's faculty. Remove anyone who does not take these sessions; the first is the lead faculty.") },
			{ fieldtype: "Link", fieldname: "venue", label: __("Venue"), options: "Venue Master",
				description: __("Optional. Leave empty if the room is not fixed yet.") },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Date", fieldname: "schedule_date", label: __("Schedule Date"), reqd: 1,
				description: __("Date of the first class."), onchange: () => me.on_schedule_change() },
			// 12-hour pickers (Hour / Minute / AM-PM) that keep the hidden
			// fields in the "HH:MM:SS" Time format the server stores
			{ fieldtype: "Data", fieldname: "from_time", hidden: 1 },
			{ fieldtype: "HTML", fieldname: "from_time_html" },
			{ fieldtype: "Data", fieldname: "to_time", hidden: 1 },
			{ fieldtype: "HTML", fieldname: "to_time_html" },
			{ fieldtype: "Color", fieldname: "color", label: __("Time Table Color"),
				description: __("Colour of these classes on the calendars.") },
			{ fieldtype: "Section Break", fieldname: "s1_repeat", label: __("Repeat") },
			{ fieldtype: "Select", fieldname: "repeat_frequency", label: __("Repeat"),
				options: ["Never", "Daily", "Weekly", "Monthly"].join("\n"), default: "Weekly",
				onchange: () => me.on_repeat_change() },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Date", fieldname: "repeats_till", label: __("Repeats Till"),
				depends_on: "eval:doc.repeat_frequency != 'Never'",
				mandatory_depends_on: "eval:doc.repeat_frequency != 'Never'",
				onchange: () => me.on_repeat_change() },
		];
	}

	/** Edit mode footer, left of Save: Cancel Session (this occurrence only,
	 * while attendance is not marked) and Delete (this session or this and the
	 * following, by "Apply Changes To"; its label follows that choice). */
	add_edit_actions() {
		const buttons = [];
		if (frappe.model.can_write("Time Table") && !this.edit.attendance_marked) {
			this.$cancel_btn = $(`<button type="button" class="btn btn-default btn-sm ctt-cancel-btn"></button>`)
				.text(__("Cancel Session"))
				.on("click", () => this.cancel_edit());
			buttons.push(this.$cancel_btn);
		}
		if (frappe.model.can_delete("Time Table")) {
			this.$delete_btn = ctt_danger_button(__("Delete")).on("click", () => this.delete_edit());
			buttons.push(this.$delete_btn);
		}
		if (!buttons.length) return;
		const $footer = this.d.footer || this.d.$wrapper.find(".modal-footer");
		$footer.removeClass("hide");
		const $actions = this.d.custom_actions && this.d.custom_actions.length
			? this.d.custom_actions : $footer.find(".custom-actions");
		if ($actions.length) $actions.addClass("ctt-edit-actions").append(buttons);
		else $footer.prepend(buttons);
	}

	/** Cancel this session (saved values, not unsaved edits) over the dialog;
	 * once cancelled the Edit dialog closes, as after Save. */
	cancel_edit() {
		const e = this.edit;
		slcm.class_time_table.cancel_session(ctt_session_slot(e), () => {
			this.d.hide();
			e.on_saved && e.on_saved();
		});
	}

	set_defaults() {
		const { term_start_date: start, term_end_date: end } = this.info;
		const today = frappe.datetime.get_today();
		const first = start && today < start ? start : end && today > end ? start : today;
		const e = this.edit;
		// A new schedule starts with every faculty of the class, in its order
		const faculty = e ? e.faculty || [] : this.cls.faculty_list || [];
		if (e) {
			this.render_time_picker("from_time", __("From Time"));
			this.render_time_picker("to_time", __("To Time"));
			new slcm.timetable.VenueAvailability(() => this.venue_check_args()).attach(this.d.fields_dict.venue);
		} else {
			this.make_slot_editor();
		}
		// Filled at once: waiting for anything first let a late fill overwrite
		// what the user had already picked (the time, on a slow site)
		this.d.set_values(e
			? {
				title: e.title || ctt_class_label(this.cls),
				venue: e.venue,
				color: e.color,
				schedule_date: e.schedule_date,
				from_time: e.from_time,
				to_time: e.to_time,
				repeat_frequency: e.repeat_frequency,
				repeats_till: e.repeats_till || "",
			}
			: {
				title: ctt_class_label(this.cls),
				schedule_date: first,
				repeat_frequency: "Weekly",
				repeats_till: end || "",
			}).then(() => (e
				? ["from_time", "to_time"].forEach((f) => this.sync_time_picker(f))
				: this.slots.set_default_day()));
		// Pills show the faculty's name only once its link title is cached; set
		// then, unless faculty were already picked by hand meanwhile
		Promise.all(faculty.map((f) => frappe.utils.fetch_link_title("Faculty", f))).catch(() => null).then(() => {
			if (!(this.d.get_value("faculty") || []).length) this.d.set_value("faculty", ctt_faculty_rows(faculty));
		});
		if (e) {
			this.render_scope();
			this.set_scope(CTT_SCOPE_THIS);
		}
		this.limit_dates_to_term();
		this.render_term();
		this.d.fields_dict.cp_help.$wrapper.html(`<div class="ctt-help">
			${__("The class's {0} students are split into one Class Participation group per week. Each week, its group's participation is recorded in that week's classes (up to {1} class hours a week).", [this.info.students.length, CTT_MAX_CP_HOURS])}
		</div>`);
		this.d.fields_dict.cp_upload_help.$wrapper.html(`<div class="ctt-help">
			<b>1.</b> ${__("Download the template: every student of the class with a Week No column (pre-filled with the current split), and a Weeks sheet with each week's dates.")}<br>
			<b>2.</b> ${__("Set the Week No (1 to the number of weeks) for each student and save the file.")}<br>
			<b>3.</b> ${__("Upload it here. The split is shown below to check before you continue.")}
		</div>`);
	}

	/** Create mode: weekday chips and time slots (slot_schedule_editor.js). */
	make_slot_editor() {
		this.slots = new slcm.timetable.SlotEditor({
			$wrapper: this.d.fields_dict.slots_html.$wrapper,
			get_repeat: () => this.d.get_value("repeat_frequency"),
			get_start_date: () => this.d.get_value("schedule_date"),
			get_repeats_till: () => this.d.get_value("repeats_till"),
			skip_weekly_off: () => cint(this.d.get_value("skip_holidays")),
			on_change: () => this.on_schedule_change(),
		});
	}

	/** Hour (1–12), Minute (5-minute steps) and AM/PM selects for a hidden
	 * Time field; the field gets "HH:MM:SS" once all three are picked. */
	render_time_picker(fieldname, label) {
		// Hour and Minute start blank ("Hour" / "Min"); AM/PM is always AM or PM
		// (AM until changed), never a blank "AM / PM" choice
		const opts = (values, placeholder) => (placeholder ? `<option value="">${placeholder}</option>` : "")
			+ values.map((v) => `<option value="${v}">${v}</option>`).join("");
		const hours = Array.from({ length: 12 }, (_, i) => String(i + 1));
		const minutes = Array.from({ length: 12 }, (_, i) => String(i * 5).padStart(2, "0"));
		const $w = this.d.fields_dict[`${fieldname}_html`].$wrapper;
		$w.html(`<div class="form-group ctt-time-control">
			<label class="control-label reqd">${label}</label>
			<div class="ctt-time-pick">
				<select class="form-control ctt-tp-hour">${opts(hours, __("Hour"))}</select>
				<span class="ctt-tp-sep">:</span>
				<select class="form-control ctt-tp-minute">${opts(minutes, __("Min"))}</select>
				<select class="form-control ctt-tp-ampm">${opts(["AM", "PM"])}</select>
			</div>
		</div>`);
		$w.on("change", "select", () => {
			const h = $w.find(".ctt-tp-hour").val(), m = $w.find(".ctt-tp-minute").val(), ap = $w.find(".ctt-tp-ampm").val();
			let value = "";
			if (h && m && ap) {
				const hh = (cint(h) % 12) + (ap === "PM" ? 12 : 0);
				value = `${String(hh).padStart(2, "0")}:${m}:00`;
			}
			this.d.set_value(fieldname, value);
			this.on_schedule_change();
		});
	}

	/** Show a hidden Time field's "HH:MM:SS" value in its 12-hour picker. */
	sync_time_picker(fieldname) {
		const $w = this.d.fields_dict[`${fieldname}_html`].$wrapper;
		const value = this.d.get_value(fieldname);
		if (!value) return;
		const [h, m] = String(value).split(":").map(Number);
		const minute = String(m || 0).padStart(2, "0");
		// A saved minute off the 5-minute steps (e.g. 9:07) is kept as an option
		const $min = $w.find(".ctt-tp-minute");
		if (!$min.find(`option[value="${minute}"]`).length) $min.append(`<option value="${minute}">${minute}</option>`);
		$w.find(".ctt-tp-hour").val(String(h % 12 || 12));
		$min.val(minute);
		$w.find(".ctt-tp-ampm").val(h < 12 ? "AM" : "PM");
	}

	/** Schedule Date and Repeats Till can only be picked within the term. */
	limit_dates_to_term() {
		const { term_start_date: start, term_end_date: end } = this.info;
		if (!(start && end)) return;
		["schedule_date", "repeats_till"].forEach((f) => {
			const dp = this.d.fields_dict[f].datepicker;
			if (dp) dp.update({ minDate: frappe.datetime.str_to_obj(start), maxDate: frappe.datetime.str_to_obj(end) });
		});
		this.d.set_df_property("repeats_till", "description",
			__("Last date of the series, within the term ({0} – {1}).", [ctt_date(start), ctt_date(end)]));
	}

	/** The term (own row under Repeat) and its Institutional Calendar holidays,
	 * on which no class is scheduled. */
	render_term() {
		const { term_start_date: start, term_end_date: end } = this.info;
		const holidays = this.info.holidays || [];
		const rows = holidays.map((h) => `<tr>
			<td class="ctt-nowrap">${h.start_date === h.end_date ? ctt_date(h.start_date) : `${ctt_date(h.start_date)} – ${ctt_date(h.end_date)}`}</td>
			<td>${ctt_esc(h.name1)}</td>
		</tr>`).join("");
		this.d.fields_dict.term_html.$wrapper.html(`
			<div class="ctt-help">
				${__("Term")}: <b>${ctt_esc(this.info.term_name)}</b><br>
				${start && end ? `${ctt_date(start)} – ${ctt_date(end)}<br>` : ""}
				${this.edit
					? __("All classes must fall within the term. Holidays and weekly offs are skipped.")
					: __("All classes must fall within the term. Holidays and weekly offs are skipped unless unticked under Calendar Exclusions.")}
			</div>
			<div class="ctt-sub-title">${__("Holidays in this Term ({0})", [holidays.length])}</div>
			${holidays.length ? `<div class="ctt-table-wrap ctt-holidays-wrap"><table class="ctt-table">
					<thead><tr><th>${__("Date")}</th><th>${__("Holiday")}</th></tr></thead>
					<tbody>${rows}</tbody>
				</table></div>
				<div class="ctt-banner warn" style="margin-top:8px">${__("No class is scheduled on these holidays: a class of the series that falls on one is skipped, not moved.")}</div>`
				: `<div class="ctt-muted">${__("No holidays in the Institutional Calendar for this term.")}</div>`}`);
	}

	/* ---------------- navigation ---------------- */

	show_step(step) {
		this.step = step;
		CTT_STEPS.forEach((s, i) => {
			s.sections.forEach((fn) => {
				const sec = this.d.fields_dict[fn];
				const $w = sec && (sec.wrapper || sec.$wrapper);
				if ($w) $($w).toggle(i === step);
			});
		});
		if (step === CTT_STEP.CP) this.on_cp_toggle();
		this.render_steps();
		this.render_context();
		this.d.get_secondary_btn().toggle(step > 0);
		if (this.edit) {
			// Editing is the Schedule step alone: no step bar (its section, with
			// the divider under it, would be an empty band above the form)
			this.d.fields_dict.steps_html.$wrapper.closest(".form-section").hide();
			this.d.set_primary_action(__("Save"), () => this.save_edit());
			return;
		}
		this.set_step_action(step);
		if (step === CTT_STEP.PREVIEW) this.render_preview();
		if (step === CTT_STEP.SUMMARY) this.render_summary();
		this.d.$wrapper.find(".modal-body").scrollTop(0);
	}

	/** Next, or Create Time Table on the last step. The Preview step cannot go
	 * on while nothing (or too much) would be created. */
	set_step_action(step) {
		const blocked = step === CTT_STEP.PREVIEW && !this.can_create();
		const label = step === CTT_STEP.SUMMARY ? __("Create Time Table")
			: blocked && !this.plan.summary.create ? __("Nothing to Create")
			: __("Next");
		this.d.set_primary_action(label, () => this.next());
		this.d.get_primary_btn().prop("disabled", blocked).attr("aria-disabled", String(blocked));
	}

	render_steps() {
		const html = CTT_STEPS.map((s, i) => {
			const state = i < this.step ? "done" : i === this.step ? "active" : "";
			return `<div class="ctt-step ${state}">
				<span class="ctt-step-no">${i < this.step ? "&#10003;" : i + 1}</span>
				<span class="ctt-step-label">${s.label}</span>
			</div>`;
		}).join(`<div class="ctt-step-line"></div>`);
		this.d.fields_dict.steps_html.$wrapper.html(`<div class="ctt-steps">${html}</div>`);
	}

	/** Which class this is for, kept in view on every step (own row under the header). */
	render_context() {
		let $ctx = this.d.$wrapper.find(".ctt-context");
		if (!$ctx.length) {
			$ctx = $(`<div class="ctt-context"></div>`).insertAfter(this.d.$wrapper.find(".modal-header"));
		}
		$ctx.html(ctt_context_chips(this.cls, this.info));
	}

	back() {
		if (this.step > 0) this.show_step(this.step - 1);
	}

	async next() {
		if (this.step === CTT_STEP.SCHEDULE) {
			if (!(await this.validate_schedule())) return;
		} else if (this.step === CTT_STEP.PREVIEW) {
			if (!this.can_create()) return;
		} else if (this.step === CTT_STEP.CP) {
			if (!this.validate_cp()) return;
		} else {
			return this.create();
		}
		this.show_step(this.step + 1);
	}

	/* ---------------- step 1: schedule ---------------- */

	schedule_values() {
		const v = this.d.get_values(true) || {};
		const repeat = v.repeat_frequency || "Never";
		const s = {
			class_name: this.cls.name,
			title: v.title,
			faculty: ctt_faculty_ids(v.faculty),
			color: v.color,
			schedule_date: v.schedule_date,
			repeat_frequency: repeat,
			repeats_till: repeat === "Never" ? null : v.repeats_till,
		};
		if (this.edit) return { ...s, venue: v.venue || null, from_time: v.from_time, to_time: v.to_time };
		// Create: the slot pattern, in the shape slot_schedule.parse_schedule reads
		return {
			...s,
			start_date: v.schedule_date,
			repeat,
			slots: this.slots.values().slots || [],
			...slcm.timetable.exclusion_values(this.d),
		};
	}

	last_date(s) {
		return s.repeat_frequency === "Never" ? s.schedule_date : s.repeats_till;
	}

	async validate_schedule() {
		const s = this.schedule_values();
		const missing = [
			[s.title, __("Title")], [s.faculty.length, __("Faculty")], [s.schedule_date, __("Start Date")],
			[s.repeat_frequency === "Never" || s.repeats_till, __("Repeats Till")],
		].filter(([v]) => !v).map(([, label]) => label);
		if (missing.length) {
			frappe.msgprint(__("Please fill: {0}", [missing.join(", ")]));
			return false;
		}
		const slots = this.slots.values();
		if (slots.error) {
			frappe.msgprint(slots.error);
			return false;
		}
		const last = this.last_date(s);
		if (last < s.schedule_date) {
			frappe.msgprint(__("Repeats Till cannot be before the Start Date."));
			return false;
		}
		const { term_start_date: ts, term_end_date: te } = this.info;
		if (ts && te && (s.schedule_date < ts || last > te)) {
			frappe.msgprint({
				title: __("Outside the Academic Term"),
				message: __("{0} runs from {1} to {2}. Start Date and Repeats Till must be within those dates.",
					[this.info.term_name, ctt_date(ts), ctt_date(te)]),
				indicator: "red",
			});
			return false;
		}

		const res = await this.run_busy(__("Checking holidays, venues and faculty for each session..."), [], () =>
			frappe.call({ method: CTT_METHOD + "preview_class_time_table", args: { data: s } })
		);
		if (!res) return false;
		// The Preview step shows the outcome; with nothing to create it lists why
		this.plan = res;
		if (!this.can_create()) return true;

		// A changed schedule resets the participation weeks to its range
		const key = JSON.stringify([s.schedule_date, last, this.scheduled_dates()]);
		if (key !== this.schedule_key) {
			this.schedule_key = key;
			const n = this.teaching_weeks(s.schedule_date, last).length;
			this.d.set_values({ cp_start_date: s.schedule_date, cp_end_date: last, cp_weeks: n });
		}
		return true;
	}

	on_schedule_change() {
		// Re-checked when leaving the step
		this.plan = null;
	}

	/** Repeat belongs to the series: editing a session, a new Repeat or
	 * Repeats Till applies to this and the following occurrences. */
	on_repeat_change() {
		this.slots?.render(); // weekday chips only for Weekly
		this.on_schedule_change();
		const e = this.edit;
		if (!e || this.edit_future()) return;
		const v = this.d.get_values(true) || {};
		if ((v.repeat_frequency || "Never") === (e.repeat_frequency || "Never") && (v.repeats_till || "") === (e.repeats_till || "")) return;
		this.set_scope(CTT_SCOPE_FUTURE);
		frappe.show_alert({ message: __("Repeat applies to the series: changes will apply to this and the following sessions."), indicator: "blue" }, 6);
	}

	/* ---------------- edit mode ---------------- */

	edit_future() {
		return this.scope === CTT_SCOPE_FUTURE;
	}

	/** Edit: the dates and time the Venue badges check (slot_venue_availability.js),
	 * leaving out the sessions being edited; null until they are complete. */
	venue_check_args() {
		const v = this.d.get_values(true) || {};
		if (!v.schedule_date || !v.from_time || !v.to_time || v.to_time <= v.from_time) return null;
		const future = this.edit_future();
		const repeat = future ? v.repeat_frequency || "Never" : "Never";
		if (repeat !== "Never" && !slcm.timetable.valid_repeat_range(v.schedule_date, v.repeats_till)) return null;
		const weekday = CTT_WEEKDAYS[moment(v.schedule_date).isoWeekday() - 1];
		return {
			schedule: {
				start_date: v.schedule_date,
				repeat,
				repeats_till: repeat === "Never" ? null : v.repeats_till,
				slots: [{ day: weekday, from_time: v.from_time, to_time: v.to_time }],
			},
			time_table: this.edit.name,
			scope: future ? "future" : "this",
		};
	}

	/** Apply Changes To: two radio buttons side by side (both labels always in
	 * full), the help under them following the choice. */
	render_scope() {
		const id = `ctt-scope-${frappe.utils.get_random(6)}`;
		const option = (scope, label) => `<label class="ctt-scope-opt" data-scope="${scope}">
			<input type="radio" name="${id}" value="${scope}">
			<span>${label}</span>
		</label>`;
		const $w = this.d.fields_dict.apply_to_html.$wrapper;
		$w.html(`<div class="form-group">
			<div class="control-label" id="${id}-label">${__("Apply Changes To")}</div>
			<div class="ctt-scope" role="radiogroup" aria-labelledby="${id}-label" aria-describedby="${id}-help">
				${option(CTT_SCOPE_THIS, __("This session"))}
				${option(CTT_SCOPE_FUTURE, `${__("This and following")} <span class="ctt-scope-count">${cint(this.edit.following)}</span>`)}
			</div>
			<p class="help-box small text-muted ctt-scope-help" id="${id}-help"></p>
		</div>`);
		$w.on("change", "input[type=radio]", (ev) => this.set_scope(ev.target.value));
	}

	set_scope(scope) {
		this.scope = scope;
		this.d.fields_dict.apply_to_html.$wrapper.find(".ctt-scope-opt").each((_, el) => {
			const on = el.dataset.scope === scope;
			el.classList.toggle("active", on);
			el.querySelector("input").checked = on;
		});
		this.on_apply_to_change();
	}

	/** This session: its own date, time, venue ... This and following: the
	 * same for every later session; a new Schedule Date, Repeat or Repeats Till
	 * rebuilds the series from that date. */
	on_apply_to_change() {
		const future = this.edit_future();
		const e = this.edit;
		this.d.set_df_property("schedule_date", "description", future
			? __("First session from here on. A new date rebuilds the following sessions from it.")
			: __("Date of this session."));
		this.d.fields_dict.apply_to_html.$wrapper.find(".ctt-scope-help").text(future
			? __("{0} session(s) from {1} to {2}. Changing the Schedule Date, Repeat or Repeats Till rebuilds them from the new date; sessions with marked attendance are kept. Availability is checked before anything changes.",
				[e.following, ctt_date(e.schedule_date), ctt_date(e.series_end)])
			: __("Only the session on {0} is updated. Availability is checked before anything changes.", [ctt_date(e.schedule_date)]));
		if (this.$delete_btn) {
			ctt_set_button_label(this.$delete_btn, future ? __("Delete This and Following") : __("Delete This Session"));
		}
		if (!future) {
			// Repeat belongs to the series: back to its saved values
			this.d.set_value("repeat_frequency", e.repeat_frequency);
			this.d.set_value("repeats_till", e.repeats_till || "");
		}
	}

	async save_edit(drop_cp_weeks) {
		const s = this.schedule_values();
		const future = this.edit_future();
		const missing = [
			[s.title, __("Title")], [s.faculty.length, __("Faculty")], [s.schedule_date, __("Schedule Date")],
			[s.from_time, __("From Time")], [s.to_time, __("To Time")],
			[!future || s.repeat_frequency === "Never" || s.repeats_till, __("Repeats Till")],
		].filter(([v]) => !v).map(([, label]) => label);
		if (missing.length) {
			frappe.msgprint(__("Please fill: {0}", [missing.join(", ")]));
			return;
		}
		if (s.from_time >= s.to_time) {
			frappe.msgprint(__("To Time must be after From Time."));
			return;
		}
		const last = future && s.repeat_frequency !== "Never" ? s.repeats_till : s.schedule_date;
		if (last < s.schedule_date) {
			frappe.msgprint(__("Repeats Till cannot be before this session's date."));
			return;
		}
		const { term_start_date: ts, term_end_date: te } = this.info;
		if (ts && te && (s.schedule_date < ts || last > te)) {
			frappe.msgprint({
				title: __("Outside the Academic Term"),
				message: __("{0} runs from {1} to {2}. Sessions must be within those dates.",
					[this.info.term_name, ctt_date(ts), ctt_date(te)]),
				indicator: "red",
			});
			return;
		}

		const data = { title: s.title, faculty: s.faculty, venue: s.venue, color: s.color,
			from_time: s.from_time, to_time: s.to_time, schedule_date: s.schedule_date };
		if (future) Object.assign(data, { repeat_frequency: s.repeat_frequency, repeats_till: s.repeats_till });
		if (drop_cp_weeks) data.drop_cp_weeks = 1;
		const args = { time_table: this.edit.name, data, scope: future ? "future" : "this" };

		// 1. Availability of every date and what would change - nothing saved yet
		const check = await this.run_busy(__("Checking venue, faculty and holidays for each date..."), [],
			() => frappe.call({ method: CTT_METHOD + "check_class_time_table_update", args }));
		if (!check) return;
		if (check.errors.length) {
			frappe.msgprint({ title: __("Time Slot Unavailable"), message: check.errors.join("<br>"), indicator: "orange" });
			return;
		}
		// Class Participation weeks the new dates no longer reach: delete them, or cancel
		if ((check.cp_outside || []).length) {
			this.confirm_cp_weeks_drop(check.cp_outside, () => this.save_edit(true));
			return;
		}

		// 2. Confirm, then save (the server checks again)
		const count = check.rebuild ? check.create : check.update;
		ctt_confirm({
			title: __("Review Changes"),
			html: this.edit_confirm_html(check),
			primary: count === 1 ? __("Update Session") : __("Update {0} Sessions", [count]),
		}, async () => {
			const m = await this.run_busy(__("Updating the Time Table..."), [
				{ label: "Updating", text: __("Updating sessions..."), unit: __("Session {0} of {1}"), from: 0, to: 100 },
			], () => frappe.call({ method: CTT_METHOD + "update_class_time_table", args }));
			if (!m) return;
			this.d.hide();
			frappe.show_alert({
				message: m.rebuild
					? __("Time Table rebuilt: {0} session(s) scheduled, {1} kept.", [m.create, m.keep])
					: __("{0} session(s) updated.", [m.update]),
				indicator: "green",
			}, 7);
			this.edit.on_saved && this.edit.on_saved();
		});
	}

	/** Delete this session, or this and the following ones of its series. A dry
	 * run lists what would go first; sessions with attendance taken are kept. */
	async delete_edit() {
		const future = this.edit_future();
		const args = { time_table: this.edit.name, scope: future ? "future" : "this" };
		const check = await this.run_busy(__("Checking the sessions to delete..."), [],
			() => frappe.call({ method: CTT_METHOD + "check_class_time_table_delete", args }));
		if (!check) return;
		if (check.errors.length) {
			frappe.msgprint({ title: __("Cannot Delete"), message: check.errors.join("<br>"), indicator: "orange" });
			return;
		}
		ctt_confirm({
			title: future ? __("Delete Sessions") : __("Delete Session"),
			html: this.delete_confirm_html(check, future),
			primary: check.delete === 1 ? __("Delete Session") : __("Delete {0} Sessions", [check.delete]),
			danger: true,
		}, async () => {
			const m = await this.run_busy(__("Deleting sessions..."), [
				{ label: "Deleting", text: __("Deleting sessions..."), unit: __("Session {0} of {1}"), from: 0, to: 100 },
			], () => frappe.call({ method: CTT_METHOD + "delete_class_time_table", args }));
			if (!m) return;
			this.d.hide();
			frappe.show_alert({
				message: m.keep
					? __("{0} session(s) deleted, {1} kept (attendance taken).", [m.delete, m.keep])
					: __("{0} session(s) deleted.", [m.delete]),
				indicator: "green",
			}, 7);
			this.edit.on_saved && this.edit.on_saved();
		});
	}

	delete_confirm_html(check, future) {
		return ctt_delete_confirm_html(check, future);
	}

	/** The Class Participation weeks outside the new schedule, in a table, with
	 * Delete (they are taken off the series and their groups deleted, then the
	 * save carries on) or Cancel (nothing changes). A week with participation
	 * already recorded cannot be deleted. */
	confirm_cp_weeks_drop(weeks, on_delete) {
		const locked = weeks.filter((w) => w.recorded);
		const rows = weeks.map((w) => `<tr>
			<td><b>${__("Week {0}", [w.idx])}</b></td>
			<td>${ctt_esc(w.week_name)}</td>
			<td class="ctt-nowrap">${ctt_esc(w.dates)}</td>
			<td>${w.students}</td>
			<td>${w.recorded
				? `<span class="ctt-badge warn">${__("Participation recorded")}</span>`
				: `<span class="ctt-badge bad">${__("Will be deleted")}</span>`}</td>
		</tr>`).join("");
		const d = new frappe.ui.Dialog({
			title: __("Class Participation Weeks Outside the Schedule"),
			size: "large",
			fields: [{ fieldtype: "HTML", options: `<div class="ctt-dialog">
				<div class="ctt-banner warn">${locked.length
					? __("{0} week(s) fall outside the new dates. Participation is already recorded in {1} of them, so they cannot be deleted; kindly choose dates that still cover them.", [weeks.length, locked.length])
					: __("{0} Class Participation week(s) fall outside the new dates. Delete them to continue, or cancel and choose other dates.", [weeks.length])}</div>
				<div class="ctt-table-wrap" style="max-height:320px"><table class="ctt-table">
					<thead><tr><th>${__("Week")}</th><th>${__("Group")}</th><th>${__("Dates")}</th><th>${__("Students")}</th><th>${__("Status")}</th></tr></thead>
					<tbody>${rows}</tbody>
				</table></div>
				${locked.length ? "" : `<div class="ctt-muted" style="margin-top:8px">${__("Deleting takes these weeks off the schedule and deletes their student groups. Nothing is saved until you confirm the next step.")}</div>`}
			</div>` }],
			secondary_action_label: __("Cancel"),
			secondary_action: () => d.hide(),
		});
		if (!locked.length) {
			d.set_primary_action(__("Delete Weeks & Continue"), () => {
				d.hide();
				on_delete();
			});
			ctt_make_danger(d.get_primary_btn());
		}
		d.show();
	}

	/** What Save will do, with each date's availability. */
	edit_confirm_html(check) {
		const badge = { ok: "ok", faculty_warn: "warn", kept: "", holiday: "bad", venue: "bad" };
		const label = { ok: __("Available"), faculty_warn: __("Faculty busy"), kept: __("Kept"),
			holiday: __("Skipped"), venue: __("Skipped") };
		const rows = check.rows.map((r) => `<tr>
			<td class="ctt-nowrap">${ctt_esc(r.date_fmt)}</td>
			<td><span class="ctt-badge ${badge[r.status] || ""}">${label[r.status] || ctt_esc(r.status)}</span></td>
			<td>${ctt_esc(r.note)}</td>
		</tr>`).join("");
		const busy = check.rows.filter((r) => r.status === "faculty_warn").length;
		const head = check.rebuild
			? __("{0} session(s) from this one will be replaced by <b>{1}</b> new session(s).", [check.replace, check.create])
				+ (check.keep ? " " + __("{0} session(s) with marked attendance are kept.", [check.keep]) : "")
				+ ((check.drop_weeks || []).length ? " " + __("{0} Class Participation week(s) will be deleted.", [check.drop_weeks.length]) : "")
			: __("<b>{0}</b> session(s) will be updated.", [check.update]) + (busy ? "" : " " + __("Every date is available."));
		const warn = busy
			? `<div class="ctt-banner warn">${__("A faculty of this session has another session at this time on {0} date(s); kindly confirm their availability.", [busy])}</div>` : "";
		return `<div class="ctt-dialog">
			<div class="ctt-banner ok">${head}</div>${warn}
			<div class="ctt-table-wrap" style="max-height:300px"><table class="ctt-table">
				<thead><tr><th>${__("Date")}</th><th>${__("Status")}</th><th>${__("Note")}</th></tr></thead>
				<tbody>${rows}</tbody>
			</table></div>
		</div>`;
	}

	/** Date of each class actually created (a date repeats for each of its slots). */
	scheduled_dates() {
		const sessions = (this.plan && this.plan.sessions) || [];
		return sessions.filter((x) => x.status !== "skipped").map((x) => x.date);
	}

	/* ---------------- step 2: preview ---------------- */

	/** Something to create, within the server's limit. */
	can_create() {
		const summary = this.plan && this.plan.summary;
		return Boolean(summary && summary.create && summary.create <= summary.max_sessions);
	}

	/** Counts, the week calendar and every session with its status and reason,
	 * as in Time Table Creation. Nothing is saved yet. */
	render_preview() {
		const { summary, sessions } = this.plan;
		const $w = this.d.fields_dict.preview_html.$wrapper;
		$w.html(`
			${this.overview_html()}
			${this.preview_banner(summary)}
			<div class="ctt-week-card">
				<div class="ctt-week-head">
					<div class="ctt-ov-title">${__("Week Preview")}</div>
					<div class="ctt-muted">${__("How the classes fall in a week. Nothing is saved until you create.")}</div>
				</div>
				<div class="ctt-week-preview"></div>
			</div>
			<div class="ctt-session-list"></div>`);
		new slcm.timetable.WeekPreview({
			$wrapper: $w.find(".ctt-week-preview"),
			sessions,
			start_date: summary.start_date,
			end_date: summary.end_date,
		});
		new slcm.timetable.SessionList({ $wrapper: $w.find(".ctt-session-list"), sessions });
	}

	preview_banner(summary) {
		if (!summary.create) {
			return `<div class="ctt-banner bad" role="alert">${__("None of the sessions in this schedule can be arranged: each date is a non-teaching day or excluded, or the class or venue is already booked at that time. The reason for each date is listed below. Go Back to choose other days, time slots, venues or dates.")}</div>`;
		}
		if (summary.create > summary.max_sessions) {
			return `<div class="ctt-banner bad" role="alert">${__("This would create {0} sessions; the limit is {1}. Go Back to shorten the date range or use fewer slots.", [summary.create, summary.max_sessions])}</div>`;
		}
		if (summary.warnings) return this.warnings_banner(summary);
		return `<div class="ctt-banner ok" role="status">${__("{0} session(s) can be arranged. Continue to set up Class Participation.", [`<b>${summary.create}</b>`])}</div>`;
	}

	/* ---------------- step 3: class participation ---------------- */

	cp_on() {
		return this.d.get_value("create_cp") === "Yes";
	}

	is_upload() {
		return this.d.get_value("split_method") === "Upload";
	}

	on_split_method_change() {
		this.on_cp_toggle();
	}

	on_cp_toggle() {
		const on = this.cp_on();
		["s2_weeks", "s2_preview"].forEach((fn) => {
			const sec = this.d.fields_dict[fn];
			$(sec.wrapper || sec.$wrapper).toggle(this.step === CTT_STEP.CP && on);
		});
		const up = this.d.fields_dict.s2_upload;
		$(up.wrapper || up.$wrapper).toggle(this.step === CTT_STEP.CP && on && this.is_upload());
		const one_day = this.schedule_values().repeat_frequency === "Never";
		["cp_start_date", "cp_end_date", "cp_weeks"].forEach((f) => this.d.set_df_property(f, "read_only", one_day ? 1 : 0));
		if (on) this.render_weeks();
	}

	max_weeks(start, end) {
		if (!start || !end || end < start) return 0;
		return Math.ceil((frappe.datetime.get_day_diff(end, start) + 1) / 7);
	}

	/** The 7-day weeks from start to end that have at least one class; weeks
	 * with none (holidays, breaks) are left out. */
	teaching_weeks(start, end) {
		const dates = this.scheduled_dates();
		const weeks = [];
		for (let i = 0; i < this.max_weeks(start, end); i++) {
			const w0 = frappe.datetime.add_days(start, 7 * i);
			const w6 = frappe.datetime.add_days(start, 7 * i + 6);
			const w1 = w6 > end ? end : w6;
			const classes = dates.filter((d) => d >= w0 && d <= w1).length;
			if (classes) weeks.push({ start_date: w0, end_date: w1, classes, students: [] });
		}
		return weeks;
	}

	on_cp_dates_change() {
		// New range: the number of weeks follows its teaching weeks
		const start = this.d.get_value("cp_start_date");
		const end = this.d.get_value("cp_end_date");
		if (start && end && end >= start) {
			const n = this.teaching_weeks(start, end).length;
			if (n && cint(this.d.get_value("cp_weeks")) !== n) {
				this.d.set_value("cp_weeks", n);
				return; // its onchange renders
			}
		}
		this.render_weeks();
	}

	/** Student order for the Random split: shuffled once, re-shuffled only
	 * when Split Students by Week is clicked. */
	random_order(reshuffle) {
		const names = this.info.students.map((st) => st.student);
		const same = this._random && this._random.length === names.length && names.every((n) => this._random.includes(n));
		if (reshuffle || !same) {
			const order = [...names];
			for (let i = order.length - 1; i > 0; i--) {
				const j = Math.floor(Math.random() * (i + 1));
				[order[i], order[j]] = [order[j], order[i]];
			}
			this._random = order;
		}
		const by_name = Object.fromEntries(this.info.students.map((st) => [st.student, st]));
		return this._random.map((n) => by_name[n]);
	}

	/** One group per teaching week (the first n when fewer are asked for);
	 * students split so week sizes differ by at most one. */
	build_weeks(reshuffle) {
		const start = this.d.get_value("cp_start_date");
		const end = this.d.get_value("cp_end_date");
		if (!this.max_weeks(start, end)) return { error: __("Set a Start Date on or before the End Date.") };
		const s = this.schedule_values();
		const last = this.last_date(s);
		if (start < s.schedule_date || end > last) {
			return {
				error: __("Class Participation dates must be within the schedule: {0} to {1}.",
					[ctt_date(s.schedule_date), ctt_date(last)]),
			};
		}
		const available = this.teaching_weeks(start, end);
		if (!available.length) return { error: __("No class falls between these dates, so there is no week to split the students into.") };

		const students = this.info.students;
		let n = cint(this.d.get_value("cp_weeks")) || available.length;
		n = Math.max(1, Math.min(n, available.length, students.length));
		const weeks = available.slice(0, n);

		const unassigned = [];
		const method = this.d.get_value("split_method");
		const deal_blocks = (list) => {
			// Consecutive blocks, the first (students % n) weeks one larger
			const base = Math.floor(list.length / n), extra = list.length % n;
			let at = 0;
			weeks.forEach((w, i) => {
				const size = base + (i < extra ? 1 : 0);
				w.students = list.slice(at, at + size);
				at += size;
			});
		};
		if (this.is_upload()) {
			// The uploaded Week No of each student; anyone without a usable one is listed apart
			const assign = (this.upload && this.upload.assign) || {};
			students.forEach((st) => {
				const no = cint(assign[st.student]);
				if (no >= 1 && no <= n) weeks[no - 1].students.push(st);
				else unassigned.push(st);
			});
		} else if (method === "One-by-one") {
			students.forEach((st, i) => weeks[i % n].students.push(st));
		} else if (method === "Random") {
			deal_blocks(this.random_order(reshuffle));
			const by = (a, b) => (a.student_name || a.student).localeCompare(b.student_name || b.student);
			weeks.forEach((w) => w.students.sort(by));
		} else {
			deal_blocks(students);
		}
		return { weeks, total: this.max_weeks(start, end), available: available.length, n, unassigned };
	}

	render_weeks(reshuffle) {
		const $out = this.d.fields_dict.cp_preview_html.$wrapper;
		if (!this.cp_on()) {
			$out.empty();
			return;
		}
		const res = this.build_weeks(reshuffle === true);
		if (res.error) {
			this.weeks = [];
			$out.html(`<div class="ctt-empty ctt-bad-text">${ctt_esc(res.error)}</div>`);
			return;
		}
		this.weeks = res.weeks;
		this.unassigned = res.unassigned;
		if (cint(this.d.get_value("cp_weeks")) !== res.n) this.d.set_value("cp_weeks", res.n);

		if (this.is_upload() && !this.upload) {
			$out.html(`<div class="ctt-empty">${__("Download the template, fill in each student's Week No, then upload it to see the split here.")}</div>`);
			return;
		}
		const upload_html = this.is_upload() ? this.upload_notes_html(res) : "";

		const sizes = res.weeks.map((w) => w.students.length);
		const no_class = res.total - res.available;
		const unused = res.available - res.n;
		$out.html(`
			${upload_html}
			<div class="ctt-muted" style="margin-bottom:8px">
				${__("{0} students split into {1} teaching week(s), {2} per week.", [
					this.info.students.length - res.unassigned.length, res.n,
					Math.min(...sizes) === Math.max(...sizes) ? sizes[0] : `${Math.min(...sizes)}–${Math.max(...sizes)}`,
				])}
				${__("{0} teaching week(s) between these dates.", [res.available])}
				${no_class ? __("{0} week(s) without any class (holidays) are left out.", [no_class]) : ""}
				${unused ? `<span class="ctt-bad-text">${__("The last {0} teaching week(s) will have no Class Participation.", [unused])}</span>` : ""}
			</div>
			${ctt_weeks_table(res.weeks)}`);
	}

	/** What the uploaded file gave: rows that could not be used and students
	 * left without a week. */
	upload_notes_html(res) {
		const problems = this.upload.problems || [];
		const left = res.unassigned || [];
		if (!problems.length && !left.length) {
			return `<div class="ctt-banner ok">${__("Every student has a week from the uploaded file.")}</div>`;
		}
		const list = (items) => `<ul class="ctt-list">${items.slice(0, 10).map((x) => `<li>${ctt_esc(x)}</li>`).join("")}
			${items.length > 10 ? `<li>${__("... and {0} more", [items.length - 10])}</li>` : ""}</ul>`;
		return `<div class="ctt-banner warn">
			${left.length ? `<b>${__("{0} student(s) have no week yet", [left.length])}</b>${list(left.map((s) => s.student_name || s.student))}` : ""}
			${problems.length ? `<b>${__("{0} row(s) in the file could not be used", [problems.length])}</b>${list(problems)}` : ""}
			${__("Correct the file and upload it again.")}
		</div>`;
	}

	download_cp_template() {
		const res = this.build_weeks();
		if (res.error) {
			frappe.msgprint(res.error);
			return;
		}
		// Pre-fill with the uploaded split when there is one, else alphabetical blocks
		let weeks = res.weeks;
		if (!this.upload) {
			const students = this.info.students;
			const base = Math.floor(students.length / res.n), extra = students.length % res.n;
			let at = 0;
			weeks = weeks.map((w, i) => {
				const size = base + (i < extra ? 1 : 0);
				const chunk = students.slice(at, at + size);
				at += size;
				return { ...w, students: chunk };
			});
		}
		this.run_busy(__("Preparing the Excel template..."), [], () =>
			frappe.call({
				method: CTT_METHOD + "download_cp_template",
				args: {
					class_name: this.cls.name,
					weeks: weeks.map((w) => ({ start_date: w.start_date, end_date: w.end_date, students: w.students.map((st) => st.student) })),
				},
			})
		).then((m) => m && ctt_download_base64(m.content, m.filename, m.mime));
	}

	async read_cp_upload() {
		const file_url = this.d.get_value("cp_file");
		if (!file_url) {
			this.upload = null;
			this.render_weeks();
			return;
		}
		const res = this.build_weeks();
		const m = await this.run_busy(__("Reading the uploaded file..."), [
			{ label: "Reading", text: __("Reading the uploaded file..."), unit: __("Row {0} of {1}"), from: 0, to: 100 },
		], () => frappe.call({
			method: CTT_METHOD + "read_cp_upload",
			args: { class_name: this.cls.name, file_url, week_count: res.n || cint(this.d.get_value("cp_weeks")) },
		}));
		if (!m) return;
		this.upload = { ...m, file_url };
		this.render_weeks();
		frappe.show_alert({
			message: m.problems.length || m.missing.length
				? __("File read: {0} student(s) placed; please review the notes.", [Object.keys(m.assign).length])
				: __("File read: all {0} students placed in their weeks.", [Object.keys(m.assign).length]),
			indicator: m.problems.length || m.missing.length ? "orange" : "green",
		});
	}

	validate_cp() {
		if (!this.cp_on()) return true;
		this.render_weeks();
		if (!this.weeks.length) {
			frappe.msgprint(__("Fix the Class Participation weeks, or choose No."));
			return false;
		}
		if (this.is_upload()) {
			if (!this.upload) {
				frappe.msgprint(__("Upload the filled template to split the students, or choose another way to split them."));
				return false;
			}
			if ((this.unassigned || []).length) {
				frappe.msgprint({
					title: __("Week Split Incomplete"),
					message: __("{0} student(s) have no week in the uploaded file. Kindly give every student a Week No and upload the file again.", [this.unassigned.length]),
					indicator: "orange",
				});
				return false;
			}
		}
		return true;
	}

	/* ---------------- step 4: summary + create ---------------- */

	render_summary() {
		const { summary } = this.plan;
		const groups = this.cp_on() ? this.weeks.filter((w) => w.students.length).length : 0;
		const cp_html = this.cp_on()
			? `<div class="ctt-sub-title">${__("Class Participation")}</div>${ctt_weeks_table(this.weeks)}`
			: `<div class="ctt-muted ctt-sum-gap">${__("No Class Participation groups will be created.")}</div>`;

		this.d.fields_dict.summary_html.$wrapper.html(`
			${this.overview_html([[groups, __("CP groups")]])}
			<div class="ctt-banner ok" role="status">${__("{0} class(es) will be created, each with its Attendance Session.", [`<b>${summary.create}</b>`])}</div>
			${summary.warnings ? this.warnings_banner(summary) : ""}
			${cp_html}`);
	}

	/** The schedule's title, repeat, dates and faculty, with its session counts
	 * (and any `extra` [number, label] counts) on the right. */
	overview_html(extra = []) {
		const s = this.schedule_values();
		const { summary } = this.plan;
		const stat = (num, label, tone) => `<div class="ctt-ov-stat ${tone || ""}">
			<div class="ctt-ov-num">${num}</div><div class="ctt-ov-label">${label}</div></div>`;
		const range = summary.start_date === summary.end_date
			? ctt_date(summary.start_date)
			: `${ctt_date(summary.start_date)} – ${ctt_date(summary.end_date)}`;
		const faculty = s.faculty.map((f) => this.faculty_label(f)).join(", ");
		return `<div class="ctt-overview">
			<div class="ctt-ov-info">
				<div class="ctt-ov-title">${ctt_esc(s.title)}</div>
				<div class="ctt-muted">${s.repeat === "Never" ? __("One-time") : __(s.repeat)} · ${range} · ${ctt_esc(faculty || "–")}</div>
			</div>
			<div class="ctt-ov-stats">
				${stat(summary.create, __("To create"), "primary")}
				${stat(summary.warnings, __("Warnings"), summary.warnings ? "warning" : "")}
				${stat(summary.skipped, __("Skipped"))}
				${extra.map(([num, label]) => stat(num, label)).join("")}
			</div>
		</div>`;
	}

	warnings_banner(summary) {
		return `<div class="ctt-banner warn" role="status">${__("On {0} session(s) a faculty of this class has another session at the same time. They will still be created; kindly confirm their availability.", [summary.warnings])}</div>`;
	}

	faculty_label(instructor) {
		if (!instructor) return "";
		return frappe.utils.get_link_title?.("Faculty", instructor) || instructor;
	}

	async create() {
		const data = this.schedule_values();
		data.cp_weeks = this.cp_on()
			? this.weeks.map((w) => ({ start_date: w.start_date, end_date: w.end_date, students: w.students.map((st) => st.student) }))
			: [];
		// Server progress: the Class Participation groups (first 20% when there
		// are any), then each class of the series with its Attendance Session.
		const groups = data.cp_weeks.length > 0;
		const m = await this.run_busy(__("Creating the Time Table..."), [
			...(groups ? [{ label: "Creating Class Participation groups", text: __("Creating Class Participation groups..."),
				unit: __("Week {0} of {1}"), from: 0, to: 20 }] : []),
			{ label: "Scheduling", text: __("Creating classes and attendance sessions..."),
				unit: __("Class {0} of {1}"), from: groups ? 20 : 0, to: 100 },
		], () => frappe.call({ method: CTT_METHOD + "create_class_time_table", args: { data } }));
		if (!m) return;
		this.d.hide();
		frappe.show_alert({
			message: m.groups.length
				? __("Time Table {0} created with {1} class(es) and {2} Class Participation group(s).", [m.name, m.sessions, m.groups.length])
				: __("Time Table {0} created with {1} class(es).", [m.name, m.sessions]),
			indicator: "green",
		}, 10);
	}

	/** The wizard's requests run under slcm.dialog.run_busy (slcm_dialog.js);
	 * while one runs the dialog cannot be closed (see make_dialog). */
	async run_busy(message, phases, request) {
		this.is_busy = true;
		try {
			return await slcm.dialog.run_busy(this.d, message, request, { phases });
		} finally {
			this.is_busy = false;
		}
	}

	nudge_busy() {
		slcm.dialog.nudge_busy(this.d);
	}
};

/** Confirm over a dialog with buttons that say what happens (frappe.confirm
 * only has Yes / No). Back closes it and nothing changes. */
function ctt_confirm({ title, html, primary, danger = false }, on_confirm) {
	const d = new frappe.ui.Dialog({
		title,
		size: "large",
		fields: [{ fieldtype: "HTML", options: html }],
		primary_action_label: primary,
		primary_action: () => {
			d.hide();
			on_confirm();
		},
		secondary_action_label: __("Back"),
		secondary_action: () => d.hide(),
	});
	if (danger) ctt_make_danger(d.get_primary_btn());
	d.show();
	return d;
}

/** What Delete will do: each session and whether it goes or stays. */
function ctt_delete_confirm_html(check, future) {
	const rows = check.rows.map((r) => `<tr>
		<td class="ctt-nowrap">${ctt_esc(r.date_fmt)}</td>
		<td class="ctt-nowrap">${ctt_esc(r.time)}</td>
		<td>${ctt_esc(r.venue)}</td>
		<td><span class="ctt-badge ${r.status === "kept" ? "" : "bad"}">${r.status === "kept" ? __("Kept") : __("Delete")}</span></td>
		<td>${ctt_esc(r.note)}</td>
	</tr>`).join("");
	const head = future
		? __("<b>{0}</b> session(s) from this one will be deleted, with their attendance sessions and calendar events.", [check.delete])
			+ (check.keep ? " " + __("{0} session(s) with attendance taken are kept.", [check.keep]) : "")
		: __("This session will be deleted, with its attendance session and calendar event.");
	const left = check.remaining
		? __("{0} session(s) of the series remain.", [check.remaining])
		: __("No session of this series remains.");
	const warn = check.warnings.length
		? `<div class="ctt-banner warn">${check.warnings.map(ctt_esc).join("<br>")}</div>` : "";
	return `<div class="ctt-dialog">
		<div class="ctt-banner bad">${head} ${left}</div>${warn}
		<div class="ctt-table-wrap" style="max-height:300px"><table class="ctt-table">
			<thead><tr><th>${__("Date")}</th><th>${__("Time")}</th><th>${__("Venue")}</th><th>${__("Action")}</th><th>${__("Note")}</th></tr></thead>
			<tbody>${rows}</tbody>
		</table></div>
		<div class="ctt-muted" style="margin-top:8px">${__("This cannot be undone.")}</div>
	</div>`;
}

/* ======================= One session: delete, swap ======================= */

/** Delete this one session, after the same dry run and confirmation as the Edit
 * dialog's Delete. on_done runs once it is gone. */
slcm.class_time_table.delete_session = (time_table, on_done) => {
	ctt_inject_css();
	const args = { time_table, scope: "this" };
	frappe.call({ method: CTT_METHOD + "check_class_time_table_delete", args, freeze: true,
		freeze_message: __("Checking the session...") }).then(({ message: check }) => {
		if (!check) return;
		if (check.errors.length) {
			frappe.msgprint({ title: __("Cannot Delete"), message: check.errors.join("<br>"), indicator: "orange" });
			return;
		}
		ctt_confirm({
			title: __("Delete Session"),
			html: ctt_delete_confirm_html(check, false),
			primary: __("Delete Session"),
			danger: true,
		}, () => {
			frappe.call({ method: CTT_METHOD + "delete_class_time_table", args, freeze: true,
				freeze_message: __("Deleting the session...") }).then(({ message: m }) => {
				if (!m) return;
				frappe.show_alert({ message: __("{0} session(s) deleted.", [m.delete]), indicator: "green" }, 6);
				on_done && on_done();
			});
		});
	});
};

/** Swap this session's date, time and venue with another course's session of
 * the same students (same day or later). info: name, title, date_fmt,
 * from_time, to_time, venue. host: a dialog to show the loading card in
 * (else the screen is frozen). on_done runs once swapped. */
slcm.class_time_table.swap_session = (info, on_done, host = null) => {
	ctt_inject_css();
	const load = () => frappe.call({ method: CTT_METHOD + "get_swap_candidates", args: { time_table: info.name }, freeze: !host });
	const loaded = host
		? slcm.dialog.run_busy(host, __("Finding sessions to swap with..."), load, { note: false })
		: load().then((r) => r.message);
	// null: the request failed (an empty list still opens the picker)
	loaded.then((rows) => rows && ctt_swap_picker(info, rows, on_done));
};

function ctt_swap_picker(info, rows, on_done) {
	let picked = null;
	let search = "";
	const d = new frappe.ui.Dialog({
		title: __("Swap Session"),
		size: "extra-large",
		fields: [{ fieldtype: "HTML", fieldname: "body" }],
		primary_action_label: __("Next"),
		primary_action: () => {
			if (!picked) {
				frappe.msgprint(__("Select the session to swap with."));
				return;
			}
			ctt_confirm_swap(info, picked, d, on_done);
		},
	});
	d.$wrapper.addClass("ctt-dialog");
	const $b = d.fields_dict.body.$wrapper;
	$b.html(`
		<div class="ctt-banner ok">${__("This session")}: <b>${ctt_esc(info.title)}</b> · ${ctt_esc(info.date_fmt)},
			${ctt_time(info.from_time)} – ${ctt_time(info.to_time)}${info.venue ? `, ${ctt_esc(info.venue)}` : ""}</div>
		<div class="ctt-muted" style="margin-bottom:8px">${__("Pick another course's session for the same students, on the same day or later. The two sessions exchange their date, time and venue; each keeps its own faculty.")}</div>
		<div style="display:flex;gap:10px;align-items:center;margin-bottom:8px">
			<input type="text" class="form-control ctt-swap-search" style="max-width:280px" placeholder="${__("Search course, faculty, venue or date")}">
			<span class="ctt-muted ctt-swap-count"></span>
		</div>
		<div class="ctt-table-wrap" style="max-height:50vh"><table class="ctt-table">
			<thead><tr><th></th><th>${__("Date")}</th><th>${__("Time")}</th><th>${__("Course")}</th><th>${__("Faculty")}</th><th>${__("Venue")}</th></tr></thead>
			<tbody class="ctt-swap-body"></tbody>
		</table></div>`);
	const render = () => {
		const q = search.trim().toLowerCase();
		const list = rows.filter((r) => !q || [r.title, r.faculty, r.venue, r.date_fmt, r.class_name]
			.some((x) => (x || "").toLowerCase().includes(q)));
		$b.find(".ctt-swap-count").text(__("{0} of {1} session(s)", [list.length, rows.length]));
		$b.find(".ctt-swap-body").html(list.length ? list.map((r) => `<tr class="ctt-swap-row" data-name="${ctt_esc(r.name)}" style="cursor:pointer">
			<td><input type="radio" name="ctt-swap-pick" ${picked && picked.name === r.name ? "checked" : ""}></td>
			<td class="ctt-nowrap">${ctt_esc(r.date_fmt)}</td>
			<td class="ctt-nowrap">${ctt_time(r.from_time)} – ${ctt_time(r.to_time)}</td>
			<td>${ctt_esc(r.title)}<div class="ctt-muted">${ctt_esc(r.class_name)}</div></td>
			<td>${ctt_esc(r.faculty)}</td>
			<td>${ctt_esc(r.venue)}</td>
		</tr>`).join("") : `<tr><td colspan="6" class="ctt-empty">${rows.length
			? __("No session matches the search.")
			: __("No other course of these students has an upcoming session to swap with.")}</td></tr>`);
	};
	$b.on("input", ".ctt-swap-search", (e) => {
		search = e.target.value;
		render();
	});
	$b.on("click", ".ctt-swap-row", (e) => {
		picked = rows.find((r) => r.name === $(e.currentTarget).attr("data-name"));
		render();
	});
	render();
	d.show();
}

function ctt_confirm_swap(info, picked, picker, on_done) {
	slcm.dialog.run_busy(picker, __("Checking venue, faculty and holidays..."), () => frappe.call({
		method: CTT_METHOD + "check_swap",
		args: { time_table: info.name, other: picked.name },
	}), { note: false }).then((m) => {
		if (!m) return;
		if (m.errors.length) {
			frappe.msgprint({ title: __("Cannot Swap"), message: m.errors.map(ctt_esc).join("<br>"), indicator: "red" });
			return;
		}
		const rows = m.moves.map((mv) => `<tr>
			<td><b>${ctt_esc(mv.title)}</b><div class="ctt-muted">${ctt_esc(mv.class_name)}</div></td>
			<td>${ctt_esc(mv.before)}</td>
			<td><b>${ctt_esc(mv.after)}</b></td>
		</tr>`).join("");
		const warn = m.warnings.length
			? `<div class="ctt-banner warn">${m.warnings.map(ctt_esc).join("<br>")}<br>${__("The session is still swapped; kindly confirm the faculty's availability.")}</div>` : "";
		frappe.confirm(`<div class="ctt-dialog">
			${warn}
			<div class="ctt-table-wrap"><table class="ctt-table">
				<thead><tr><th>${__("Session")}</th><th>${__("Now")}</th><th>${__("After Swap")}</th></tr></thead>
				<tbody>${rows}</tbody>
			</table></div>
			<div class="ctt-muted" style="margin-top:8px">${__("Swap these two sessions? Their attendance sessions move with them, and the change is logged on both classes.")}</div>
		</div>`, () => {
			slcm.dialog.run_busy(picker, __("Swapping the sessions..."), () => frappe.call({
				method: CTT_METHOD + "swap_class_sessions",
				args: { time_table: info.name, other: picked.name },
			})).then((done) => {
				if (!done) return;
				picker.hide();
				frappe.show_alert({ message: __("Sessions swapped."), indicator: "green" }, 6);
				on_done && on_done();
			});
		});
	});
}

/* ======================= View Time Table (calendar) ======================= */

slcm.class_time_table.CalendarView = class CalendarView {
	constructor(frm, info) {
		this.frm = frm;
		this.info = info;
		this.cls = info.class;

		const legend = Object.values(CTT_STATES)
			.map((s) => `<span class="ctt-legend-item"><span class="ctt-dot" style="background:${s.color}"></span>${s.label}</span>`)
			.join("");
		this.d = new frappe.ui.Dialog({
			title: __("Time Table: {0}", [ctt_class_label(this.cls)]),
			size: "extra-large",
			fields: [{
				fieldtype: "HTML", fieldname: "calendar_html",
				options: `<div class="ctt-cal-view">
						<div class="ctt-legend">${legend}<span class="ctt-muted">${__("Left edge: attendance state; fill: the Time Table Color. Click a class to see its attendance and class participation, or edit it.")}</span>
							<span class="ctt-cal-loading" role="status"><span class="slcm-spinner" aria-hidden="true"></span>${__("Loading classes...")}</span>
							<button class="btn btn-default btn-xs ctt-swipe-range" style="margin-left:auto">${__("RFID Swipe Report")}</button></div>
						<div class="ctt-calendar"></div>
					</div>
					<div class="ctt-session-view" style="display:none"></div>`,
			}],
		});
		this.d.$wrapper.addClass("ctt-dialog");
		// Swipe Report for the dates in view (the month shown, by default)
		this.d.$wrapper.find(".ctt-swipe-range").on("click", () => {
			const view = this.calendar && this.calendar.view;
			const last = view ? new Date(view.currentEnd.getTime() - 86400000) : null;
			ctt_swipe_report(this.cls.name, {
				from_date: view ? frappe.datetime.obj_to_str(view.currentStart) : frappe.datetime.month_start(),
				to_date: last ? frappe.datetime.obj_to_str(last) : frappe.datetime.month_end(),
			});
		});
		$(`<div class="ctt-context"></div>`)
			.html(ctt_context_chips(this.cls, info))
			.insertAfter(this.d.$wrapper.find(".modal-header"));
		// Esc on a session goes back to the calendar; on the calendar it closes
		slcm.dialog.back_on_escape(this.d, () => {
			if (!this.d.$wrapper.find(".ctt-session-view").is(":visible")) return false;
			this.show_calendar();
			return true;
		});
		this.d.show();
		frappe.require("calendar.bundle.js", () => this.render());
	}

	render() {
		const el = this.d.$wrapper.find(".ctt-calendar")[0];
		this.calendar = new frappe.FullCalendar(el, {
			plugins: frappe.FullCalendar.Plugins,
			initialView: "dayGridMonth",
			initialDate: this.info.next_date || this.info.last_date || undefined,
			headerToolbar: { left: "prev,next today", center: "title", right: "dayGridMonth,timeGridWeek,listMonth" },
			buttonText: { today: __("Today"), month: __("Month"), week: __("Week"), list: __("List") },
			height: 620,
			firstDay: frappe.datetime.get_first_day_of_the_week_index(),
			eventTimeFormat: { hour: "numeric", minute: "2-digit", hour12: true },
			eventDisplay: "block",
			slotMinTime: "07:00:00",
			slotMaxTime: "21:00:00",
			loading: (is_loading) => this.d.$wrapper.find(".ctt-cal-loading").toggleClass("active", is_loading),
			events: (range, success, failure) => {
				frappe.call({
					method: CTT_METHOD + "get_class_schedule_events",
					args: { class_name: this.cls.name, start: range.startStr.slice(0, 10), end: range.endStr.slice(0, 10) },
				}).then((r) => {
					success((r.message || []).map((e) => {
						// The Time Table Color fills the class; its attendance state is the left edge
						const state = (CTT_STATES[e.extendedProps.state] || CTT_STATES.upcoming).color;
						const fill = e.extendedProps.color || state;
						return Object.assign(e, {
							backgroundColor: fill, borderColor: state, textColor: ctt_text_color(fill), classNames: ["ctt-ev"],
						});
					}));
				}, failure);
			},
			eventDidMount: (arg) => {
				const p = arg.event.extendedProps;
				const att = p.state === "marked" ? ` · ${__("Present")} ${p.present}/${p.total}` : "";
				const status = p.session_status ? ` · ${__(p.session_status)}` : "";
				arg.el.title = `${arg.event.title}${p.venue ? ` · ${p.venue}` : ""}${status} · ${(CTT_STATES[p.state] || {}).label || ""}${att}`;
			},
			eventClick: (arg) => {
				arg.jsEvent.preventDefault();
				this.show_session(arg.event.id);
			},
		});
		this.calendar.render();
		// The modal finishes its open animation after render - size to the final width
		setTimeout(() => this.calendar.updateSize(), 300);
	}

	/* ---- one session: Attendance | Class Participation, in place of the calendar ---- */

	show_session(time_table) {
		slcm.dialog.run_busy(this.d, __("Loading the session..."),
			() => frappe.call({ method: CTT_METHOD + "get_session_details", args: { time_table } }),
			{ note: false },
		).then((data) => {
			if (!data) return;
			const { info, attendance: att } = data;
			const present = att.counts.Present || 0;
			const $view = this.d.$wrapper.find(".ctt-session-view");
			// Edit / Cancel / Swap only for an active session whose attendance is not marked
			const can_change = frappe.model.can_write("Time Table") && !info.is_cancelled;
			const open = can_change && !att.marked;

			$view.html(`
				<div class="ctt-session-bar">
					<button class="btn btn-default btn-sm ctt-back">&larr; ${__("Back to calendar")}</button>
					<div class="ctt-session-actions">
						${can_change ? `<button class="btn btn-default btn-sm ctt-edit">${__("Edit")}</button>` : ""}
						${open && !info.is_past ? `<button class="btn btn-default btn-sm ctt-swap">${__("Swap Session")}</button>` : ""}
						${open ? `<button class="btn btn-default btn-sm ctt-cancel-session">${__("Cancel Session")}</button>` : ""}
						<button class="btn btn-default btn-sm ctt-open-tt">${__("Open Time Table")}</button>
						<button class="btn btn-default btn-sm ctt-swipes">${__("RFID Swipe Report")}</button>
						${info.is_cancelled ? "" : `<button class="btn btn-primary btn-sm ctt-mark">${__("Mark Attendance")}</button>`}
					</div>
				</div>
				${info.is_cancelled ? `<div class="ctt-banner bad"><b>${__("This session is cancelled.")}</b>
					${info.cancellation_reason ? `${__("Reason")}: ${ctt_esc(info.cancellation_reason)}. ` : ""}${__("Its venue and faculty slot is free for other classes.")}</div>` : ""}
				<div class="ctt-session-title">${ctt_esc(info.title || info.name)}${ctt_status_badge(info.session_status)}</div>
				<div class="ctt-session-head">
					${[
						[__("Date"), info.date_fmt],
						[__("Time"), `${ctt_time(info.from_time)} – ${ctt_time(info.to_time)}`],
						[__("Venue"), info.venue],
						[__("Faculty"), info.faculty],
					].map(([label, value]) => `<div class="ctt-session-item">
						<div class="ctt-session-label">${label}</div>
						<div class="ctt-session-value">${value ? ctt_esc(value) : `<span class="ctt-muted">${__("Not set")}</span>`}</div>
					</div>`).join("")}
				</div>
				<div class="ctt-tabs">
					<button class="ctt-tab active" data-tab="att">${__("Attendance")}
						<span class="ctt-tab-count">${att.marked ? `${present}/${att.students.length}` : __("Not marked")}</span></button>
					<button class="ctt-tab" data-tab="cp">${__("Class Participation")}</button>
				</div>
				<div class="ctt-pane" data-pane="att">${ctt_attendance_html(att)}</div>
				<div class="ctt-pane" data-pane="cp" style="display:none">${ctt_participation_html(data.participation)}</div>`);

			$view.find(".ctt-tab").on("click", function () {
				const tab = $(this).data("tab");
				$view.find(".ctt-tab").removeClass("active");
				$(this).addClass("active");
				$view.find(".ctt-pane").each(function () {
					$(this).toggle($(this).data("pane") === tab);
				});
			});
			$view.find(".ctt-back").on("click", () => this.show_calendar());
			$view.find(".ctt-edit").on("click", () => {
				slcm.class_time_table.open_edit(this.frm, this.info, info.name, () => {
					// The session may have moved or gone: back to the refreshed calendar
					this.show_calendar();
				}, this.d);
			});
			$view.find(".ctt-cancel-session").on("click", () => this.cancel_session(info));
			$view.find(".ctt-swap").on("click", () => this.swap_session(info));
			$view.find(".ctt-swipes").on("click", () => ctt_swipe_report(this.cls.name, {
				time_table: info.name,
				label: `${info.title || info.name}, ${info.date_fmt}, ${ctt_time(info.from_time)} – ${ctt_time(info.to_time)}`,
			}));
			$view.find(".ctt-open-tt").on("click", () => {
				this.d.hide();
				frappe.set_route("Form", "Time Table", info.name);
			});
			$view.find(".ctt-mark").on("click", () => {
				// The Time Table entry's Class gives the roster in the tool
				frappe.route_options = { based_on: "Time Table", class_schedule: info.name, date: info.date };
				this.d.hide();
				frappe.set_route("Form", "Student Attendance Tool");
			});

			this.d.$wrapper.find(".ctt-cal-view").hide();
			$view.show();
			this.d.$wrapper.find(".modal-body").scrollTop(0);
		});
	}

	/** Cancel this one session, then show it again (now Cancelled). */
	cancel_session(info) {
		slcm.class_time_table.cancel_session(info, () => this.show_session(info.name));
	}

	/** Swap this session's date, time and venue with another course's session
	 * of the same students (same day or later). */
	swap_session(info) {
		slcm.class_time_table.swap_session(info, () => this.show_calendar(), this.d);
	}

	show_calendar() {
		this.d.$wrapper.find(".ctt-session-view").hide().empty();
		this.d.$wrapper.find(".ctt-cal-view").show();
		this.calendar.updateSize();
		this.calendar.refetchEvents();
	}
};

const CTT_ATT_BADGE = { Present: "ok", Absent: "bad", Late: "warn", Excused: "warn", OD: "warn", "Not Marked": "" };

function ctt_attendance_html(att) {
	let banner = "";
	if (att.session_status === "Cancelled") {
		banner = `<div class="ctt-banner bad">${__("This class was cancelled.")}</div>`;
	} else if (!att.session) {
		banner = `<div class="ctt-banner warn">${__("No Attendance Session exists for this class.")}</div>`;
	} else if (!att.marked) {
		banner = `<div class="ctt-banner warn">${__("Attendance has not been marked yet.")}</div>`;
	}
	if (!att.students.length) {
		return `${banner}<div class="ctt-empty">${__("The class has no students.")}</div>`;
	}
	const counts = ["Present", "Absent", "Late", "Excused", "OD", "Not Marked"]
		.filter((s) => att.counts[s])
		.map((s) => `<span class="ctt-badge ${CTT_ATT_BADGE[s]}">${__(s)}: ${att.counts[s]}</span>`)
		.join(" ");
	const rows = att.students.map((s, i) => `<tr>
		<td class="ctt-muted">${i + 1}</td>
		<td class="ctt-id">${ctt_esc(s.student_id)}</td>
		<td>${ctt_esc(s.student_name || s.student)}</td>
		<td><span class="ctt-badge ${CTT_ATT_BADGE[s.status] || ""}">${__(s.status)}</span></td>
	</tr>`).join("");
	return `${banner}<div class="ctt-counts">${counts}</div>
		<div class="ctt-table-wrap"><table class="ctt-table">
			<thead><tr><th>#</th><th>${__("Student ID")}</th><th>${__("Name")}</th><th>${__("Status")}</th></tr></thead>
			<tbody>${rows}</tbody>
		</table></div>`;
}

function ctt_participation_html(cp) {
	if (!cp.available) {
		return `<div class="ctt-empty">${ctt_esc(cp.reason || __("No class participation for this class."))}</div>`;
	}
	const participated = cp.students.filter((s) => s.participated).length;
	const range = cp.start_date_fmt ? `${ctt_esc(cp.start_date_fmt)} – ${ctt_esc(cp.end_date_fmt)}` : "";
	const rows = cp.students.map((s, i) => `<tr>
		<td class="ctt-muted">${i + 1}</td>
		<td class="ctt-id">${ctt_esc(s.reg_id)}</td>
		<td>${ctt_esc(s.student_name)}</td>
		<td><span class="ctt-badge ${CTT_ATT_BADGE[s.attendance] || ""}">${__(s.attendance)}</span></td>
		<td>${s.participated ? `<span class="ctt-badge ok">&#10003; ${__("Yes")}</span>` : `<span class="ctt-muted">–</span>`}</td>
		<td>${s.participated ? (s.grade ? `${s.grade} / ${cp.max_grade}` : `<span class="ctt-muted">${__("Not graded")}</span>`) : ""}</td>
	</tr>`).join("");
	return `
		<div class="ctt-cp-head">
			<div><b>${ctt_esc(cp.week_name)}</b> <span class="ctt-muted">${range}</span></div>
			<div class="ctt-muted">${__("{0} of {1} class(es) this week", [ctt_esc(cp.slot_label), cp.classes_in_week])} · ${ctt_esc(cp.group)}</div>
		</div>
		${cp.recorded
			? `<div class="ctt-counts"><span class="ctt-badge ok">${__("Participated")}: ${participated}</span>
				<span class="ctt-badge">${__("Group")}: ${cp.students.length}</span></div>`
			: `<div class="ctt-banner warn">${__("Participation has not been recorded for this hour yet.")}</div>`}
		<div class="ctt-table-wrap"><table class="ctt-table">
			<thead><tr><th>#</th><th>${__("Student ID")}</th><th>${__("Name")}</th><th>${__("Attendance")}</th><th>${__("Participated")}</th><th>${__("Mark")}</th></tr></thead>
			<tbody>${rows}</tbody>
		</table></div>`;
}

function ctt_context_chips(cls, info) {
	const chip = (label, value) => value
		? `<span class="ctt-ctx-chip"><span class="ctt-ctx-label">${label}:</span> ${ctt_esc(value)}</span>`
		: "";
	return [
		chip(__("Class"), cls.name),
		chip(__("Course"), cls.course_name),
		cls.section ? chip(__("Section"), cls.section) : chip(__("Group"), cls.group_name),
		chip(__("Programme"), cls.programme),
		chip(__("Term"), info.term_name),
		chip(__("Students"), info.students.length),
	].join("");
}

function ctt_inject_css() {
	if (document.getElementById("class-time-table-css")) return;
	const style = document.createElement("style");
	style.id = "class-time-table-css";
	style.textContent = `
		.ctt-dialog .ctt-context {
			display: flex; flex-wrap: wrap; gap: 6px; padding: 8px 20px;
			border-bottom: 1px solid var(--border-color); background: var(--subtle-fg, var(--control-bg));
		}
		.ctt-dialog .ctt-ctx-chip {
			padding: 2px 10px; border-radius: 20px; font-size: 12px; background: var(--card-bg, #fff);
			border: 1px solid var(--border-color); max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
		}
		.ctt-dialog .ctt-ctx-label { font-weight: 500; color: var(--text-muted); }
		.ctt-dialog .ctt-steps {
			display: flex; align-items: center; padding: 4px 0 16px; margin-bottom: 4px;
			border-bottom: 1px solid var(--border-color); overflow-x: auto;
		}
		.ctt-dialog .ctt-step { display: flex; align-items: center; gap: 8px; white-space: nowrap; color: var(--text-muted); }
		.ctt-dialog .ctt-step-no {
			width: 26px; height: 26px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center;
			font-size: 12px; font-weight: 700; border: 1px solid var(--border-color); background: var(--control-bg);
		}
		.ctt-dialog .ctt-step-label { font-size: 13px; font-weight: 600; }
		.ctt-dialog .ctt-step.active { color: var(--text-color); }
		.ctt-dialog .ctt-step.active .ctt-step-no { background: var(--primary); border-color: var(--primary); color: #fff; }
		.ctt-dialog .ctt-step.done .ctt-step-no { background: var(--green-500, #22c55e); border-color: transparent; color: #fff; }
		.ctt-dialog .ctt-step-line { flex: 1 1 24px; min-width: 24px; height: 1px; background: var(--border-color); margin: 0 10px; }
		.ctt-dialog .ctt-help { color: var(--text-muted); font-size: 12.5px; line-height: 1.6; padding-top: 4px; }
		.ctt-dialog .ctt-muted { color: var(--text-muted); font-size: 12px; }
		.ctt-dialog .ctt-bad-text { color: var(--red-600, #b02a37); font-size: 12px; font-weight: 600; margin-left: 6px; }
		.ctt-dialog .ctt-nowrap { white-space: nowrap; }
		.ctt-dialog .ctt-table-wrap { max-height: 46vh; overflow: auto; border: 1px solid var(--border-color); border-radius: 8px; }
		.ctt-dialog .ctt-table { width: 100%; border-collapse: collapse; font-size: 13px; }
		.ctt-dialog .ctt-table th {
			position: sticky; top: 0; z-index: 1; background: var(--subtle-fg, var(--control-bg));
			font-size: 11.5px; font-weight: 600; text-transform: uppercase; color: var(--text-muted);
		}
		.ctt-dialog .ctt-table th, .ctt-dialog .ctt-table td {
			padding: 7px 12px; border-bottom: 1px solid var(--border-color); text-align: left; vertical-align: top;
		}
		.ctt-dialog .ctt-table tbody tr:last-child td { border-bottom: none; }
		.ctt-dialog .ctt-row-bad td { background: var(--red-highlight-color, #fef2f2); }
		.ctt-dialog .ctt-names { display: flex; flex-wrap: wrap; gap: 4px; max-height: 96px; overflow: auto; }
		.ctt-dialog .ctt-pill {
			padding: 1px 8px; border-radius: 20px; font-size: 11.5px;
			background: var(--control-bg); border: 1px solid var(--border-color); white-space: nowrap;
		}
		.ctt-dialog .ctt-id { font-family: var(--font-family-monospace, monospace); font-weight: 600; white-space: nowrap; }
		.ctt-dialog .ctt-badge {
			display: inline-block; padding: 2px 9px; border-radius: 20px; font-size: 11.5px; font-weight: 600;
			background: var(--control-bg); color: var(--text-muted); white-space: nowrap;
		}
		.ctt-dialog .ctt-badge.ok { background: var(--green-highlight-color, #e6f4ea); color: var(--green-700, #166534); }
		.ctt-dialog .ctt-badge.warn { background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e); }
		.ctt-dialog .ctt-badge.bad { background: var(--red-highlight-color, #fdecea); color: var(--red-600, #b02a37); }
		.ctt-dialog .ctt-banner { padding: 10px 14px; border-radius: 8px; margin-bottom: 10px; font-size: 13px; }
		.ctt-dialog .ctt-banner.ok { background: var(--green-highlight-color, #e6f4ea); color: var(--green-700, #166534); }
		.ctt-dialog .ctt-banner.warn { background: var(--yellow-highlight-color, #fef3c7); color: var(--yellow-800, #92400e); }
		.ctt-dialog .ctt-banner.bad { background: var(--red-highlight-color, #fdecea); color: var(--red-600, #b02a37); }
		.ctt-dialog .ctt-empty {
			padding: 28px 16px; text-align: center; color: var(--text-muted);
			border: 1px dashed var(--border-color); border-radius: 8px;
		}
		/* Summary: flat overview with inline stats, then the week calendar */
		.ctt-dialog .ctt-overview { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding-bottom: 14px; margin-bottom: 14px; border-bottom: 1px solid var(--border-color); }
		.ctt-dialog .ctt-ov-info { min-width: 0; }
		.ctt-dialog .ctt-ov-title { font-size: 14px; font-weight: 600; color: var(--text-color); }
		.ctt-dialog .ctt-ov-stats { display: flex; gap: 24px; }
		.ctt-dialog .ctt-ov-stat { text-align: right; }
		.ctt-dialog .ctt-ov-num { font-size: 22px; font-weight: 700; line-height: 1.1; color: var(--text-color); font-variant-numeric: tabular-nums; }
		.ctt-dialog .ctt-ov-label { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
		.ctt-dialog .ctt-ov-stat.primary .ctt-ov-num { color: #7a1030; }
		.ctt-dialog .ctt-ov-stat.warning .ctt-ov-num { color: #d97706; }
		[data-theme="dark"] .ctt-dialog .ctt-ov-stat.primary .ctt-ov-num { color: #f2a7bc; }
		.ctt-dialog .ctt-week-card { border: 1px solid var(--border-color); border-radius: 10px; margin: 12px 0 4px; overflow: hidden; }
		.ctt-dialog .ctt-week-head { padding: 12px 16px 0; }
		.ctt-dialog .ctt-sum-gap { margin-top: 14px; }
		@media (max-width: 640px) { .ctt-dialog .ctt-ov-stat { text-align: left; } }
		.ctt-dialog .ctt-sum-table { max-width: 560px; margin-bottom: 12px; border: 1px solid var(--border-color); }
		.ctt-dialog .ctt-sub-title { font-size: 12px; font-weight: 600; text-transform: uppercase; color: var(--text-muted); margin: 14px 0 6px; }
		.ctt-dialog .ctt-legend { display: flex; flex-wrap: wrap; align-items: center; gap: 14px; margin-bottom: 10px; font-size: 12px; }
		.ctt-dialog .ctt-legend-item { display: inline-flex; align-items: center; gap: 6px; }
		.ctt-dialog .ctt-dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
		.ctt-dialog .ctt-calendar .fc-event { cursor: pointer; }
		.ctt-dialog .ctt-calendar .fc-event.ctt-ev { border-width: 0 0 0 5px; border-style: solid; }
		.ctt-dialog .ctt-calendar .fc .fc-toolbar-title { font-size: 16px; font-weight: 600; }
		.ctt-dialog .ctt-calendar .fc .fc-button-primary {
			background: var(--control-bg); color: var(--text-color); border-color: var(--border-color); box-shadow: none;
			font-size: 12.5px; text-transform: none;
		}
		.ctt-dialog .ctt-calendar .fc .fc-button-primary:not(:disabled).fc-button-active,
		.ctt-dialog .ctt-calendar .fc .fc-button-primary:not(:disabled):active {
			background: var(--primary); border-color: var(--primary); color: #fff;
		}
		.ctt-dialog .ctt-session-bar {
			display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
			padding-bottom: 12px; margin-bottom: 12px; border-bottom: 1px solid var(--border-color);
		}
		.ctt-dialog .ctt-session-actions { display: flex; flex-wrap: wrap; gap: 8px; }
		/* Dark action buttons, readable on the light and the dark desk theme */
		.ctt-dialog .ctt-session-bar .btn {
			background: #1f2937; border: 1px solid #1f2937; color: #fff; box-shadow: none; font-weight: 500;
		}
		.ctt-dialog .ctt-session-bar .btn:hover,
		.ctt-dialog .ctt-session-bar .btn:focus { background: #374151; border-color: #374151; color: #fff; }
		.ctt-dialog .ctt-session-bar .btn.ctt-mark { background: #000; border-color: #000; }
		.ctt-dialog .ctt-session-bar .btn.ctt-mark:hover { background: #111827; border-color: #4b5563; }
		.ctt-dialog .ctt-session-bar .btn.ctt-cancel-session { background: #991b1b; border-color: #991b1b; }
		.ctt-dialog .ctt-session-bar .btn.ctt-cancel-session:hover { background: #b91c1c; border-color: #b91c1c; }
		.ctt-dialog .ctt-session-bar .btn.ctt-back { background: transparent; border-color: #4b5563; color: var(--text-color); }
		.ctt-dialog .ctt-session-bar .btn.ctt-back:hover { background: #1f2937; border-color: #1f2937; color: #fff; }
		.ctt-dialog .ctt-session-title { font-size: 16px; font-weight: 600; margin-bottom: 4px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
		.ctt-dialog .ctt-status { font-size: 11.5px; font-weight: 600; padding: 2px 10px; border-radius: 999px; color: #fff; }
		.ctt-dialog .ctt-session-head {
			display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; margin: 8px 0 14px;
		}
		.ctt-dialog .ctt-session-item { border: 1px solid var(--border-color); border-radius: 8px; padding: 8px 12px; min-width: 0; }
		.ctt-dialog .ctt-session-label { font-size: 11px; font-weight: 600; text-transform: uppercase; color: var(--text-muted); }
		.ctt-dialog .ctt-session-value { font-size: 13.5px; font-weight: 600; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		.ctt-dialog .modal-content { position: relative; }
		/* Edit dialog, Apply Changes To: two options side by side */
		.ctt-dialog .ctt-scope {
			display: grid; grid-template-columns: 1fr 1fr; gap: 4px; padding: 3px;
			border-radius: var(--border-radius-md, 8px); background: var(--control-bg);
		}
		.ctt-dialog .ctt-scope-opt {
			position: relative; display: flex; align-items: center; justify-content: center; gap: 6px;
			min-height: 30px; margin: 0; padding: 4px 10px; border-radius: 6px; cursor: pointer;
			font-size: 13px; font-weight: 500; line-height: 1.3; text-align: center; color: var(--text-muted);
		}
		.ctt-dialog .ctt-scope-opt:hover { color: var(--text-color); }
		.ctt-dialog .ctt-scope-opt input { position: absolute; opacity: 0; pointer-events: none; }
		.ctt-dialog .ctt-scope-opt.active {
			background: var(--card-bg, #fff); color: var(--text-color); font-weight: 600;
			box-shadow: var(--shadow-sm, 0 1px 2px rgba(0, 0, 0, 0.08));
		}
		.ctt-dialog .ctt-scope-opt:has(input:focus-visible) { outline: 2px solid var(--primary); outline-offset: 1px; }
		.ctt-dialog .ctt-scope-count {
			min-width: 20px; padding: 0 6px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
			background: var(--control-bg); font-variant-numeric: tabular-nums;
		}
		.ctt-dialog .ctt-scope-opt.active .ctt-scope-count { background: var(--primary); color: #fff; }
		/* Edit dialog footer: Cancel Session and Delete, left of Save */
		.ctt-dialog .ctt-edit-actions { display: flex; align-items: center; gap: 8px; }
		/* Calendar fetching a month: a quiet note, not a blocking card (spinner: slcm_dialog.js) */
		.ctt-cal-loading { display: none; align-items: center; gap: 8px; font-size: 13px; color: var(--text-muted); }
		.ctt-cal-loading.active { display: inline-flex; }
		.ctt-cal-loading .slcm-spinner { width: 14px; height: 14px; margin-top: 0; }
		.ctt-dialog .ctt-weeks-wrap { max-height: 340px; }
		/* Fixed height whatever the number of holidays; rows scroll under the sticky header */
		.ctt-dialog .ctt-holidays-wrap { height: 172px; max-height: none; overflow-y: auto; }
		.ctt-dialog .ctt-time-pick { display: flex; align-items: center; gap: 8px; }
		.ctt-dialog .ctt-time-pick select { flex: 1 1 0; min-width: 0; }
		.ctt-dialog .ctt-tp-sep { font-weight: 600; color: var(--text-muted); }
		.ctt-dialog .ctt-weeks-table td { vertical-align: middle; }
		.ctt-dialog .ctt-weeks-table th:nth-child(1) { width: 11%; }
		.ctt-dialog .ctt-weeks-table th:nth-child(2) { width: 24%; }
		.ctt-dialog .ctt-weeks-table th:nth-child(3) { width: 13%; }
		.ctt-dialog .ctt-weeks-table th:nth-child(4) { width: 11%; }
		.ctt-dialog .ctt-weeks-table .ctt-names { max-height: 60px; }
		.ctt-dialog .ctt-list { margin: 4px 0 8px; padding-left: 18px; font-size: 12.5px; }
		.ctt-dialog .ctt-tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--border-color); margin-bottom: 12px; }
		.ctt-dialog .ctt-tab {
			background: none; border: none; border-bottom: 2px solid transparent; padding: 8px 12px; margin-bottom: -1px;
			font-size: 13px; font-weight: 600; color: var(--text-muted);
		}
		.ctt-dialog .ctt-tab.active { color: var(--text-color); border-bottom-color: var(--primary); }
		.ctt-dialog .ctt-tab-count { margin-left: 6px; padding: 1px 8px; border-radius: 20px; background: var(--control-bg); font-size: 11px; }
		.ctt-dialog .ctt-counts { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
		.ctt-dialog .ctt-cp-head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px; margin-bottom: 10px; font-size: 13px; }
	`;
	document.head.appendChild(style);
}
