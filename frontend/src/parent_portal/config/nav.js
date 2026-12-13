// The portal's sections. `key` matches the server's menu flags (Parent Portal Settings >
// Menu Visibility), which also refuse the section's API when it is switched off.
export const NAV_ITEMS = [
	{ key: "dashboard", label: "Dashboard", short: "Home", icon: "lucide-house", route: "dashboard" },
	{ key: "attendance", label: "Attendance", short: "Attendance", icon: "lucide-calendar-check", route: "attendance" },
	{ key: "results", label: "Grades", short: "Grades", icon: "lucide-graduation-cap", route: "results" },
	{ key: "fees", label: "Fees & Payments", short: "Fees", icon: "lucide-wallet", route: "fees" },
];
