// "Needs attention" in the bell and on the Notifications page: the ward's courses below the
// attendance threshold (live data from the boot). The key carries the ward, class and percentage,
// so a changed percentage shows as unread again.
import { computed } from "vue";
import { session } from "../stores/session";
import { percent } from "../utils/format";

export const attention = computed(() =>
	(session.alerts.attendance || []).map((a) => ({
		key: `attendance:${session.activeWard}:${a.class_name || a.course_name}:${a.pct}`,
		title: a.course_name,
		subtitle: `${percent(a.pct)} · needs ${Math.round(session.alerts.threshold)}% to be eligible`,
		icon: "lucide-calendar-x",
		tone: "danger",
		to: { name: "attendance", query: { ward: session.activeWard } },
	})),
);
