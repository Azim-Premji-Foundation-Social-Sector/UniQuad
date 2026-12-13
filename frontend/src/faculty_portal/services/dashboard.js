// Dashboard endpoints (slcm.api.faculty_portal: get_dashboard, drill-downs, calendar, ticker) and
// the Google Calendar sync (slcm.slcm.doctype.time_table.google_calendar_sync). Each one checks the
// faculty member and limits data to their own classes on the server.
import { useCall } from "frappe-ui";
import { getMethod, method, postMethod } from "./api";

const M = "slcm.api.faculty_portal.";
const GCAL = "slcm.slcm.doctype.time_table.google_calendar_sync.";

// Which drill-down each dashboard figure opens
const DRILLS = {
	subjects: "drilldown_subjects",
	students: "drilldown_students",
	pending_attendance: "drilldown_pending_attendance",
};

export const dashboardApi = {
	// reads (call during setup)
	dashboard: () => useCall({ url: method(M + "get_dashboard") }),
	ticker: (enabled) => useCall({ url: method(M + "get_announcement_ticker"), immediate: enabled }),

	// imperative (event handlers, composables outside setup timing)
	drilldown: (kind) => getMethod(M + DRILLS[kind]),
	calendar: (start, end) => getMethod(M + "get_faculty_calendar", { start, end }),
	syncClasses: () => getMethod(GCAL + "get_faculty_sync_classes"),
	syncBatch: (email, names) => postMethod(GCAL + "sync_faculty_calendar", { email, schedule_names: JSON.stringify(names) }),
};
