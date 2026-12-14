// The bell's "Needs attention" list (upcoming exams, results, attendance shortfall, leave and
// grade appeal updates). Loaded once after the first paint; pages that change one of these
// (e.g. a grade appeal) can call loadAttention() again.
import { computed } from "vue";
import { studentPortalApi } from "../services/studentPortal";
import { session } from "../stores/session";

const ICONS = {
	exam_schedule: "lucide-calendar-clock",
	result: "lucide-graduation-cap",
	condonation: "lucide-file-pen-line",
	fa_mfa: "lucide-file-heart",
	office_hours: "lucide-users",
	leave: "lucide-calendar-off",
	grade_appeal: "lucide-scale",
};

let pending = null;
export function loadAttention() {
	if (pending) return pending;
	pending = studentPortalApi
		.attention()
		.then((d) => {
			session.attention = {
				items: (d.items || []).map((x) => ({
					...x,
					icon: x.priority === "Urgent" ? "lucide-triangle-alert" : ICONS[x.type] || "lucide-info",
				})),
				count: d.count || 0,
				urgent: d.urgent_count || 0,
				loaded: true,
				error: false,
			};
		})
		.catch(() => {
			session.attention = { ...session.attention, loaded: true, error: true };
		})
		.finally(() => (pending = null));
	return pending;
}

// "Needs attention" in the bell and on the Notifications page. The server's id carries the status
// (e.g. "leave:LV-0001:Approved"), so a status change shows as unread again.
export const attention = computed(() =>
	(session.attention.items || []).map((x) => ({
		key: x.id,
		title: x.title,
		subtitle: x.subtitle,
		icon: x.icon,
		tone: x.priority === "Urgent" ? "danger" : x.priority === "Important" || x.priority === "High" ? "warning" : "info",
		to: x.link,
	})),
);
