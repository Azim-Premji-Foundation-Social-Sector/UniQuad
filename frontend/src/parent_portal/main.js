// /parent-portal: the Parent Portal (Vue + frappe-ui). Rendered by slcm/www/parent-portal.html,
// which carries the boot data (#pp-boot) and the CSRF token (window.csrf_token).
import { createApp } from "vue";
import App from "./App.vue";
import { router } from "./router";
import { session } from "./stores/session";
import { applyTheme } from "./utils/theme";
import { attention } from "./composables/useAttention";
import { ATTENTION_KEY } from "../shared/notifications/attention";
import "./index.css";
import "../shared/notifications/notifications.css";
import "../shared/view_as.css";

applyTheme(session.settings);

createApp(App).use(router).provide(ATTENTION_KEY, attention).mount("#parent-portal");
