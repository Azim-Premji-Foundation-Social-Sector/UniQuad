// Routes of /parent-portal. Same URLs as the old server-rendered portal, so bookmarks, emails,
// the login landing page and the payment gateway's return address (/parent-portal/fees?ward=…)
// keep working. Every URL carries ?ward=<student> like before.
import { createRouter, createWebHistory } from "vue-router";
import { reloadOnStaleChunks } from "../../shared/staleChunks";
import { firstSection, session } from "../stores/session";
import { setTitle } from "../utils/theme";

const routes = [
	{ path: "/parent-portal", name: "dashboard", component: () => import("../pages/Dashboard.vue"), meta: { section: "dashboard", title: "Dashboard" } },
	{ path: "/parent-portal/attendance", name: "attendance", component: () => import("../pages/Attendance.vue"), meta: { section: "attendance", title: "Attendance" } },
	{ path: "/parent-portal/entry-exit", name: "swipes", component: () => import("../pages/Swipes.vue"), meta: { section: "dashboard", title: "Entry / exit" } },
	{ path: "/parent-portal/results", name: "results", component: () => import("../pages/Results.vue"), meta: { section: "results", title: "Grades" } },
	{ path: "/parent-portal/fees", name: "fees", component: () => import("../pages/Fees.vue"), meta: { section: "fees", title: "Fees & Payments" } },
	// Portal notifications (shared with the other portals: src/shared/notifications)
	{
		path: "/parent-portal/notifications",
		name: "notifications",
		component: () => import("../../shared/notifications/NotificationCentre.vue"),
		props: { portal: "parent", settingsRoute: { name: "notification-settings" } },
		meta: { title: "Notifications" },
	},
	{
		path: "/parent-portal/notifications/settings",
		name: "notification-settings",
		component: () => import("../../shared/notifications/NotificationSettingsPage.vue"),
		props: () => ({ portal: "parent", user: session.user.email, appName: "Parent Portal", centreRoute: { name: "notifications" } }),
		meta: { title: "Notification settings" },
	},
	{ path: "/parent-portal/unavailable", name: "unavailable", component: () => import("../pages/Unavailable.vue"), meta: { title: "Parent Portal" } },
	// Old links (/parent-portal/index, a mistyped page) land on the home page
	{ path: "/parent-portal/:rest(.*)*", redirect: (to) => ({ name: "dashboard", query: to.query }) },
];

export const router = createRouter({
	history: createWebHistory("/"),
	routes,
	scrollBehavior: () => ({ top: 0 }),
});
reloadOnStaleChunks(router); // a deploy deleted the page file: load it in full

router.beforeEach((to) => {
	if (session.notAParent) return true; // App.vue shows the "Not a Parent Account" screen

	// A section switched off in Parent Portal Settings: go to the first one still on
	const section = to.meta.section;
	if (section && !session.menu[section]) {
		const home = firstSection.value;
		return home ? { name: home, query: to.query } : { name: "unavailable" };
	}

	// Keep the active ward in the address (switching ward is handled by the layout)
	if (!to.query.ward && session.activeWard && to.name !== "unavailable") {
		return { path: to.path, hash: to.hash, query: { ...to.query, ward: session.activeWard }, replace: true };
	}
	return true;
});

router.afterEach((to) => setTitle(to.meta.title, session.settings));
