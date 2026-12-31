// "My Calendar" state: view (month / week / day), the date in focus, the visible layers
// (remembered per device as "fp-cal-prefs", as on the old portal) and the items of the visible
// range, loaded from get_faculty_calendar whenever the range changes.
import { computed, reactive, ref, watch } from "vue";
import { dashboardApi } from "../services/dashboard";

export const LAYERS = [
	{ key: "event", label: "Event Calendar", color: "var(--fp-accent)" },
	{ key: "institutional", label: "Institution Calendar", color: "#2563eb" },
	{ key: "timetable", label: "Time Table", color: "#16a34a" },
];

const PREFS_KEY = "fp-cal-prefs";
// Set before opening a session from the calendar, so coming back restores the same view
export const RETURN_KEY = "fp-cal-return";

export function iso(d) {
	return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
export function parseIso(s) {
	const [y, m, d] = String(s).split("-").map(Number);
	return new Date(y, m - 1, d);
}
export function addDays(d, n) {
	const x = new Date(d);
	x.setDate(x.getDate() + n);
	return x;
}

function readPrefs() {
	try {
		return JSON.parse(localStorage.getItem(PREFS_KEY) || "{}") || {};
	} catch {
		return {};
	}
}
function readReturn() {
	try {
		const v = JSON.parse(sessionStorage.getItem(RETURN_KEY) || "null");
		sessionStorage.removeItem(RETURN_KEY);
		return v;
	} catch {
		return null;
	}
}

export function useCalendar() {
	const phone = window.matchMedia("(max-width: 640px)").matches;
	const prefs = readPrefs();
	const back = readReturn();

	// Phones start on the Day view: a month grid of 7 narrow columns is hard to read at 360px
	const view = ref(back?.view || (phone ? "day" : prefs.view || "month"));
	const cursor = ref(back?.cursor ? parseIso(back.cursor) : new Date());
	const layers = reactive({ event: true, institutional: true, timetable: true, ...(prefs.layers || {}) });
	const items = ref([]);
	const errors = ref([]);
	const loading = ref(false);
	const failed = ref(false);
	const today = ref(iso(new Date()));

	watch([view, () => ({ ...layers })], () => {
		try {
			localStorage.setItem(PREFS_KEY, JSON.stringify({ view: view.value, layers: { ...layers } }));
		} catch {
			// storage blocked: lasts for this page only
		}
	});

	// Visible range: the 6-week month grid (Sunday first), the week (Sunday–Saturday) or the day
	const range = computed(() => {
		const c = cursor.value;
		if (view.value === "month") {
			const first = new Date(c.getFullYear(), c.getMonth(), 1);
			const start = addDays(first, -first.getDay());
			return { start, end: addDays(start, 41) };
		}
		if (view.value === "week") {
			const start = addDays(c, -c.getDay());
			return { start, end: addDays(start, 6) };
		}
		return { start: c, end: c };
	});

	const label = computed(() => {
		const c = cursor.value;
		if (view.value === "month") return c.toLocaleDateString(undefined, { month: "long", year: "numeric" });
		if (view.value === "week") {
			const { start, end } = range.value;
			const f = (d) => d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
			return `${f(start)} – ${f(end)} ${end.getFullYear()}`;
		}
		return c.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
	});

	let seq = 0;
	async function load() {
		const mine = ++seq;
		loading.value = true;
		try {
			const d = await dashboardApi.calendar(iso(range.value.start), iso(range.value.end));
			if (mine !== seq) return;
			items.value = d.items || [];
			errors.value = d.errors || [];
			today.value = d.today || today.value;
			failed.value = false;
		} catch {
			if (mine === seq) failed.value = true;
		} finally {
			if (mine === seq) loading.value = false;
		}
	}
	watch(() => `${iso(range.value.start)}|${iso(range.value.end)}`, load, { immediate: true });

	const visible = computed(() => items.value.filter((i) => layers[i.layer]));

	/** Items on a given ISO day (multi-day entries on every day they cover). */
	function itemsOn(day) {
		return visible.value.filter((i) => i.start_date <= day && (i.end_date || i.start_date) >= day);
	}
	function isHoliday(day) {
		return items.value.some((i) => i.is_holiday && layers.institutional && i.start_date <= day && (i.end_date || i.start_date) >= day);
	}

	function step(dir) {
		const c = cursor.value;
		if (view.value === "month") cursor.value = new Date(c.getFullYear(), c.getMonth() + dir, 1);
		else cursor.value = addDays(c, view.value === "week" ? 7 * dir : dir);
	}
	function goToday() {
		cursor.value = new Date();
	}
	function openDay(day) {
		cursor.value = parseIso(day);
		view.value = "day";
	}
	function rememberReturn() {
		try {
			sessionStorage.setItem(RETURN_KEY, JSON.stringify({ view: view.value, cursor: iso(cursor.value) }));
		} catch {
			// storage blocked
		}
	}

	return { view, cursor, layers, range, label, items: visible, errors, loading, failed, today, load, itemsOn, isHoliday, step, goToday, openDay, rememberReturn, hadReturn: !!back };
}
