// /clat-office: the CLAT staff app (Admissions Office, verifiers). Rendered by
// slcm/www/clat-office.html (slcm/www/clat_office.py), which carries the CSRF token.
import { createApp } from "vue";
import App from "./App.vue";
import { router } from "./router";
import "../clat_portal/index.css";
import "./office.css";

createApp(App).use(router).mount("#clat-office");
