// Attendance page state: the sessions from the server, the page tab, filters (kept in the address
// bar so links from the dashboard and My Courses land filtered), stats, sorting and paging.
// The server classifies each session (computed_status, tasks, lock); this only filters.
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { attendanceApi } from "../services/attendance";

export const PENDING_LABELS = {
	all: "All pending tasks",
	course_att: "Course Attendance",
	cp_att: "Class Participation Attendance",
	cp_grade: "Class Participation Grade",
	oh_att: "Office Hours Attendance",
	oh_grade: "Office Hours Grading",
};
export const STATUS_OPTIONS = ["Active", "Marked", "Pending", "Upcoming", "Cancelled", "Postponed"];
const PAGE_SIZE = 10;
const TABS = ["att", "cp", "oh"];

function asList(value) {
	if (!value) return [];
	return (Array.isArray(value) ? value : [value]).filter(Boolean).map(String);
}

export function useAttendancePage() {
	const route = useRoute();
	const router = useRouter();
	const page = attendanceApi.page();

	const q = route.query;
	// Arriving from a link that targets something specific: don't narrow to today's date
	const deepLink = !!(q.pending || q.class_name || q.session || q.mark);
	const today = () => page.data?.today || new Date().toISOString().slice(0, 10);

	const tab = ref(TABS.includes(q.tab) ? q.tab : "att");
	const term = ref(String(q.term || ""));
	const filters = reactive({
		courses: asList(q.class_name),
		types: [],
		statuses: [],
		from: deepLink ? "" : "__today__",
		to: deepLink ? "" : "__today__",
		pending: PENDING_LABELS[q.pending] ? String(q.pending) : "",
	});
	const sort = reactive({ key: "", dir: 1 });
	const pageNo = ref(1);

	// "Today" needs the server's date: fill it in once the data arrives
	watch(
		() => page.data,
		(d) => {
			if (!d) return;
			if (filters.from === "__today__") filters.from = d.today;
			if (filters.to === "__today__") filters.to = d.today;
			if (term.value && !d.terms.some((t) => t.key === term.value)) term.value = "";
		},
		{ immediate: true },
	);

	const sessions = computed(() => page.data?.sessions || []);
	const termSessions = computed(() => (term.value ? sessions.value.filter((s) => s.term_key === term.value) : sessions.value));
	const classes = computed(() => (page.data?.classes || []).filter((c) => !term.value || c.term_key === term.value));

	const tabSessions = computed(() =>
		termSessions.value.filter((s) => (tab.value === "oh" ? s.category === "oh" : tab.value === "cp" ? s.has_cp : s.category !== "oh")),
	);
	const typeOptions = computed(() => [...new Set(tabSessions.value.filter((s) => s.category !== "oh").map((s) => s.session_type))].sort());

	const filtered = computed(() => {
		const statuses = new Set(filters.statuses.map((s) => s.toLowerCase()));
		const rows = tabSessions.value.filter((s) => {
			if (filters.courses.length && !filters.courses.includes(s.class_name)) return false;
			if (filters.types.length && !filters.types.includes(s.session_type)) return false;
			if (filters.from && filters.from !== "__today__" && s.session_date < filters.from) return false;
			if (filters.to && filters.to !== "__today__" && s.session_date > filters.to) return false;
			if (statuses.size && !statuses.has(String(s.computed_status).toLowerCase())) return false;
			if (filters.pending) {
				if (filters.pending === "all" ? !s.tasks.length : !s.tasks.includes(filters.pending)) return false;
			}
			return true;
		});
		if (!sort.key) return rows;
		const key = {
			course: (s) => s.course_name.toLowerCase(),
			date: (s) => s.session_date + s.from_time_sort,
			students: (s) => s.total,
		}[sort.key];
		return [...rows].sort((a, b) => (key(a) > key(b) ? 1 : key(a) < key(b) ? -1 : 0) * sort.dir);
	});

	const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)));
	const visible = computed(() => filtered.value.slice((pageNo.value - 1) * PAGE_SIZE, pageNo.value * PAGE_SIZE));
	watch([filtered, tab], () => {
		if (pageNo.value > pages.value) pageNo.value = 1;
	});

	// Stats: every session of the selected term (Completed = Marked + Pending; not-held count nowhere)
	const stats = computed(() => {
		const s = { marked: 0, pending: 0, upcoming: 0 };
		for (const x of termSessions.value) {
			if (x.not_held) continue;
			if (x.computed_status === "Upcoming") s.upcoming++;
			else if (x.computed_status === "Marked") s.marked++;
			else s.pending++;
		}
		return { ...s, completed: s.marked + s.pending, total: s.marked + s.pending + s.upcoming };
	});

	// Today's sessions grouped by class (a class with two slots today is one card)
	const todaysCourses = computed(() => {
		const groups = new Map();
		for (const s of termSessions.value) {
			if (s.session_date !== today()) continue;
			if (!groups.has(s.class_name)) groups.set(s.class_name, { class_name: s.class_name, course_name: s.course_name, slots: [] });
			groups.get(s.class_name).slots.push(s);
		}
		for (const g of groups.values()) g.slots.sort((a, b) => a.from_time_sort.localeCompare(b.from_time_sort));
		return [...groups.values()];
	});

	function setTab(value) {
		tab.value = value;
		filters.types = [];
		filters.pending = "";
		pageNo.value = 1;
	}
	function clearFilters() {
		Object.assign(filters, { courses: [], types: [], statuses: [], from: "", to: "", pending: "" });
		pageNo.value = 1;
	}
	function toggleSort(key) {
		if (sort.key === key) sort.dir = -sort.dir;
		else Object.assign(sort, { key, dir: key === "date" ? -1 : 1 });
	}

	// Keep tab / term / pending / single course in the address bar (shareable, survives reload)
	watch([tab, term, () => filters.pending, () => filters.courses.join(",")], () => {
		const query = { ...route.query };
		for (const k of ["tab", "term", "pending", "class_name"]) delete query[k];
		if (tab.value !== "att") query.tab = tab.value;
		if (term.value) query.term = term.value;
		if (filters.pending) query.pending = filters.pending;
		if (filters.courses.length === 1) query.class_name = filters.courses[0];
		router.replace({ query });
	});

	/** Patch one session after a save / RFID activation, without reloading the page. */
	function patchSession(name, values) {
		const row = sessions.value.find((s) => s.name === name);
		if (row) Object.assign(row, values);
	}

	return {
		page, sessions, termSessions, classes, tab, term, filters, sort, pageNo, pages, visible, filtered,
		stats, todaysCourses, typeOptions, setTab, clearFilters, toggleSort, patchSession, PAGE_SIZE,
	};
}
