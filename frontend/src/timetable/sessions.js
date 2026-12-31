// Sessions from timetable.get_sessions_in_range -> frappe-ui Calendar events, and the
// actions a session allows. The rules match the class calendar in
// class_time_table.js; the server checks them again on every action.

// Calendar colours: one per course, so a week reads by course. Amber marks a
// cancelled session and pink an Institutional Calendar day, so courses never
// use those two.
const COURSE_COLORS = ["blue", "green", "violet", "orange", "cyan"];
const CANCELLED_COLOR = "amber";
const CALENDAR_DAY_COLOR = "pink";

/** Prefix of the ids of Institutional Calendar days (not sessions). */
export const DAY_PREFIX = "day:";
/** Prefix of the ids of hour blocks (several sessions shown as one). */
export const GROUP_PREFIX = "group:";
/** Timed sessions in view above which each hour's sessions are drawn as one
 * block: the calendar draws one component per event, and a whole-institution
 * week (hundreds of sessions) froze the page and read as slivers. */
export const GROUP_THRESHOLD = 120;
const GROUP_COLOR = "#6b7280"; // neutral, so a block never reads as a course

export function toEvent(s) {
	return {
		id: s.name,
		title: s.cancelled ? `Cancelled · ${s.title}` : s.title,
		participant: s.faculty.join(", "),
		venue: s.venue || "",
		course: s.course_name || s.title,
		fromDate: s.date,
		toDate: s.date,
		fromTime: s.from_time,
		toTime: s.to_time,
		color: s.cancelled ? CANCELLED_COLOR : courseColor(s.course || s.title),
		isFullDay: false,
	};
}

export function dayToEvent(d) {
	return {
		id: `${DAY_PREFIX}${d.name}`,
		title: d.type ? `${d.type}: ${d.title}` : d.title,
		fromDate: d.start_date,
		toDate: d.end_date,
		color: CALENDAR_DAY_COLOR,
		isFullDay: true,
	};
}

/**
 * Timed events grouped by day and starting hour. An hour with one session
 * keeps it as is; an hour with more becomes one block spanning them.
 * Returns { events, groups } where groups maps a block's id to its session ids.
 */
export function groupByHour(timed) {
	const buckets = new Map();
	for (const ev of timed) {
		const key = `${ev.fromDate}T${String(ev.fromTime).slice(0, 2)}`;
		if (!buckets.has(key)) buckets.set(key, []);
		buckets.get(key).push(ev);
	}
	const events = [];
	const groups = new Map();
	for (const [key, list] of buckets) {
		if (list.length === 1) {
			events.push(list[0]);
			continue;
		}
		const id = `${GROUP_PREFIX}${key}`;
		groups.set(id, list.map((ev) => ev.id));
		events.push({
			id,
			title: `${list.length} sessions`,
			participant: summarise(list.map((ev) => ev.course || ev.title)),
			venue: "",
			fromDate: list[0].fromDate,
			toDate: list[0].fromDate,
			fromTime: list.reduce((t, ev) => (ev.fromTime < t ? ev.fromTime : t), list[0].fromTime),
			toTime: list.reduce((t, ev) => (ev.toTime > t ? ev.toTime : t), list[0].toTime),
			color: GROUP_COLOR,
			isFullDay: false,
		});
	}
	return { events, groups };
}

/** "Contract Law, Torts +3" */
function summarise(names) {
	const unique = [...new Set(names.filter(Boolean))];
	const shown = unique.slice(0, 2).join(", ");
	return unique.length > 2 ? `${shown} +${unique.length - 2}` : shown;
}

function courseColor(key) {
	let hash = 0;
	for (const ch of String(key || "")) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
	return COURSE_COLORS[hash % COURSE_COLORS.length];
}

/**
 * What can be done to a session: { edit, swap, cancel, remove }, each
 * { enabled, reason } where reason says why an action is off.
 * can: get_bootstrap().can
 */
export function sessionActions(s, can) {
	const blocked = (checks) => {
		const hit = checks.find(([when]) => when);
		return { enabled: !hit, reason: hit ? hit[1] : "" };
	};
	const noWrite = [!can.write, "You can't change Time Table entries"];
	const cancelled = [s.cancelled, "This session is cancelled"];
	const marked = [s.attendance_marked, "Attendance is already marked"];
	return {
		edit: blocked([noWrite, cancelled]),
		swap: blocked([noWrite, cancelled, marked, [s.is_past, "Only today's or upcoming sessions can be swapped"],
			[s.combined, "Combined sessions can't be swapped"]]),
		cancel: blocked([noWrite, cancelled, marked]),
		remove: blocked([[!can.delete, "You can't delete Time Table entries"]]),
	};
}

/** "Sec A · Dr Rao · Room 101" */
export function sessionDetail(s) {
	const who = s.combined ? `Combined · ${s.classes.length} classes` : s.section && `Sec ${s.section}`;
	return [who, s.faculty.join(", "), s.venue].filter(Boolean).join(" · ");
}

/** "Tue, 9 Dec 2026" */
export function formatDate(iso) {
	const d = new Date(`${iso}T00:00:00`);
	return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}

/** "Thu, 24-12-2026": the day in the Delete / Swap and holiday dialogs */
export function formatDay(iso) {
	const [y, m, d] = String(iso).split("-");
	const weekday = new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" });
	return `${weekday}, ${d}-${m}-${y}`;
}

/** "09:30" -> "9:30 AM" */
export function formatTime(hhmm) {
	const [h, m] = String(hhmm || "0:0").split(":").map(Number);
	return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
