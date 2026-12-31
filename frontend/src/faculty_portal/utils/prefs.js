// The personal settings a faculty member may change (Faculty Portal Settings > Self-Service
// Permissions). Theme and accent colour are no longer offered, so allow_theme_override doesn't count.
import { session } from "../stores/session";

const GATES = ["allow_font_size_override", "allow_density_override", "allow_dashboard_customization"];

export function hasPreferences() {
	const gates = session.prefs?.gates || {};
	return GATES.some((g) => gates[g]);
}
