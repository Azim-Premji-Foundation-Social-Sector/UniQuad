// /clat-office/...: the staff pages. Access is checked by the server on every call (the host page
// already refuses users without CLAT access); hiding a button here is only UX.
import { createRouter, createWebHistory } from "vue-router";
import { reloadOnStaleChunks } from "../../shared/staleChunks";

export const router = createRouter({
	history: createWebHistory("/clat-office/"),
	routes: [
		{ path: "/", name: "dashboard", component: () => import("../pages/DashboardPage.vue") },
		{ path: "/candidates", name: "candidates", component: () => import("../pages/CandidatesPage.vue") },
		{ path: "/candidates/:name", name: "candidate", component: () => import("../pages/CandidatePage.vue"), props: true },
		{ path: "/rounds", name: "rounds", component: () => import("../pages/RoundsPage.vue") },
		{ path: "/rounds/:name", name: "round", component: () => import("../pages/RoundPage.vue"), props: true },
		{ path: "/offline-approval", name: "offline-approval", component: () => import("../pages/OfflineApprovalPage.vue") },
		{ path: "/helpdesk", name: "helpdesk", component: () => import("../pages/HelpdeskPage.vue") },
		{ path: "/change-requests", name: "change-requests", component: () => import("../pages/ChangeRequestsPage.vue") },
		{ path: "/settings", name: "settings", component: () => import("../pages/SettingsPage.vue") },
		{ path: "/reports", name: "reports", component: () => import("../pages/ReportsPage.vue") },
		{ path: "/reports/:slug", name: "report", component: () => import("../pages/ReportPage.vue"), props: true },
		{ path: "/records/:recordKey", name: "records", component: () => import("../pages/RecordListPage.vue"), props: true },
		{ path: "/records/:recordKey/:name", name: "record", component: () => import("../pages/RecordPage.vue"), props: true },
		{ path: "/:pathMatch(.*)*", redirect: "/" },
	],
	scrollBehavior: (to, from, saved) => saved || { top: 0 },
});
reloadOnStaleChunks(router); // a deploy deleted the page file: load it in full
