// Routes of /student-portal. Same URLs as the old server-rendered portal, so bookmarks, e-mails,
// notification links, deep links (?course=, ?ticket=, ?new=1) and the payment gateways' return
// addresses (?payment_ref=) keep working.
import { createRouter, createWebHistory } from "vue-router";
import { reloadOnStaleChunks } from "../../shared/staleChunks";
import { session } from "../stores/session";
import { setTitle } from "../utils/theme";

const P = "/student-portal";
const page = (path, name, load, section, title) => ({ path: `${P}${path}`, name, component: load, meta: { section, title } });

const routes = [
	page("", "dashboard", () => import("../pages/Dashboard.vue"), "dashboard", "Dashboard"),
	page("/announcements", "announcements", () => import("../pages/Announcements.vue"), "announcements", "Announcements"),
	// Academics
	page("/courses", "courses", () => import("../pages/Courses.vue"), "courses", "Courses"),
	page("/attendance", "attendance", () => import("../pages/Attendance.vue"), "attendance", "Attendance"),
	page("/timetable", "timetable", () => import("../pages/Timetable.vue"), "timetable", "Timetable"),
	page("/enrollment", "enrollment", () => import("../pages/Enrollment.vue"), "enrollment", "Enrolment"),
	// Examinations
	page("/exam-timetable", "exam-timetable", () => import("../pages/ExamTimetable.vue"), "exam_timetable", "Exam Timetable"),
	page("/exam-schedule", "exam-schedule", () => import("../pages/ExamSchedule.vue"), "exam_schedule", "Assessment Schedule"),
	page("/results", "results", () => import("../pages/Results.vue"), "results", "Grades"),
	page("/grade-appeal", "grade-appeal", () => import("../pages/GradeAppeal.vue"), "grade_appeal", "Grade Appeal"),
	page("/re-exam", "re-exam", () => import("../pages/ReExam.vue"), "re_exam", "Re-Exam Application"),
	// Fees
	page("/fees", "fees", () => import("../pages/Fees.vue"), "fees", "Fees & Payments"),
	page("/fee-certificate", "fee-certificate", () => import("../pages/FeeCertificate.vue"), "fee_certificate", "Fee Certificate"),
	page("/transcript-request", "transcript-request", () => import("../pages/TranscriptRequest.vue"), "transcript_request", "Transcript Requests"),
	// Services
	page("/support", "support", () => import("../pages/Helpdesk.vue"), "support", "Helpdesk"),
	page("/hostel", "hostel", () => import("../pages/Hostel.vue"), "hostel", "Hostel Management"),
	page("/venue-booking", "venue-booking", () => import("../pages/VenueBooking.vue"), "venue_booking", "Venue Booking"),
	page("/placement", "placement", () => import("../pages/Placement.vue"), "placement", "Placements"),
	page("/documents", "documents", () => import("../pages/Documents.vue"), "documents", "Documents"),
	page("/leave-request", "leave-request", () => import("../pages/LeaveRequest.vue"), "leave_request", "Leave Requests"),
	page("/profile", "profile", () => import("../pages/Profile.vue"), "profile", "My Profile"),
	// Portal notifications (shared with the other portals: src/shared/notifications)
	{
		path: `${P}/notifications`,
		name: "notifications",
		component: () => import("../../shared/notifications/NotificationCentre.vue"),
		props: { portal: "student", settingsRoute: { name: "notification-settings" } },
		meta: { title: "Notifications" },
	},
	{
		path: `${P}/notifications/settings`,
		name: "notification-settings",
		component: () => import("../../shared/notifications/NotificationSettingsPage.vue"),
		props: () => ({ portal: "student", user: session.user.email, appName: "Student Portal", centreRoute: { name: "notifications" } }),
		meta: { title: "Notification settings" },
	},
	// Old addresses: /student-portal/index, /student-portal/helpdesk, a mistyped page
	{ path: `${P}/index`, redirect: (to) => ({ name: "dashboard", query: to.query }) },
	{ path: `${P}/helpdesk`, redirect: (to) => ({ name: "support", query: to.query }) },
	{ path: `${P}/:rest(.*)*`, redirect: () => ({ name: firstSection() }) },
];

export const router = createRouter({
	history: createWebHistory("/"),
	routes,
	scrollBehavior: (to, from, saved) => saved || (to.path === from.path ? undefined : { top: 0 }),
});
reloadOnStaleChunks(router); // a deploy deleted the page file: load it in full

/** The first page switched on (the home page when the Dashboard is off). */
export function firstSection() {
	return routes.find((r) => r.meta?.section && session.menu[r.meta.section])?.name || "notifications";
}

router.beforeEach((to) => {
	if (session.notAStudent) return true; // App.vue shows the "Not a Student Account" screen
	const section = to.meta.section;
	if (section && !session.menu[section]) {
		const home = firstSection();
		return to.name === home ? true : { name: home };
	}
	return true;
});

router.afterEach((to) => setTitle(to.meta.title, session.settings));
