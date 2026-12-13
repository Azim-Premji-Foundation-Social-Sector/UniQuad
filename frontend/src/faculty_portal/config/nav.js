// The portal's sections, in menu order. `key` matches the server's menu flags (boot.menu, from
// Faculty Portal Settings > Modules), which also refuse the section's API when it is switched off.
// `short` is the phone tab bar label; `tab` puts the item in the phone tab bar.
export const NAV_ITEMS = [
	{ key: "dashboard", label: "Dashboard", short: "Home", icon: "lucide-layout-dashboard", route: "dashboard", tab: true },
	{ key: "communication", label: "Announcements", short: "News", icon: "lucide-megaphone", route: "communication" },
	{ key: "my_classes", label: "My Courses", short: "Courses", icon: "lucide-book-open", route: "my-classes", tab: true },
	{ key: "attendance", label: "Attendance", short: "Attendance", icon: "lucide-user-check", route: "attendance", tab: true },
	{ key: "marks", label: "Grades", short: "Grades", icon: "lucide-graduation-cap", route: "marks", tab: true },
	{ key: "venue_booking", label: "Venue Booking", short: "Venues", icon: "lucide-door-open", route: "venue-booking" },
	{ key: "support", label: "Helpdesk", short: "Help", icon: "lucide-headset", route: "support" },
];
