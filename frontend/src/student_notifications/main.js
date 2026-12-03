// Push notification settings inside the server-rendered Student Portal page
// /student-portal/notifications (www/student-portal/notifications.html). The same component the
// Parent and Faculty portals use (src/shared/notifications/PushSettings.vue). Its CSS is scoped
// to `.slcm-fui` (postcss-scope.js), so the rest of the Jinja page is untouched.
import { createApp } from "vue";
import PushSettings from "../shared/notifications/PushSettings.vue";
import "./index.css";
import "../shared/notifications/notifications.css";

const host = document.getElementById("sp-push-settings");
const root = host?.querySelector(".slcm-fui");
if (host && root) {
	// The student portal's dark mode is a body class; frappe-ui reads data-theme on an ancestor
	const syncTheme = () => host.setAttribute("data-theme", document.body.classList.contains("sp-dark") ? "dark" : "light");
	syncTheme();
	new MutationObserver(syncTheme).observe(document.body, { attributes: true, attributeFilter: ["class"] });

	createApp(PushSettings, { portal: "student", user: host.dataset.user || "", appName: "Student Portal" }).mount(root);
}
