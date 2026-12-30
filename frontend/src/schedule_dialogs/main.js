import { createApp, h } from "vue";
import { FrappeUIProvider, frappeRequest, setConfig } from "frappe-ui";
import CombineClassDialog from "./CombineClassDialog.vue";
import TimeTableCreationDialog from "./TimeTableCreationDialog.vue";
import "./index.css";

// frappe-ui's injection key for where overlays teleport (registered globally).
const portalTargetKey = Symbol.for("frappe-ui:portal-target");

const DIALOGS = {
	time_table: TimeTableCreationDialog,
	combine_class: CombineClassDialog,
};

/**
 * Open a scheduling dialog over a desk page (bulk_time_table_dialog.js).
 *
 * @param {"time_table" | "combine_class"} kind
 * @param {{ classNames?: string[], onDone?: (result: object) => void, onClosed?: () => void }} options
 *   classNames: classes ticked in the list. onDone: runs once sessions are
 *   created. onClosed: runs after the dialog has closed and unmounted.
 */
export function open(kind, { classNames = [], onDone, onClosed } = {}) {
	const Dialog = DIALOGS[kind];
	if (!Dialog) throw new Error(`Unknown dialog: ${kind}`);

	// frappe-ui's fetcher reads the CSRF token from window.csrf_token.
	if (window.frappe?.csrf_token) window.csrf_token = window.frappe.csrf_token;
	setConfig("resourceFetcher", frappeRequest);

	// The dialog, its popovers and toasts render here, inside the CSS scope.
	const host = document.createElement("div");
	host.className = "slcm-fui slcm-schedule-dialogs";
	document.body.appendChild(host);

	const app = createApp({
		render: () =>
			h(FrappeUIProvider, null, () =>
				h(Dialog, {
					classNames,
					onDone: (result) => onDone?.(result),
					onClosed: () => {
						app.unmount();
						host.remove();
						onClosed?.();
					},
				}),
			),
	});
	app.provide(portalTargetKey, host);
	app.mount(host);
	return app;
}
