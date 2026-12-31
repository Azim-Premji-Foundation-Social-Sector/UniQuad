// Checks the new date of each session to move as soon as it is set
// (session_batch.check_reschedule) and says whether the session can move.
// Used by Swap in Delete / Swap Sessions and by Reschedule in the
// Institutional Calendar check.

import { reactive, watch } from "vue";
import { frappeRequest } from "frappe-ui";
import { BATCH_API } from "./batchRunner.js";
import { errorText } from "./sessionLoader.js";
import { formatDay } from "./sessions.js";

/** Sessions per check (the server takes at most 25). */
const CHECK_BATCH = 25;

/**
 * items: a computed list of { name, date } to check.
 * Returns { moveState, clear }.
 */
export function useMoveChecks(items) {
	const checks = reactive({}); // name -> { date, pending, status, note }
	let timer = null;

	watch(items, () => {
		clearTimeout(timer);
		timer = setTimeout(runChecks, 250);
	});

	async function runChecks() {
		const todo = items.value.filter((i) => checks[i.name]?.date !== i.date);
		for (const i of todo) checks[i.name] = { date: i.date, pending: true };
		for (let n = 0; n < todo.length; n += CHECK_BATCH) {
			const batch = todo.slice(n, n + CHECK_BATCH);
			let results;
			try {
				results = await frappeRequest({ url: `${BATCH_API}.check_reschedule`, method: "POST", params: { items: JSON.stringify(batch) } });
			} catch (e) {
				results = batch.map((i) => ({ ...i, ok: false, status: "error", note: errorText(e) }));
			}
			// A date changed again meanwhile has its own check on the way
			for (const r of results) if (checks[r.name]?.date === r.date) checks[r.name] = { ...r, pending: false };
		}
	}

	/** { ready, tone, label, icon, spin } of moving the session to date. */
	function moveState(name, date) {
		if (!date) return { ready: false, tone: "amber", label: "Choose the new date", icon: "lucide-calendar" };
		const c = checks[name];
		if (!c || c.date !== date || c.pending) return { ready: false, tone: "blue", label: "Checking the new date…", icon: "lucide-loader-circle", spin: true };
		if (c.status === "ok") return { ready: true, tone: "green", label: `Free on ${formatDay(date)}`, icon: "lucide-circle-check" };
		if (c.status === "faculty_warn") return { ready: true, tone: "amber", label: `${c.note}. It moves anyway.`, icon: "lucide-triangle-alert" };
		return { ready: false, tone: "red", label: c.note || "Not free on this date", icon: "lucide-circle-x" };
	}

	function clear() {
		Object.keys(checks).forEach((k) => delete checks[k]);
	}

	return { moveState, clear };
}

/** The notice over a plan: rows that need attention, else rows being checked. */
export function planNotice(states, word, fix = "choose another date or action") {
	const many = (n) => `${n} ${n === 1 ? word : `${word}${word.endsWith("s") ? "es" : "s"}`}`;
	const blocked = states.filter((s) => !s.ready && !s.spin).length;
	if (blocked) return { theme: "amber", title: `${many(blocked)} need attention: ${fix}, or untick ${blocked === 1 ? "it" : "them"}.` };
	const waiting = states.filter((s) => s.spin).length;
	if (waiting) return { theme: "gray", title: `Checking ${many(waiting)}…` };
	return null;
}
