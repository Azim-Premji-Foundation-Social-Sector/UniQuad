// "Sync to Google Calendar": adds the faculty member (by their official or personal email) as an
// attendee of every upcoming class, two Time Table entries per request so the progress is shown.
import { reactive } from "vue";
import { dashboardApi } from "../services/dashboard";

const BATCH = 2;

export function useCalendarSync() {
	const state = reactive({ running: false, done: 0, total: 0, status: "", result: null });

	function onUnload(e) {
		e.preventDefault();
		e.returnValue = "";
	}

	async function run(email) {
		state.running = true;
		state.done = 0;
		state.total = 0;
		state.result = null;
		state.status = "Finding your upcoming classes…";
		window.addEventListener("beforeunload", onUnload);
		let synced = 0;
		let failed = 0;
		let firstError = "";
		try {
			const { names = [] } = await dashboardApi.syncClasses();
			state.total = names.length;
			if (!names.length) {
				state.result = { tone: "info", message: "No upcoming sessions to sync." };
				return;
			}
			state.status = "Sending calendar invites…";
			for (let i = 0; i < names.length; i += BATCH) {
				const batch = names.slice(i, i + BATCH);
				try {
					const r = await dashboardApi.syncBatch(email, batch);
					synced += r.synced || 0;
					failed += r.failed || 0;
					firstError = firstError || r.error || "";
				} catch (err) {
					failed += batch.length;
					firstError = firstError || err.message;
				}
				state.done = Math.min(names.length, i + batch.length);
			}
			if (!failed) state.result = { tone: "success", message: `Calendar invites sent for ${synced} class(es) to ${email}.` };
			else if (synced)
				state.result = { tone: "warning", message: `Invites sent for ${synced} class(es); ${failed} could not be synced.${firstError ? " " + firstError : ""}` };
			else state.result = { tone: "danger", message: `Couldn't sync your classes.${firstError ? " " + firstError : ""}` };
		} catch (err) {
			state.result = { tone: "danger", message: err.message || "Couldn't sync your classes." };
		} finally {
			state.running = false;
			window.removeEventListener("beforeunload", onUnload);
		}
	}

	return { state, run };
}
