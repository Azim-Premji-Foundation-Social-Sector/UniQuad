// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/* --------------------------------------------------------------------
   Week calendar for the Create Time Table preview (Classes form; the
   frappe-ui dialogs have their own). Read-only: it lays the
   planned sessions on a Mon–Sat (Sun when used) grid, one week at a time,
   with prev / next through the date range.
-------------------------------------------------------------------- */
frappe.provide("slcm.timetable");

const BWP_HOUR_PX = 52;
const BWP_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const BWP_STATUS_LABEL = { ok: __("To create"), warning: __("Warning"), skipped: __("Skipped") };

slcm.timetable.WeekPreview = class WeekPreview {
	constructor({ $wrapper, sessions, start_date, end_date }) {
		this.$wrapper = $wrapper;
		this.sessions = sessions || [];
		this.start_date = start_date;
		this.end_date = end_date;
		this.weeks = this.week_starts(start_date, end_date);
		this.index = this.first_busy_week();
		this.days = this.visible_days();
		this.hours = this.hour_range();

		bwp_add_style();
		this.$wrapper.on("click", ".bwp-nav", (e) => this.go(cint($(e.currentTarget).attr("data-step"))));
		this.render();
	}

	go(step) {
		const next = this.index + step;
		if (next < 0 || next >= this.weeks.length) return;
		this.index = next;
		this.render();
	}

	render() {
		const week = this.weeks[this.index];
		const dates = this.days.map((day) => moment(week).add(BWP_DAYS.indexOf(day), "days").format("YYYY-MM-DD"));
		const sessions = this.sessions.filter((s) => dates.includes(s.date));

		this.$wrapper.html(`
			${this.toolbar_html(dates)}
			<div class="bwp-scroll">
				<div class="bwp-grid" style="--bwp-cols:${this.days.length}">
					<div class="bwp-corner"></div>
					${dates.map((date) => this.day_head_html(date)).join("")}
					<div class="bwp-times">${this.time_labels_html()}</div>
					${dates.map((date) => this.day_col_html(date, sessions)).join("")}
					${sessions.length ? "" : `<div class="bwp-empty">${__("No sessions this week")}</div>`}
				</div>
			</div>
		`);
	}

	/* ---------- Markup ---------- */

	toolbar_html(dates) {
		const first = moment(dates[0]);
		const last = moment(dates[dates.length - 1]);
		const label = first.isSame(last, "month")
			? `${first.format("D")} – ${last.format("D MMM YYYY")}`
			: `${first.format("D MMM")} – ${last.format("D MMM YYYY")}`;
		const legend = Object.entries(BWP_STATUS_LABEL)
			.map(([key, text]) => `<span class="bwp-legend-item"><span class="bwp-swatch ${key}"></span>${text}</span>`)
			.join("");

		return `
			<div class="bwp-toolbar">
				<div class="bwp-nav-group">
					<button type="button" class="bwp-nav" data-step="-1" aria-label="${__("Previous week")}" ${this.index === 0 ? "disabled" : ""}>
						<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="15 18 9 12 15 6"></polyline></svg>
					</button>
					<button type="button" class="bwp-nav" data-step="1" aria-label="${__("Next week")}" ${this.index >= this.weeks.length - 1 ? "disabled" : ""}>
						<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 18 15 12 9 6"></polyline></svg>
					</button>
					<span class="bwp-week-label" aria-live="polite">${label}</span>
					<span class="bwp-week-count">${__("Week {0} of {1}", [this.index + 1, this.weeks.length])}</span>
				</div>
				<div class="bwp-legend">${legend}</div>
			</div>
		`;
	}

	day_head_html(date) {
		const m = moment(date);
		return `
			<div class="bwp-day-head ${this.in_range(date) ? "" : "out"}">
				<span class="bwp-day-name">${__(m.format("ddd"))}</span>
				<span class="bwp-day-num">${m.format("D")}</span>
			</div>
		`;
	}

	time_labels_html() {
		const [from, to] = this.hours;
		let html = "";
		for (let h = from; h < to; h++) {
			html += `<div class="bwp-time" style="height:${BWP_HOUR_PX}px">${moment({ hour: h }).format("h A")}</div>`;
		}
		return html;
	}

	day_col_html(date, sessions) {
		const events = sessions.filter((s) => s.date === date).map((s) => this.event_html(s)).join("");
		return `<div class="bwp-day-col ${this.in_range(date) ? "" : "out"}" style="height:${this.body_height()}px">${events}</div>`;
	}

	event_html(s) {
		const esc = frappe.utils.escape_html;
		const start = bwp_minutes(s.from_time) - this.hours[0] * 60;
		const length = bwp_minutes(s.to_time) - bwp_minutes(s.from_time);
		const top = (start / 60) * BWP_HOUR_PX;
		const height = Math.max((length / 60) * BWP_HOUR_PX - 2, 22);
		const time = `${bwp_time(s.from_time)} – ${bwp_time(s.to_time)}`;
		const tip = [time, s.course, s.venue, s.reason].filter(Boolean).join(" · ");

		return `
			<div class="bwp-event ${s.status}" style="top:${top}px;height:${height}px" title="${esc(tip)}">
				<div class="bwp-event-time">${time}</div>
				<div class="bwp-event-title">${esc(s.venue || __("No venue"))}</div>
				${s.status === "ok" ? "" : `<div class="bwp-event-note">${esc(s.reason || BWP_STATUS_LABEL[s.status])}</div>`}
			</div>
		`;
	}

	/* ---------- Layout data ---------- */

	week_starts(start_date, end_date) {
		const weeks = [];
		const last = moment(end_date || start_date);
		for (let w = moment(start_date).startOf("isoWeek"); w.isSameOrBefore(last); w.add(1, "week")) {
			weeks.push(w.format("YYYY-MM-DD"));
		}
		return weeks.length ? weeks : [moment(start_date).startOf("isoWeek").format("YYYY-MM-DD")];
	}

	first_busy_week() {
		// Open on the first week that has a session to create, not an empty one
		const first = this.sessions.find((s) => s.status !== "skipped") || this.sessions[0];
		if (!first) return 0;
		const week = moment(first.date).startOf("isoWeek").format("YYYY-MM-DD");
		return Math.max(this.weeks.indexOf(week), 0);
	}

	visible_days() {
		const uses_sunday = this.sessions.some((s) => s.weekday === "Sunday");
		return uses_sunday ? BWP_DAYS : BWP_DAYS.slice(0, 6);
	}

	hour_range() {
		if (!this.sessions.length) return [8, 17];
		const from = Math.min(...this.sessions.map((s) => bwp_minutes(s.from_time)));
		const to = Math.max(...this.sessions.map((s) => bwp_minutes(s.to_time)));
		// One spare hour on each side, so a lone slot isn't pressed to the edges
		return [Math.max(Math.floor(from / 60) - 1, 0), Math.min(Math.ceil(to / 60) + 1, 24)];
	}

	body_height() {
		return (this.hours[1] - this.hours[0]) * BWP_HOUR_PX;
	}

	in_range(date) {
		const { start_date, end_date } = this;
		return (!start_date || date >= start_date) && (!end_date || date <= end_date);
	}
};

