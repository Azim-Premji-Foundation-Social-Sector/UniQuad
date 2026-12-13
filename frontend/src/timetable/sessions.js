// Sessions from timetable.get_sessions -> frappe-ui Calendar events, and the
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

export function toEvent(s) {
	return {
		id: s.name,
		title: s.cancelled ? `Cancelled · ${s.title}` : s.title,
		participant: s.faculty.join(", "),
		venue: s.venue || "",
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

/** "Tue, 9 Dec 2026" */
export function formatDate(iso) {
	const d = new Date(`${iso}T00:00:00`);
	return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}

/** "09:30" -> "9:30 AM" */
export function formatTime(hhmm) {
	const [h, m] = String(hhmm || "0:0").split(":").map(Number);
	return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
