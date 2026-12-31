// Pure display helpers.

/** "AY 2026-2027" → "AY 2026 – 2027" */
export function academicYear(value) {
	return String(value || "").replace(/-/g, " – ");
}

/** 82.456 → "82.5%"; null → "—" */
export function percent(value, digits = 1) {
	if (value === null || value === undefined || value === "") return "—";
	const n = Number(value);
	return Number.isFinite(n) ? `${Number(n.toFixed(digits))}%` : "—";
}

/** 3 → "03" (counts shown as two digits, as on the old portal) */
export function twoDigits(value) {
	if (value === null || value === undefined) return "—";
	return String(value).padStart(2, "0");
}

/** "Good morning" / "Good afternoon" / "Good evening" for the viewer's local time */
export function greeting(date = new Date()) {
	const h = date.getHours();
	return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export function firstName(fullName, fallback = "Parent") {
	return String(fullName || "").trim().split(/\s+/)[0] || fallback;
}

/** "YYYY-MM" for a Date */
export function monthKey(date) {
	return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

export function plural(n, word, many = word + "s") {
	return `${n} ${n === 1 ? word : many}`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2026-11-30" / "2026-11-30 10:20:00" → "30 Nov 2026" (no time-zone shift); "" → "—" */
export function formatDate(value) {
	const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || ""));
	if (!m) return "—";
	return `${m[3]} ${MONTHS[Number(m[2]) - 1]} ${m[1]}`;
}

/** Decimal hours as hours and minutes: 0.83 → "50 min", 1.5 → "1 h 30 min", 2 → "2 h"; null → "—" */
export function duration(hours) {
	if (hours === null || hours === undefined || hours === "") return "—";
	const total = Math.round((Number(hours) || 0) * 60);
	const h = Math.floor(total / 60);
	const m = total % 60;
	if (!h) return `${m} min`;
	return m ? `${h} h ${m} min` : `${h} h`;
}
