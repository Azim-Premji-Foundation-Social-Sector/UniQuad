// A create request with live progress: the server publishes
// time_table_bulk_progress ("Scheduling", done, total) after each session it
// inserts (slot_schedule.SlotSchedule.create).

import { onBeforeUnmount, reactive } from "vue";
import { onBulkProgress } from "./desk.js";
import { errorText } from "./api.js";

const PROGRESS_LABEL = "Scheduling";

export function useCreateRun() {
	const state = reactive({ running: false, done: 0, total: 0, percent: 0, elapsed: 0, error: "" });
	let clock = null;
	let stop = () => {};

	/** Runs request(); resolves to its result, or null when it failed (state.error says why). */
	async function run(request) {
		Object.assign(state, { running: true, done: 0, total: 0, percent: 0, elapsed: 0, error: "" });
		const started = Date.now();
		clock = setInterval(() => (state.elapsed = Math.floor((Date.now() - started) / 1000)), 1000);
		stop = onBulkProgress((p) => {
			if (p.label !== PROGRESS_LABEL || !p.total) return;
			state.done = p.done;
			state.total = p.total;
			// Never step back; 100% only once the request has returned
			state.percent = Math.max(state.percent, Math.min(99, Math.round((p.done / p.total) * 100)));
		});
		try {
			const result = await request();
			state.percent = 100;
			return result;
		} catch (e) {
			state.error = errorText(e);
			return null;
		} finally {
			finish();
		}
	}

	function finish() {
		clearInterval(clock);
		stop();
		state.running = false;
	}

	onBeforeUnmount(finish);
	return { state, run };
}
