import { createApp } from "vue";
import { frappeRequest, setConfig } from "frappe-ui";
import CalendarImpactDialog from "./CalendarImpactDialog.vue";
import "./index.css";

// frappe-ui's injection key for where overlays teleport (registered globally).
const portalTargetKey = Symbol.for("frappe-ui:portal-target");

/**
 * Open the Time Table check of an Institutional Calendar entry on its desk form
 * (institutional_calendar.js).
 *
 * @param {{ api: string, data: object, onClose?: (changed: number) => void }} options
 *   session_impact module, its get_calendar_impact() result, and what to do
 *   once the dialog closes (changed: how many classes were changed)
 */
export function open({ api, data, onClose }) {
	// frappe-ui's fetcher reads the CSRF token from window.csrf_token.
	if (window.frappe?.csrf_token) window.csrf_token = window.frappe.csrf_token;
	setConfig("resourceFetcher", frappeRequest);

	// The dialog and its popovers render here, inside the CSS scope.
	const host = document.createElement("div");
	host.className = "slcm-fui slcm-calendar-impact";
	document.body.appendChild(host);

	const app = createApp(CalendarImpactDialog, {
		api,
		initial: data,
		onClosed: (changed) => {
			app.unmount();
			host.remove();
			onClose?.(changed);
		},
	});
	app.provide(portalTargetKey, host);
	app.mount(host);
	return app;
}
