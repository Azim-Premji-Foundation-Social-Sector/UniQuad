// The portal's pages, in menu order, grouped as on the old portal. `key` matches the server's menu
// flags (boot.menu, from Student Portal Settings > Navigation Menus), which also refuse the page's
// API when it is switched off. `short` is the phone tab bar label; `tab` puts the item in the phone
// tab bar. Pages with `hidden` are reachable by link (notifications, other pages) but not listed in
// the menu, as before. A group with a `label` is a collapsible menu group in the sidebar (one open at
// a time, as on the old portal); `icon` is its header icon. Dashboard stays first; every other entry,
// and the items inside each group, are listed alphabetically (see byLabel below).
const DASHBOARD = {
	key: "main",
	label: "",
	items: [{ key: "dashboard", label: "Dashboard", short: "Home", icon: "lucide-layout-dashboard", route: "dashboard", tab: true }],
};

const MENU = [
	{
		key: "announcements",
		label: "",
		items: [{ key: "announcements", label: "Announcements", short: "News", icon: "lucide-megaphone", route: "announcements" }],
	},
	{
		key: "academics",
		label: "Academics",
		icon: "lucide-library",
		items: [
			{ key: "courses", label: "Courses", short: "Courses", icon: "lucide-book-open", route: "courses", tab: true },
			{ key: "attendance", label: "Attendance", short: "Attendance", icon: "lucide-user-check", route: "attendance", tab: true },
			{ key: "timetable", label: "Timetable", short: "Timetable", icon: "lucide-calendar-days", route: "timetable" },
			{ key: "enrollment", label: "Enrolment", short: "Enrolment", icon: "lucide-clipboard-list", route: "enrollment", hidden: true },
		],
	},
	{
		key: "exams",
		label: "Examinations",
		icon: "lucide-clipboard-check",
		items: [
			{ key: "exam_timetable", label: "Exam Timetable", short: "Exams", icon: "lucide-calendar-clock", route: "exam-timetable" },
			{ key: "exam_schedule", label: "Assessment Schedule", short: "Assessments", icon: "lucide-list-checks", route: "exam-schedule" },
			{ key: "grade_appeal", label: "Grade Appeal", short: "Appeal", icon: "lucide-scale", route: "grade-appeal" },
			{ key: "re_exam", label: "Re-Exam Application", short: "Re-Exam", icon: "lucide-rotate-ccw", route: "re-exam" },
			{ key: "results", label: "Grades", short: "Grades", icon: "lucide-graduation-cap", route: "results" },
		],
	},
	{
		key: "fees",
		label: "",
		items: [{ key: "fees", label: "Fees & Payments", short: "Fees", icon: "lucide-wallet", route: "fees", tab: true }],
	},
	{
		key: "services",
		label: "Services",
		icon: "lucide-layout-grid",
		items: [
			{ key: "support", label: "Helpdesk", short: "Help", icon: "lucide-headset", route: "support" },
			{ key: "fee_certificate", label: "Fee Certificate", short: "Certificate", icon: "lucide-file-badge", route: "fee-certificate" },
			{ key: "hostel", label: "Hostel Management", short: "Hostel", icon: "lucide-bed-double", route: "hostel" },
			{ key: "venue_booking", label: "Venue Booking", short: "Venues", icon: "lucide-door-open", route: "venue-booking" },
			{ key: "placement", label: "Placements", short: "Placements", icon: "lucide-briefcase", route: "placement" },
			{ key: "documents", label: "Documents", short: "Documents", icon: "lucide-folder-open", route: "documents", hidden: true },
			{ key: "leave_request", label: "Leave Requests", short: "Leave", icon: "lucide-calendar-off", route: "leave-request", hidden: true },
			{ key: "transcript_request", label: "Transcript Requests", short: "Transcripts", icon: "lucide-scroll-text", route: "transcript-request", hidden: true },
		],
	},
];

export const NAV_GROUPS = [DASHBOARD, ...sortGroups(MENU)];

export const NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

function sortGroups(groups) {
	const sorted = groups.map((g) => ({ ...g, items: [...g.items].sort(byLabel) }));
	// An ungrouped entry sorts by its one item's label
	return sorted.sort((a, b) => byLabel({ label: a.label || a.items[0].label }, { label: b.label || b.items[0].label }));
}

function byLabel(a, b) {
	return a.label.localeCompare(b.label);
}
