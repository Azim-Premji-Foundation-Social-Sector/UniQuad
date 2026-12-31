// Cross-page state: the signed-in parent, their wards, the active ward, the portal settings and
// the navbar alerts. Seeded from the boot data the page carries (www/parent-portal.py), refreshed
// from the server when the parent switches ward. (A plain reactive store: the app has a single
// piece of shared state, so Pinia isn't needed.)
import { computed, reactive } from "vue";
import { parentPortalApi } from "../services/parentPortal";

function readBoot() {
	try {
		return JSON.parse(document.getElementById("pp-boot")?.textContent || "{}");
	} catch {
		return {};
	}
}

const boot = readBoot();

export const session = reactive({
	user: boot.user || { full_name: "", initial: "P", email: "" },
	settings: boot.settings || {},
	menu: boot.menu || {},
	notAParent: !!boot.not_a_parent,
	isPreview: !!boot.is_preview,
	previewNotice: boot.preview_notice || "",
	previewStudents: boot.preview_students || [],
	wards: boot.wards || [],
	activeWard: boot.active_ward || "",
	ward: boot.ward || null,
	alerts: boot.alerts || { attendance: [], threshold: 75 },
	// View as Parent (slcm.parent_portal.view_as): { parent_name, relation, email, viewer } when a
	// desk user is looking at this parent's portal, else null. Fixed for the page's life.
	viewAs: boot.view_as || null,
	// The ward being loaded while switching (pages hide the old ward's data meanwhile)
	switchingTo: "",
});

/** The first section the settings leave switched on (the home page when Dashboard is off). */
export const firstSection = computed(() => ["dashboard", "attendance", "results", "fees"].find((k) => session.menu[k]) || "");

function apply(b) {
	session.user = b.user || session.user;
	session.settings = b.settings || session.settings;
	session.menu = b.menu || session.menu;
	session.notAParent = !!b.not_a_parent;
	session.isPreview = !!b.is_preview;
	session.previewNotice = b.preview_notice || "";
	session.previewStudents = b.preview_students || [];
	session.wards = b.wards || [];
	session.ward = b.ward || null;
	session.alerts = b.alerts || { attendance: [], threshold: 75 };
	session.activeWard = b.active_ward || "";
}

/**
 * Make `ward` the active student. Resolves with the ward the server settled on (it falls back to
 * the parent's first ward for an id that isn't theirs). The last call wins when clicked quickly.
 */
let seq = 0;
export async function switchWard(ward) {
	if (!ward || ward === session.activeWard) return session.activeWard;
	const mine = ++seq;
	session.switchingTo = ward;
	try {
		const b = await parentPortalApi.boot(ward);
		if (mine === seq) apply(b);
		return session.activeWard;
	} finally {
		if (mine === seq) session.switchingTo = "";
	}
}
