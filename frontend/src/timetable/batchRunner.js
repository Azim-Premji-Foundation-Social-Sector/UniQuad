// Runs a server action over many sessions a few at a time, so the dialog can
// show live progress and stop between calls. Used by Delete Sessions and the
// Institutional Calendar check. The server handles each session on its own
// (slcm/slcm/doctype/time_table/session_batch.py): one that fails is reported
// and the rest go on.

import { reactive } from "vue";
import { frappeRequest } from "frappe-ui";
import { errorText } from "./sessionLoader.js";

/** Server module of the batch actions. */
export const BATCH_API = "slcm.slcm.doctype.time_table.session_batch";
/** Sessions per call (the server takes at most 25). */
const BATCH_SIZE = 5;

/**
 * Returns { state, run, stop }.
 * state: running, stopping, stopped, done, total, current (names being sent),
 * results (name -> { ok, message }), error (a call itself failed: network or server).
 */
export function useBatchRunner() {
	const state = reactive({
		running: false,
		stopping: false,
		stopped: false,
		done: 0,
		total: 0,
		current: [],
		results: {},
		error: "",
	});

	/** Send items ({ name, ... }) to method in batches; resolves with state.results. */
	async function run(method, key, items) {
		Object.assign(state, { running: true, stopping: false, stopped: false, done: 0, total: items.length, current: [], results: {}, error: "" });
		try {
			for (let i = 0; i < items.length; i += BATCH_SIZE) {
				if (state.stopping) {
					state.stopped = true;
					break;
				}
				const batch = items.slice(i, i + BATCH_SIZE);
				state.current = batch.map((item) => item.name);
				const rows = await frappeRequest({
					url: `${BATCH_API}.${method}`,
					method: "POST",
					params: { [key]: JSON.stringify(batch) },
				});
				for (const r of rows || []) state.results[r.name] = r;
				state.done += batch.length;
			}
		} catch (e) {
			state.error = errorText(e) || "The server could not be reached.";
		} finally {
			state.running = false;
			state.stopping = false;
			state.current = [];
		}
		return state.results;
	}

	/** Stop after the call in progress. */
	function stop() {
		if (state.running) state.stopping = true;
	}

	return { state, run, stop };
}

/** Counts of a finished run: { ok, failed, skipped } over the items sent. */
export function tally(state, names) {
	let ok = 0;
	let failed = 0;
	for (const n of names) {
		const r = state.results[n];
		if (!r) continue;
		if (r.ok) ok++;
		else failed++;
	}
	return { ok, failed, skipped: names.length - ok - failed };
}

/** A session's live status in a run, for SessionPickList's statusOf.
 * doneLabel: what a success is called ("Deleted"). */
export function runStatus(state, name, doneLabel) {
	const r = state.results[name];
	if (r?.ok) return { tone: "green", label: doneLabel, icon: "lucide-circle-check" };
	if (r) return { tone: "red", label: r.message || "Failed", icon: "lucide-circle-x" };
	if (state.current.includes(name)) return { tone: "blue", label: "Working…", icon: "lucide-loader-circle", spin: true };
	if (state.running) return { tone: "gray", label: "Waiting", icon: "lucide-clock" };
	if (state.total) return { tone: "gray", label: "Not done", icon: "lucide-circle-minus" };
	return null;
}
