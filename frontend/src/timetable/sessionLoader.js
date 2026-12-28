// Loads the Time Table page's sessions a few weeks at a time: the dates on
// screen first, then the weeks either side in the background. A term can hold
// thousands of sessions; reading them all before showing one week froze the
// page. The term's totals come from a separate count, so the summary still
// covers the whole term.

import { computed, ref, shallowRef } from "vue";
import { frappeRequest } from "frappe-ui";

/** Longest range one request asks for (the server allows 100 days). */
const DAYS_PER_REQUEST = 31;
/** Days either side of a Week or Day view loaded ahead of the reader. */
const PREFETCH_DAYS = 7;

/**
 * api: server method prefix. termOf(name): the term's { start_date, end_date }.
 * Returns the state the page shows and the calls that change it.
 */
export function useSessionLoader(api, termOf) {
	const sessions = shallowRef(new Map()); // name -> session, every date loaded so far
	const counts = ref(null); // { total, cancelled } for the whole term
	const error = ref("");
	const tick = ref(0); // bumped when `pending` changes, so viewLoading updates

	let applied = null; // filters of the last Search
	let range = null; // what the calendar shows: { view, startDate, endDate }
	let gen = 0; // a new Search or refresh drops the answers of the old one
	let loaded = new Set(); // ISO dates read in this generation
	let pending = new Set(); // ISO dates being read

	/** The dates on screen are still being read. */
	const viewLoading = computed(() => {
		tick.value; // eslint-disable-line no-unused-expressions
		return !!range && datesBetween(range.startDate, range.endDate).some((d) => pending.has(d));
	});

	/** New filters (fresh: drop what is shown) or the same ones again after a
	 * change (keep showing the old sessions until the new ones arrive). */
	async function reload(filters, { fresh = false } = {}) {
		applied = filters;
		const g = ++gen;
		loaded = new Set();
		pending = new Set();
		error.value = "";
		if (fresh) {
			sessions.value = new Map();
			counts.value = null;
		}
		tick.value++;
		try {
			const c = await call("get_session_counts", { filters: JSON.stringify(applied) });
			if (g === gen) counts.value = c;
		} catch (e) {
			if (g === gen) error.value = errorText(e);
			return;
		}
		await show(range);
	}

	/** The calendar moved: read what it shows, then the weeks around it. */
	async function show(newRange) {
		range = newRange || range;
		tick.value++;
		if (!range || !applied) return;
		const ok = await ensure(range.startDate, range.endDate, { quiet: false });
		if (ok && (range.view === "Week" || range.view === "Day")) {
			ensure(addDays(range.startDate, -PREFETCH_DAYS), addDays(range.startDate, -1), { quiet: true });
			ensure(addDays(range.endDate, 1), addDays(range.endDate, PREFETCH_DAYS), { quiet: true });
		}
	}

	/** Read the dates not read yet (within the term). Returns false on error. */
	async function ensure(from, to, { quiet }) {
		const g = gen;
		const term = termOf(applied.academic_term) || {};
		const missing = datesBetween(from, to).filter(
			(d) => !loaded.has(d) && !pending.has(d) && (!term.start_date || d >= term.start_date) && (!term.end_date || d <= term.end_date),
		);
		if (!missing.length) return true;
		missing.forEach((d) => pending.add(d));
		tick.value++;
		const filters = JSON.stringify(applied);
		try {
			const parts = await Promise.all(
				spans(missing).map(([from_date, to_date]) => call("get_sessions_in_range", { filters, from_date, to_date })),
			);
			if (g !== gen) return true;
			missing.forEach((d) => loaded.add(d));
			merge(parts.flat());
			return true;
		} catch (e) {
			if (g === gen && !quiet) error.value = errorText(e);
			return false;
		} finally {
			if (g === gen) {
				missing.forEach((d) => pending.delete(d));
				tick.value++;
			}
		}
	}

	/** Add the rows; drop sessions left from an earlier generation whose dates
	 * have not been read again (they may have moved or been deleted). */
	function merge(rows) {
		const map = new Map();
		for (const [name, s] of sessions.value) if (loaded.has(s.date)) map.set(name, s);
		for (const s of rows) map.set(s.name, s);
		sessions.value = map;
	}

	function call(method, params) {
		return frappeRequest({ url: `${api}.${method}`, method: "GET", params });
	}

	return { sessions, counts, error, viewLoading, reload, show };
}

/** Sorted ISO dates -> [[from, to], ...]: runs of consecutive days, each at
 * most DAYS_PER_REQUEST long. */
function spans(dates) {
	const out = [];
	for (const d of [...dates].sort()) {
		const cur = out[out.length - 1];
		if (cur && addDays(cur[1], 1) === d && datesBetween(cur[0], d).length <= DAYS_PER_REQUEST) cur[1] = d;
		else out.push([d, d]);
	}
	return out;
}

function datesBetween(from, to) {
	const out = [];
	for (let d = from; d <= to; d = addDays(d, 1)) out.push(d);
	return out;
}

function addDays(iso, n) {
	const d = new Date(`${iso}T00:00:00Z`);
	d.setUTCDate(d.getUTCDate() + n);
	return d.toISOString().slice(0, 10);
}

export function errorText(e) {
	if (!e) return "";
	if (typeof e === "string") return e;
	return (e.messages || []).join(" ") || e.message || "Try again.";
}
