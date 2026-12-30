// Small text helpers of the scheduling dialogs.

export function minutes(t) {
	const [h, m] = String(t || "0:0").split(":").map((x) => parseInt(x, 10) || 0);
	return h * 60 + m;
}

/** "14:30:00" -> "2:30 PM" */
export function time12(t) {
	if (!t) return "";
	const [h, m] = String(t).split(":").map((x) => parseInt(x, 10) || 0);
	return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

/** "1h 30m" between two times, or "" when the end is not after the start. */
export function duration(from, to) {
	if (!from || !to) return "";
	const diff = minutes(to) - minutes(from);
	if (diff <= 0) return "";
	const h = Math.floor(diff / 60);
	const m = diff % 60;
	if (h && m) return `${h}h ${m}m`;
	return h ? `${h}h` : `${m}m`;
}

export function plural(n, word, many = `${word}s`) {
	return `${n} ${n === 1 ? word : many}`;
}
