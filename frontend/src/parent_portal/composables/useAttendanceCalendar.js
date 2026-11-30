import { reactive } from "vue";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";

/**
 * The attendance calendar, one month at a time. `initial` is the month the Attendance page
 * already loaded ({ month: "YYYY-MM", today, days }); other months are fetched when the parent
 * pages to them (any month, not just the three the old page carried) and kept for the visit.
 */
export function useAttendanceCalendar(initial) {
	const cache = new Map();
	if (initial?.month) cache.set(initial.month, initial.days || {});

	const state = reactive({
		month: initial?.month || currentMonth(),
		today: initial?.today || "",
		days: initial?.days || {},
		loading: false,
		error: null,
	});

	let seq = 0;
	async function show(month) {
		state.month = month;
		state.error = null;
		if (cache.has(month)) {
			state.days = cache.get(month);
			return;
		}
		const mine = ++seq;
		state.loading = true;
		state.days = {};
		try {
			const res = await parentPortalApi.attendanceMonth(session.activeWard, month);
			cache.set(month, res.days || {});
			if (mine === seq) state.days = res.days || {};
		} catch (err) {
			if (mine === seq) state.error = err;
		} finally {
			if (mine === seq) state.loading = false;
		}
	}

	const shift = (delta) => {
		const [y, m] = state.month.split("-").map(Number);
		const d = new Date(y, m - 1 + delta, 1);
		show(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
	};

	return {
		state,
		prev: () => shift(-1),
		next: () => shift(1),
		retry: () => {
			cache.delete(state.month);
			show(state.month);
		},
	};
}

function currentMonth() {
	const d = new Date();
	return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}
