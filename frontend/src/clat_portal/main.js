// /clat-admission: the CLAT candidate portal (Vue + frappe-ui). Rendered by
// slcm/www/clat-admission/index.html, which carries the boot data (#clat-boot).
import { createApp } from "vue";
import App from "./App.vue";
import { router } from "./router";
import "./index.css";

createApp(App).use(router).mount("#clat-portal");
