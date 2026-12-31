// Routes of /faculty-portal. Same URLs as the old server-rendered portal, so bookmarks, emails,
// deep links (?mark=, ?class_name=, ?course=…) and the login landing page keep working.
import { createRouter, createWebHistory } from "vue-router";
import { reloadOnStaleChunks } from "../../shared/staleChunks";
import { session } from "../stores/session";
import { setTitle } from "../utils/theme";

const routes = [
	{ path: "/faculty-portal", name: "dashboard", component: () => import("../pages/Dashboard.vue"), meta: { section: "dashboard", title: "Dashboard" } },
	{ path: "/faculty-portal/communication", name: "communication", component: () => import("../pages/Announcements.vue"), meta: { section: "communication", title: "Announcements" } },
	{ path: "/faculty-portal/my-classes", name: "my-classes", component: () => import("../pages/MyCourses.vue"), meta: { section: "my_classes", title: "My Courses" } },
	{ path: "/faculty-portal/attendance", name: "attendance", component: () => import("../pages/Attendance.vue"), meta: { section: "attendance", title: "Attendance" } },
	{ path: "/faculty-portal/marks", name: "marks", component: () => import("../pages/Grades.vue"), meta: { section: "marks", title: "Grades" } },
	{ path: "/faculty-portal/venue-booking", name: "venue-booking", component: () => import("../pages/VenueBooking.vue"), meta: { section: "venue_booking", title: "Venue Booking" } },
	{ path: "/faculty-portal/support", name: "support", component: () => import("../pages/Helpdesk.vue"), meta: { section: "support", title: "Helpdesk" } },
	{ path: "/faculty-portal/profile", name: "profile", component: () => import("../pages/Profile.vue"), meta: { title: "My Profile" } },
	{ path: "/faculty-portal/settings", name: "settings", component: () => import("../pages/Settings.vue"), meta: { title: "Settings" } },
	// Old links (/faculty-portal/index, the removed course-offerings page, a mistyped page) land on the home page
	// Portal notifications (shared with the other portals: src/shared/notifications)
	{
		path: "/faculty-portal/notifications",
		name: "notifications",
		component: () => import("../../shared/notifications/NotificationCentre.vue"),
		props: { portal: "faculty", settingsRoute: { name: "notification-settings" } },
		meta: { title: "Notifications" },
	},
	{
		path: "/faculty-portal/notifications/settings",
		name: "notification-settings",
		component: () => import("../../shared/notifications/NotificationSettingsPage.vue"),
		props: () => ({ portal: "faculty", user: session.user.email, appName: "Faculty Portal", centreRoute: { name: "notifications" } }),
		meta: { title: "Notification settings" },
	},
	{ path: "/faculty-portal/course-offerings", redirect: (to) => ({ name: "my-classes", query: to.query }) },
	{ path: "/faculty-portal/:rest(.*)*", redirect: () => ({ name: "dashboard" }) },
];

export const router = createRouter({
	history: createWebHistory("/"),
	routes,
	scrollBehavior: (to, from, saved) => saved || (to.path === from.path ? undefined : { top: 0 }),
});
reloadOnStaleChunks(router); // a deploy deleted the page file: load it in full

/** The first section switched on (the home page when the Dashboard is off). */
export function firstSection() {
	return routes.find((r) => r.meta?.section && session.menu[r.meta.section])?.name || "dashboard";
}

router.beforeEach((to) => {
	if (session.notAFaculty) return true; // App.vue shows the "Not a Faculty Account" screen
	const section = to.meta.section;
	if (section && !session.menu[section]) return { name: firstSection() };
	return true;
});

router.afterEach((to) => setTitle(to.meta.title, session.settings));
