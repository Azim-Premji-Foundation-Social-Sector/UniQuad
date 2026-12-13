// Navbar notifications, shared by the bell and the sidebar's Attendance pill. Loaded once after
// the first paint and again after attendance is saved (the pending count changes).
import { facultyPortalApi } from "../services/facultyPortal";
import { session } from "../stores/session";

// Where each kind of notification leads (route names; the server sends the kind)
const LINKS = {
	announcement: { name: "communication" },
	attendance: { name: "attendance" },
	condonation: { name: "attendance", query: { tab: "condonation" } },
};
const ICONS = {
	announcement: "lucide-megaphone",
	attendance: "lucide-clipboard-clock",
	condonation: "lucide-file-pen-line",
};

let pending = null;
export function loadNotifications() {
	if (pending) return pending;
	pending = facultyPortalApi
		.notifications()
		.then((d) => {
			session.notifications = {
				items: (d.notifications || []).map((x) => ({
					...x,
					icon: x.priority === "Urgent" ? "lucide-triangle-alert" : ICONS[x.type] || "lucide-info",
					to: LINKS[x.type] || { name: "dashboard" },
				})),
				count: d.count || 0,
				urgent: d.urgent_count || 0,
				pendingSessions: d.pending_sessions || 0,
				loaded: true,
				error: false,
			};
		})
		.catch(() => {
			session.notifications = { ...session.notifications, loaded: true, error: true };
		})
		.finally(() => (pending = null));
	return pending;
}