function bwp_minutes(t) {
	const [h, m] = String(t || "0:0").split(":").map(cint);
	return h * 60 + m;
}

function bwp_time(t) {
	return t ? moment(t, "HH:mm:ss").format("h:mm A") : "";
}

function bwp_add_style() {
	if (document.getElementById("bwp-style")) return;
	$(`<style id="bwp-style">
		.bwp-toolbar {
			display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
			padding: 12px 18px; border-bottom: 1px solid var(--border-color, #e2e8f0);
		}
		.bwp-nav-group { display: flex; align-items: center; gap: 6px; }
		.bwp-nav {
			width: 28px; height: 28px; display: inline-flex; align-items: center; justify-content: center;
			border: 1px solid var(--border-color, #e2e8f0); border-radius: 7px; background: var(--card-bg, #fff);
			color: var(--text-color); cursor: pointer;
		}
		.bwp-nav:hover:not(:disabled) { background: var(--control-bg, #f1f5f9); }
		.bwp-nav:focus-visible { outline: 2px solid var(--btt-brand, var(--primary)); outline-offset: 1px; }
		.bwp-nav:disabled { opacity: 0.4; cursor: not-allowed; }
		.bwp-week-label { font-size: 14px; font-weight: 600; color: var(--text-color); margin-left: 6px; }
		.bwp-week-count { font-size: 12px; color: var(--text-muted); }
		.bwp-legend { display: flex; gap: 14px; flex-wrap: wrap; }
		.bwp-legend-item { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--text-muted); }
		.bwp-swatch { width: 10px; height: 10px; border-radius: 3px; }

		.bwp-scroll { overflow-x: auto; }
		.bwp-grid {
			position: relative; display: grid; min-width: 640px;
			grid-template-columns: 56px repeat(var(--bwp-cols), minmax(0, 1fr));
		}
		.bwp-corner, .bwp-day-head { border-bottom: 1px solid var(--border-color, #e2e8f0); }
		.bwp-day-head {
			display: flex; align-items: baseline; justify-content: center; gap: 6px; padding: 8px 4px;
			border-left: 1px solid var(--border-color, #f1f5f9);
		}
		.bwp-day-name { font-size: 12px; font-weight: 500; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.04em; }
		.bwp-day-num { font-size: 15px; font-weight: 600; color: var(--text-color); font-variant-numeric: tabular-nums; }
		.bwp-day-head.out .bwp-day-num, .bwp-day-head.out .bwp-day-name { opacity: 0.4; }
		.bwp-time {
			font-size: 11px; color: var(--text-muted); text-align: right; padding-right: 8px;
			transform: translateY(-7px); font-variant-numeric: tabular-nums;
		}
		.bwp-time:first-child { visibility: hidden; }
		.bwp-day-col {
			position: relative; border-left: 1px solid var(--border-color, #f1f5f9);
			background-image: linear-gradient(var(--border-color, #f1f5f9) 1px, transparent 1px);
			background-size: 100% ${BWP_HOUR_PX}px;
		}
		.bwp-day-col.out { background-color: var(--control-bg, #f8fafc); }

		.bwp-event {
			position: absolute; left: 4px; right: 4px; overflow: hidden; padding: 4px 8px;
			border-radius: 6px; border-left: 3px solid; font-size: 11.5px; line-height: 1.3;
		}
		.bwp-event-time { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
		.bwp-event-title, .bwp-event-note { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
		.bwp-event-note { opacity: 0.85; }
		.bwp-event.ok, .bwp-swatch.ok {
			background: var(--btt-brand-tint, #fbf1f4); border-color: var(--btt-brand, #7a1030); color: var(--btt-brand-text, #7a1030);
		}
		.bwp-swatch.ok { border: 1px solid var(--btt-brand, #7a1030); }
		.bwp-event.warning, .bwp-swatch.warning { background: #fffbeb; border-color: #d97706; color: #92400e; }
		.bwp-swatch.warning { border: 1px solid #d97706; }
		.bwp-event.skipped, .bwp-swatch.skipped {
			background: repeating-linear-gradient(135deg, var(--control-bg, #f1f5f9) 0 6px, transparent 6px 12px);
			border-color: var(--gray-400, #94a3b8); color: var(--text-muted);
		}
		.bwp-swatch.skipped { border: 1px solid var(--gray-400, #94a3b8); }
		.bwp-event.skipped .bwp-event-time { text-decoration: line-through; }
		[data-theme="dark"] .bwp-event.warning, [data-theme="dark"] .bwp-swatch.warning {
			background: rgba(217, 119, 6, 0.16); color: #fcd34d;
		}

		.bwp-empty {
			position: absolute; left: 56px; right: 0; top: 50%; text-align: center;
			font-size: 13px; color: var(--text-muted); pointer-events: none;
		}
	</style>`).appendTo("head");
}
