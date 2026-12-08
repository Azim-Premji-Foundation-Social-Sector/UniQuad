// The bell's "Needs attention" list (upcoming exams, results, attendance shortfall, leave and
// grade appeal updates). Loaded once after the first paint; pages that change one of these
// (e.g. a grade appeal) can call loadAttention() again.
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
