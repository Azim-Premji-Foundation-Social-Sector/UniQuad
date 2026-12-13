// /faculty-portal: the Faculty Portal (Vue + frappe-ui). Rendered by slcm/www/faculty-portal.html,
// which carries the boot data (#fp-boot) and the CSRF token (window.csrf_token).
import { createApp } from "vue";
import App from "./App.vue";
import { router } from "./router";
import { session } from "./stores/session";
import { applyTheme } from "./utils/theme";
import { configurePWA } from "../shared/pwa";
import "./index.css";
import "../shared/notifications/notifications.css";

configurePWA("faculty");
applyTheme(session.settings);

createApp(App).use(router).mount("#faculty-portal");
