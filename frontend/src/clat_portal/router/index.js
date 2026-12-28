// /clat-admission/<tab>: one route per step. Login is not a route: App.vue shows it while there
// is no session (the server checks the token on every call; this is only navigation).
import { createRouter, createWebHistory } from "vue-router";
import { reloadOnStaleChunks } from "../../shared/staleChunks";
import { defaultTab, TAB_PATHS, tabList } from "../composables/useTabs";
import { portal } from "../stores/portal";

const pages = {
	overview: () => import("../pages/OverviewPage.vue"),
	form: () => import("../pages/FormPage.vue"),
	documents: () => import("../pages/DocumentsPage.vue"),
	submit: () => import("../pages/SubmitPage.vue"),
	interview: () => import("../pages/InterviewPage.vue"),
	fee: () => import("../pages/FeePage.vue"),
	reporting: () => import("../pages/ReportingPage.vue"),
	xii: () => import("../pages/ClassXiiPage.vue"),
	undertakings: () => import("../pages/UndertakingsPage.vue"),
	requests: () => import("../pages/ChangeRequestsPage.vue"),
	helpdesk: () => import("../pages/HelpdeskPage.vue"),
};

// Old links opened a tab by hash (/clat-admission#documents): move them to the path.
// The Help tab is now part of Helpdesk.
const hash = window.location.hash.replace("#", "");
const hashPath = hash === "help" ? TAB_PATHS.helpdesk : TAB_PATHS[hash];
if (hashPath) history.replaceState(null, "", `/clat-admission/${hashPath}`);

export const router = createRouter({
	history: createWebHistory("/clat-admission/"),
	routes: [
		{ path: "/", name: "home", component: { render: () => null } },
		...Object.entries(TAB_PATHS).map(([key, path]) =>
			// /helpdesk/new: raise a ticket; /helpdesk/<ticket>: one ticket (the link in the office's reply mails)
			key === "helpdesk"
				? { path: `/${path}/:ticket?`, name: key, component: pages[key], props: true }
				: { path: `/${path}`, name: key, component: pages[key] },
		),
		{ path: "/help", redirect: { name: "helpdesk" } }, // the old Help tab, now inside Helpdesk
		{ path: "/:pathMatch(.*)*", redirect: "/" },
	],
	scrollBehavior: () => ({ top: 0 }),
});
reloadOnStaleChunks(router); // a deploy deleted the page file: load it in full

// Once the record is loaded: "/" and steps the candidate doesn't have open the right step.
router.beforeEach((to) => {
	const s = portal.state;
	if (!s) return true;
	const keys = tabList(s).map((t) => t.key);
	if (!keys.includes(to.name)) return { name: defaultTab(s), replace: true };
	return true;
});

/** After the record (re)loads: move off "/" or a step the candidate doesn't have. */
export function ensureAllowedRoute() {
	const s = portal.state;
	const name = router.currentRoute.value.name;
	if (s && !tabList(s).some((t) => t.key === name)) router.replace({ name: defaultTab(s) });
}
