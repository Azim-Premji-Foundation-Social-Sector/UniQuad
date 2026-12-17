// Cross-page state: the signed-in student, the portal settings, the menu, and the bell's
// "Needs attention" items. Seeded from the boot data the page carries (www/student_portal.py).
// A plain reactive store: the app has a single piece of shared state, so Pinia isn't needed.
import { reactive } from "vue";

function readBoot() {
	try {
		return JSON.parse(document.getElementById("sp-boot")?.textContent || "{}");
	} catch {
		return {};
	}
}

const boot = readBoot();

export const session = reactive({
	user: boot.user || { full_name: "", initial: "S", email: "" },
	// { name, full_name, student_id, photo, programme, department, batch, current_term,
	//   year_of_study, academic_year, status, is_hosteller }
	student: boot.student || null,
	settings: boot.settings || {},
	// page key -> on/off (Student Portal Settings > Navigation Menus); the server refuses a page's
	// API when it is off
	menu: boot.menu || {},
	notAStudent: !!boot.not_a_student,
	// /helpdesk/tickets for Helpdesk agents, /helpdesk/my-tickets for everyone else
	helpdeskPath: boot.helpdesk_path || "",
	// View as Student (slcm.student_portal.view_as): { student, student_name, student_id, viewer }
	// when a desk user is looking at this student's portal, else null
	viewAs: boot.view_as || null,
	// Bell "Needs attention" (slcm.api.student_portal_app.get_attention), loaded after first paint
	attention: { items: [], count: 0, urgent: 0, loaded: false, error: false },
});

/** Merge a fresh boot (e.g. after the profile photo changes) without reloading the page. */
export function applyBoot(b) {
	session.user = b.user || session.user;
	session.student = b.student || session.student;
	session.settings = b.settings || session.settings;
	session.menu = b.menu || session.menu;
}
