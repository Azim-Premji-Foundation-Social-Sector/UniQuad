// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

/* --------------------------------------------------------------------
   Session list for the scheduling previews (Create Time Table): every
   planned session of SlotSchedule.plan() with its status and the reason it
   is skipped or flagged, filtered by All / To Create / Warnings / Skipped.
   Read-only; looks like the Generated Session Calendar of Time Table Creation.
-------------------------------------------------------------------- */
frappe.provide("slcm.timetable");

(() => {
	const FILTERS = {
		all: () => true,
		create: (s) => s.status !== "skipped",
		warning: (s) => s.status === "warning",
		skipped: (s) => s.status === "skipped",
	};

	slcm.timetable.SessionList = class SessionList {
		/** sessions: plan.sessions. The Skipped tab opens first when anything is
		 * skipped, so the reasons are the first thing seen. */
		constructor({ $wrapper, sessions }) {
			this.$wrapper = $wrapper;
			this.sessions = sessions || [];
			this.id = `tsl-${frappe.utils.get_random(6)}`;
			add_style();
			this.$wrapper.html(this.card_html());
			this.$wrapper.on("click", ".tsl-pill", (e) => this.show(e.currentTarget.dataset.filter));
			this.show(this.count("skipped") ? "skipped" : "all");
		}

		count(filter) {
			return this.sessions.filter(FILTERS[filter]).length;
		}

		show(filter) {
			this.$wrapper.find(".tsl-pill").each((_, el) => {
				const on = el.dataset.filter === filter;
				el.classList.toggle("active", on);
				el.setAttribute("aria-pressed", String(on));
			});
			const rows = this.sessions.filter(FILTERS[filter]);
			this.$wrapper.find(".tsl-scroll").html(rows.length
				? this.table_html(rows)
				: `<div class="tsl-empty">${__("No sessions match this filter.")}</div>`);
		}

		/* ---------- Markup ---------- */

		card_html() {
			const pill = (filter, label) => `<button type="button" class="tsl-pill" data-filter="${filter}" aria-pressed="false">
				${label} <span class="tsl-pill-count">${this.count(filter)}</span>
			</button>`;
			return `<section class="tsl-card" aria-labelledby="${this.id}-title">
				<div class="tsl-head">
					<div class="tsl-head-text">
						<div class="tsl-title" id="${this.id}-title">${__("Generated Session Calendar")}</div>
						<div class="tsl-desc">${__("Every date and time slot, and why a session is skipped or flagged.")}</div>
					</div>
					<div class="tsl-pills" role="group" aria-label="${__("Show sessions")}">
						${pill("all", __("All"))}
						${pill("create", __("To Create"))}
						${pill("warning", __("Warnings"))}
						${pill("skipped", __("Skipped"))}
					</div>
				</div>
				<div class="tsl-scroll" tabindex="0" aria-label="${__("Sessions")}"></div>
			</section>`;
		}

		table_html(rows) {
			const esc = frappe.utils.escape_html;
			return `<table class="tsl-table">
				<thead><tr>
					<th scope="col">${__("Date & Day")}</th>
					<th scope="col">${__("Time")}</th>
					<th scope="col">${__("Venue")}</th>
					<th scope="col">${__("Status")}</th>
					<th scope="col">${__("Note / Reason")}</th>
				</tr></thead>
				<tbody>${rows.map((s) => `<tr>
					<td class="tsl-c-date tsl-nowrap">
						<div class="tsl-date">${frappe.datetime.str_to_user(s.date)}</div>
						<div class="tsl-muted">${__(s.weekday)}</div>
					</td>
					<td class="tsl-c-time tsl-nowrap">${time(s.from_time)} – ${time(s.to_time)}</td>
					<td class="tsl-c-venue" data-label="${__("Venue")}">${esc(s.venue || "–")}</td>
					<td class="tsl-c-status">${status_tag(s.status)}</td>
					<td class="tsl-c-reason tsl-reason">${esc(s.reason || "–")}${conflict_link(s.conflict)}</td>
				</tr>`).join("")}</tbody>
			</table>`;
		}
	};

	/* ---------- Helpers ---------- */

	const ICONS = {
		ok: '<polyline points="20 6 9 17 4 12"></polyline>',
		warning: '<circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line>',
		skipped: '<line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line>',
	};

	function status_tag(status) {
		const label = { ok: __("Create"), warning: __("Warning"), skipped: __("Skip") }[status] || status;
		return `<span class="tsl-tag ${status}">
			<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true">${ICONS[status] || ""}</svg>
			${label}
		</span>`;
	}

	/** Opens the record a skipped session clashes with, in a new tab. */
	function conflict_link(conflict) {
		if (!conflict || !conflict.name) return "";
		const name = frappe.utils.escape_html(conflict.name);
		return `<a class="tsl-conflict" href="${frappe.utils.get_form_link(conflict.doctype, conflict.name)}" target="_blank" rel="noopener"
			aria-label="${__("Open {0} {1} in a new tab", [__(conflict.doctype), name])}">${__("Open {0}", [name])} ↗</a>`;
	}

	function time(t) {
		return t ? moment(t, "HH:mm:ss").format("hh:mm A") : "–";
	}

	function add_style() {
		if (document.getElementById("tsl-style")) return;
		$(`<style id="tsl-style">
			.tsl-card { border: 1px solid var(--border-color); border-radius: 10px; margin: 14px 0 4px; overflow: hidden; background: var(--card-bg); }
			.tsl-head {
				display: flex; align-items: center; justify-content: space-between; gap: 10px 16px; flex-wrap: wrap;
				padding: 12px 16px; border-bottom: 1px solid var(--border-color);
			}
			.tsl-head-text { min-width: 0; }
			.tsl-title { font-size: 14px; font-weight: 600; color: var(--text-color); }
			.tsl-desc, .tsl-muted { font-size: 12px; color: var(--text-muted); }
			.tsl-pills {
				display: inline-flex; flex-wrap: wrap; gap: 2px; padding: 2px;
				background: var(--control-bg); border: 1px solid var(--border-color); border-radius: 8px;
			}
			.tsl-pill {
				border: none; background: transparent; padding: 4px 10px; border-radius: 6px;
				font-size: 12px; color: var(--text-muted); cursor: pointer; white-space: nowrap;
			}
			.tsl-pill:hover { color: var(--text-color); }
			.tsl-pill:focus-visible { outline: 2px solid var(--primary); outline-offset: 1px; }
			.tsl-pill.active { background: var(--card-bg); color: var(--text-color); font-weight: 600; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08); }
			.tsl-pill-count { opacity: 0.75; margin-left: 2px; font-variant-numeric: tabular-nums; }
			.tsl-scroll { max-height: 340px; overflow: auto; }
			.tsl-scroll:focus-visible { outline: 2px solid var(--primary); outline-offset: -2px; }
			.tsl-table { width: 100%; min-width: 560px; border-collapse: collapse; font-size: 13px; }
			.tsl-table th {
				position: sticky; top: 0; z-index: 1; padding: 8px 14px; text-align: left;
				font-size: 11px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase;
				color: var(--text-muted); background: var(--subtle-fg, var(--control-bg)); border-bottom: 1px solid var(--border-color);
			}
			.tsl-table td { padding: 10px 14px; border-top: 1px solid var(--border-color); vertical-align: top; color: var(--text-color); }
			.tsl-table tbody tr:first-child td { border-top: none; }
			.tsl-nowrap { white-space: nowrap; }
			.tsl-date { font-weight: 600; }
			.tsl-reason { font-size: 12.5px; color: var(--text-muted); line-height: 1.45; }
			.tsl-tag {
				display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px; border-radius: 6px;
				font-size: 11.5px; font-weight: 600; white-space: nowrap;
			}
			.tsl-tag.ok { background: var(--green-highlight-color, #ecfdf5); color: var(--green-700, #047857); }
			.tsl-tag.warning { background: var(--yellow-highlight-color, #fffbeb); color: var(--yellow-800, #92400e); }
			.tsl-tag.skipped { background: var(--gray-100, #f1f5f9); color: var(--gray-700, #475569); }
			[data-theme="dark"] .tsl-tag.skipped { background: var(--gray-800, #27272a); color: var(--gray-300, #d4d4d8); }
			.tsl-conflict { display: block; width: fit-content; margin-top: 4px; font-size: 12px; font-weight: 500; color: var(--text-color); text-decoration: underline; text-underline-offset: 2px; }
			.tsl-conflict:hover { color: var(--primary); }
			.tsl-empty { padding: 28px 16px; text-align: center; font-size: 13px; color: var(--text-muted); }
			/* Phones: one compact card per session instead of a wide table */
			@media (max-width: 640px) {
				.tsl-pills { width: 100%; }
				.tsl-pill { flex: 1 1 auto; }
				.tsl-scroll { max-height: 420px; }
				.tsl-table, .tsl-table tbody { display: block; min-width: 0; }
				.tsl-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
				.tsl-table tr {
					display: grid; grid-template-columns: 1fr auto; gap: 2px 12px; padding: 10px 16px;
					grid-template-areas: "date status" "time time" "venue venue" "reason reason";
					border-top: 1px solid var(--border-color);
				}
				.tsl-table tbody tr:first-child { border-top: none; }
				.tsl-table td { display: block; padding: 0; border: none; }
				.tsl-table .tsl-date { display: inline; margin-right: 6px; }
				.tsl-table .tsl-c-date .tsl-muted { display: inline; }
				.tsl-c-date { grid-area: date; }
				.tsl-c-status { grid-area: status; }
				.tsl-c-time { grid-area: time; }
				.tsl-c-venue { grid-area: venue; font-size: 12.5px; color: var(--text-muted); }
				.tsl-c-venue::before { content: attr(data-label) ": "; }
				.tsl-c-reason { grid-area: reason; margin-top: 4px; }
			}
		</style>`).appendTo("head");
	}
})();
