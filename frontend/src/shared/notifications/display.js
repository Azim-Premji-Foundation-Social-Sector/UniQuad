// How a notification looks: its icon, tone and time. Icon classes are written out in full so
// Tailwind's lucide plugin finds and builds them (it can't see class names made at runtime).
const ICONS = {
	"user-x": "lucide-user-x",
	"clipboard-check": "lucide-clipboard-check",
	"triangle-alert": "lucide-triangle-alert",
	"calendar-days": "lucide-calendar-days",
	"calendar-clock": "lucide-calendar-clock",
	award: "lucide-award",
	"file-text": "lucide-file-text",
	wallet: "lucide-wallet",
	"circle-check": "lucide-circle-check",
	"door-open": "lucide-door-open",
	"graduation-cap": "lucide-graduation-cap",
	clock: "lucide-clock",
	"book-open": "lucide-book-open",
	"clipboard-clock": "lucide-clipboard-clock",
	inbox: "lucide-inbox",
	"list-todo": "lucide-list-todo",
	users: "lucide-users",
	megaphone: "lucide-megaphone",
	siren: "lucide-siren",
	bell: "lucide-bell",
};

export const iconClass = (name) => ICONS[name] || ICONS.bell;

/** Tile colours: urgent red, absence/shortage amber, payments green, the rest the portal accent. */
export function tone(item) {
	if (item.priority === "Urgent" || item.category === "Important Notice") return "nt-tone-danger";
	if (["Student Absent", "Attendance Shortage", "Attendance Update"].includes(item.category)) return "nt-tone-warning";
	if (item.category === "Payment Confirmation") return "nt-tone-success";
	return "nt-tone-accent";
}

function parse(value) {
	// The server sends "YYYY-MM-DD HH:MM:SS.ffffff" in the site's time zone
	const d = new Date(String(value || "").replace(" ", "T"));
	return Number.isNaN(d.getTime()) ? null : d;
}

const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();

export function relativeTime(value) {
	const d = parse(value);
	if (!d) return "";
	const now = new Date();
	const minutes = Math.floor((now - d) / 60000);
	if (minutes < 1) return "Just now";
	if (minutes < 60) return `${minutes} min ago`;
	const time = d.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
	if (sameDay(d, now)) return `${Math.floor(minutes / 60)} h ago`;
	const yesterday = new Date(now);
	yesterday.setDate(now.getDate() - 1);
	if (sameDay(d, yesterday)) return `Yesterday, ${time}`;
	return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: d.getFullYear() === now.getFullYear() ? undefined : "numeric" });
}

/** "Today", "Yesterday", "Earlier this week", "Older" — the centre's group headings. */
export function dayGroup(value) {
	const d = parse(value);
	if (!d) return "Older";
	const now = new Date();
	if (sameDay(d, now)) return "Today";
	const yesterday = new Date(now);
	yesterday.setDate(now.getDate() - 1);
	if (sameDay(d, yesterday)) return "Yesterday";
	return now - d < 7 * 86400000 ? "Earlier this week" : "Older";
}

/** The notification's link without ?n= (the SPA marks it read itself). */
export function withoutId(url) {
	try {
		const u = new URL(url, window.location.origin);
		u.searchParams.delete("n");
		return u.pathname + u.search;
	} catch {
		return url;
	}
}
