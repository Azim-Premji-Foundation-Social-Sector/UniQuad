// "My Calendar" state (Dashboard and Timetable): view (month / week / day), the date in focus,
// the visible layers (remembered per device and per page, as the old portal's "spd-cal-prefs-*")
// and the items of the visible range from get_student_calendar, reloaded when the range or the
// course filter changes.
import { computed, reactive, ref, unref, watch } from "vue";
import { homeApi } from "../services/home";

export const LAYERS = [
	{ key: "class", label: "Class Sessions", item: "Class Session", color: "var(--sp-accent)", icon: "lucide-school" },
	{ key: "events", label: "University Events", item: "University Event", color: "#2563eb", icon: "lucide-landmark" },
	{ key: "oh", label: "Office Hours", item: "Office Hours", color: "#16a34a", icon: "lucide-clock" },
];
export const VIEWS = ["day", "week", "month"];

export function iso(d) {
	return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
export function parseIso(s) {
	const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
	if (!m) return null;
	const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
	return Number.isNaN(d.getTime()) ? null : d;
}
export function addDays(d, n) {
	const x = new Date(d);
	x.setDate(x.getDate() + n);
	return x;
}

function readPrefs(key) {
	try {
		return JSON.parse(localStorage.getItem(key) || "{}") || {};
	} catch {
		return {};
	}
}

/**
 * @param {object} opts
 *   prefsKey     localStorage key for the remembered view + layers
 *   defaultView  view before a remembered one ("day" | "week" | "month")
 *   initialView  forces the first view (a ?view= deep link), else the remembered one
 *   initialDate  "YYYY-MM-DD" to open on (a ?from_date= deep link)
 *   course       ref / getter of the Classes name to limit class / OH sessions to ("" = all)
 */
export function useStudentCalendar({ prefsKey, defaultView = "day", initialView = "", initialDate = "", course = "" } = {}) {
	const phone = window.matchMedia("(max-width: 640px)").matches;
	const prefs = readPrefs(prefsKey);

	// Phones start on the Day view unless a link asks for another: 7 columns are hard to read at 360px
	const first = VIEWS.includes(initialView) ? initialView : phone ? "day" : VIEWS.includes(prefs.view) ? prefs.view : defaultView;
	const view = ref(first);
	const cursor = ref(parseIso(initialDate) || new Date());
	const layers = reactive({ class: true, events: true, oh: true, ...(prefs.layers || {}) });
	const items = ref([]);
	const errors = ref([]);
	const loading = ref(false);
	const failed = ref(false);
	const today = ref(iso(new Date()));

	watch([view, () => ({ ...layers })], () => {
		try {
			localStorage.setItem(prefsKey, JSON.stringify({ view: view.value, layers: { ...layers } }));
		} catch {
			// storage blocked: lasts for this page only
		}
	});

	// Visible range: the 6-week month grid (Sunday first), the week (Sunday–Saturday) or the day
	const range = computed(() => {
		const c = cursor.value;
		if (view.value === "month") {
			const firstDay = new Date(c.getFullYear(), c.getMonth(), 1);
			const start = addDays(firstDay, -firstDay.getDay());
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
			const f = (d) => d.toLocaleDateString(undefined, { day: "2-digit", month: "short" });
			return `${f(start)} – ${f(end)} ${end.getFullYear()}`;
		}
		return c.toLocaleDateString(undefined, { weekday: "short", day: "2-digit", month: "short", year: "numeric" });
	});

	const courseValue = () => (typeof course === "function" ? course() : unref(course)) || "";

	let seq = 0;
	async function load() {
		const mine = ++seq;
		loading.value = true;
		try {
			const d = await homeApi.calendar(iso(range.value.start), iso(range.value.end), courseValue());
			if (mine !== seq) return;
			items.value = d?.items || [];
			errors.value = d?.errors || [];
			today.value = d?.today || today.value;
			failed.value = false;
		} catch {
			if (mine === seq) failed.value = true;
		} finally {
			if (mine === seq) loading.value = false;
		}
	}
	watch(() => `${iso(range.value.start)}|${iso(range.value.end)}|${courseValue()}`, load, { immediate: true });

	const visible = computed(() => items.value.filter((i) => layers[i.layer]));

	/** Items on a given ISO day (multi-day entries on every day they cover). */
	function itemsOn(day) {
		return visible.value
			.filter((i) => i.start_date <= day && (i.end_date || i.start_date) >= day)
			.sort((a, b) => Number(!isAllDay(a)) - Number(!isAllDay(b)) || (a.start_time || "").localeCompare(b.start_time || "") || a.title.localeCompare(b.title));
	}
	function isHoliday(day) {
		return visible.value.some((i) => i.is_holiday && i.start_date <= day && (i.end_date || i.start_date) >= day);
	}
	function step(dir) {
		const c = cursor.value;
		if (view.value === "month") cursor.value = new Date(c.getFullYear(), c.getMonth() + dir, 1);
		else cursor.value = addDays(c, view.value === "week" ? 7 * dir : dir);
	}
	function goToday() {
		cursor.value = parseIso(today.value) || new Date();
	}
	function openDay(day) {
		cursor.value = parseIso(day) || cursor.value;
		view.value = "day";
	}

	return { view, cursor, layers, range, label, errors, loading, failed, today, load, itemsOn, isHoliday, step, goToday, openDay };
}

export function isAllDay(item) {
	return !!item.all_day || !item.start_time || (item.end_date && item.end_date !== item.start_date);
}
