import { createApp } from "vue";
import { frappeRequest, setConfig } from "frappe-ui";
import App from "./App.vue";
import "./index.css";

// frappe-ui's injection key for where overlays teleport (registered globally).
const portalTargetKey = Symbol.for("frappe-ui:portal-target");

/**
 * Mount the Time Table page inside its desk page.
 *
 * @param {HTMLElement} el  page root (carries the `slcm-fui` scope class)
 * @param {{ api: string, boot: object, actions: object }} options
 *   server method prefix, get_bootstrap() result, and the desk dialogs
 *   (timetable.js `deskActions`) for creating and changing sessions
 * @returns {{ app: object, showCreated: (created: object) => void }}
 *   the Vue app, and a call that shows only the sessions just created
 *   (App.vue showCreated)
 */
export function mount(el, { api, boot, actions }) {
	// frappe-ui's fetcher reads the CSRF token from window.csrf_token.
	if (window.frappe?.csrf_token) window.csrf_token = window.frappe.csrf_token;
	setConfig("resourceFetcher", frappeRequest);

	// Menus and popovers teleport here, so they stay inside the CSS scope.
	let portal = document.querySelector(".slcm-fui-portal");
	if (!portal) {
		portal = document.createElement("div");
		portal.className = "slcm-fui slcm-fui-portal";
		document.body.appendChild(portal);
	}

	const app = createApp(App, { api, boot, actions });
	app.provide(portalTargetKey, portal);
	const root = app.mount(el);
	return { app, showCreated: (created) => root.showCreated(created) };
}
