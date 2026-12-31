// Cross-page state: the signed-in faculty member, the portal settings (with their own
// preferences merged in by the server), the menu, and the navbar notifications. Seeded from the
// boot data the page carries (www/faculty_portal.py). A plain reactive store: the app has a single
// piece of shared state, so Pinia isn't needed.
import { reactive } from "vue";

function readBoot() {
	try {
		return JSON.parse(document.getElementById("fp-boot")?.textContent || "{}");
	} catch {
		return {};
	}
}

const boot = readBoot();

export const session = reactive({
	user: boot.user || { full_name: "", initial: "F", email: "" },
	faculty: boot.faculty || null,
	settings: boot.settings || {},
	menu: boot.menu || {},
	notAFaculty: !!boot.not_a_faculty,
	// An administrator with no Faculty record of their own sees a faculty member's portal
	isPreview: !!boot.is_preview,
	// Administrator and no Faculty records at all: the setup screen
	noFacultyRecords: !!boot.no_faculty_records,
	// View as Faculty: { faculty_name, faculty_id, viewer } when a desk user is viewing this portal
	viewAs: boot.view_as || null,
	prefs: boot.prefs || {},
	// /helpdesk/tickets for Helpdesk agents, /helpdesk/my-tickets for everyone else
	helpdeskPath: boot.helpdesk_path || "",
	// Navbar bell (slcm.api.faculty_portal.get_faculty_notifications), loaded after first paint
	notifications: { items: [], count: 0, urgent: 0, pendingSessions: 0, loaded: false },
});

/** Merge a fresh boot (after saving preferences) without reloading the page. */
export function applyBoot(b) {
	session.user = b.user || session.user;
	session.faculty = b.faculty || session.faculty;
	session.settings = b.settings || session.settings;
	session.menu = b.menu || session.menu;
	session.prefs = b.prefs || session.prefs;
}
