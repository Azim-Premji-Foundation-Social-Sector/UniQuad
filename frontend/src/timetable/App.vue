<template>
	<div class="mx-auto flex max-w-[1500px] flex-col gap-4 px-4 pb-10 pt-5 sm:px-8">
		<!-- Header: title, active term context, and the two ways to schedule -->
		<header class="flex flex-wrap items-start justify-between gap-3 sm:items-center">
			<div class="min-w-0">
				<div class="flex flex-wrap items-center gap-2.5">
					<h1 class="text-2xl-semibold tracking-tight text-ink-gray-9">Time Table</h1>
					<Badge v-if="activeTermBadge" :label="activeTermBadge" theme="gray" variant="subtle" size="sm" />
				</div>
				<p class="mt-1 text-p-sm text-ink-gray-6">{{ subtitle }}</p>
			</div>
			<div v-if="boot.can.create" class="flex flex-wrap items-center gap-2">
				<Button
					label="Create Time Table"
					icon-left="lucide-calendar-plus"
					variant="outline"
					@click="openCreate('createTimeTable', 'Time Table sessions created.')"
				/>
				<Button
					label="Combine Class"
					icon-left="lucide-combine"
					variant="outline"
					@click="openCreate('createCombinedClass', 'Combined class updated.')"
				/>
			</div>
		</header>

		<FilterBar
			v-model:year="year"
			v-model:term="term"
			:filters="filters"
			:years="boot.years"
			:terms="boot.terms"
			:options="options.data || {}"
			:options-loading="options.loading"
			:options-error="errorText(options.error)"
			:searching="searching"
			@search="search"
			@clear="clearFilters"
			@retry-options="options.reload()"
		/>

		<LoadProgress v-if="searching" :loading="searching" :percent="loadPercent" :message="loadMessage" label="Time Table loaded" />

		<!-- Success feedback after actions -->
		<div
			v-if="statusMessage && !loadError"
			class="flex items-center justify-between gap-3 rounded-lg border border-outline-gray-2 bg-surface-white px-4 py-2.5 text-p-sm text-ink-gray-9 shadow-sm"
			role="status"
			aria-live="polite"
		>
			<div class="flex items-center gap-2">
				<span class="lucide-circle-check size-4 shrink-0 text-ink-gray-9" aria-hidden="true" />
				<span>{{ statusMessage }}</span>
			</div>
			<Button
				variant="ghost"
				size="sm"
				icon="lucide-x"
				aria-label="Dismiss notification"
				@click="statusMessage = ''"
			/>
		</div>

		<!-- Error -->
		<div
			v-if="loadError"
			class="flex flex-wrap items-start gap-3 rounded-xl border border-outline-red-1 bg-surface-red-2 px-4 py-3.5"
			role="alert"
		>
			<span class="lucide-circle-alert mt-0.5 size-4 shrink-0 text-ink-red-4" aria-hidden="true" />
			<div class="min-w-0 flex-1">
				<div class="text-p-base font-medium text-ink-gray-9">Could not load the Time Table</div>
				<div class="mt-0.5 text-p-sm text-ink-gray-7">{{ loadError }}</div>
			</div>
			<Button label="Retry" icon-left="lucide-rotate-cw" @click="load()" />
		</div>

		<!-- Before the first Search -->
		<div
			v-else-if="!applied"
			class="flex flex-col items-center gap-3 rounded-xl border border-dashed border-outline-gray-2 bg-surface-white px-6 py-16 text-center"
		>
			<div class="flex size-12 items-center justify-center rounded-full bg-surface-gray-2 text-ink-gray-5">
				<span class="lucide-calendar-search size-6" aria-hidden="true" />
			</div>
			<div class="text-base-semibold text-ink-gray-9">Choose a term and press Search</div>
			<p class="max-w-md text-p-sm text-ink-gray-6">
				Pick the Academic Year and Term, narrow down by programme, year, section, course or faculty if you like,
				then Search to view sessions on the calendar.
			</p>
			<Button
				v-if="term"
				label="Show Sessions"
				icon-left="lucide-search"
				variant="solid"
				class="mt-1"
				:loading="searching"
				@click="search"
			/>
		</div>

		<!-- Results -->
		<section v-else class="flex flex-col gap-3" aria-label="Sessions" :aria-busy="searching">
			<!-- Summary on the left, legend and hint on the right -->
			<div class="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 rounded-lg border border-outline-gray-1 bg-surface-white px-3.5 py-2.5 text-p-sm text-ink-gray-6">
				<div class="flex flex-wrap items-center gap-3 tabular-nums">
					<span>
						<b class="font-semibold text-ink-gray-9">{{ sessionList.length }}</b>
						{{ sessionList.length === 1 ? "session" : "sessions" }}
					</span>
					<template v-if="cancelledCount">
						<span class="h-3.5 w-px bg-outline-gray-2" aria-hidden="true" />
						<span>{{ cancelledCount }} cancelled</span>
					</template>
				</div>
				<div class="flex flex-wrap items-center gap-x-4 gap-y-1.5">
					<span class="flex items-center gap-1.5">
						<span class="size-2.5 rounded-sm bg-surface-amber-3" aria-hidden="true" />Cancelled
					</span>
					<span class="flex items-center gap-1.5">
						<span class="size-2.5 rounded-sm bg-surface-pink-3" aria-hidden="true" />Holiday or event
					</span>
					<span class="text-ink-gray-5 max-lg:hidden">Click a session for details · right-click for actions</span>
				</div>
			</div>

			<div
				v-if="stale"
				class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-outline-gray-2 bg-surface-gray-2 px-3.5 py-2 text-p-sm text-ink-gray-8"
				role="status"
			>
				<div class="flex items-center gap-2">
					<span class="lucide-info size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
					<span>Filters have changed since the last search.</span>
				</div>
				<Button label="Update Calendar" size="sm" variant="outline" :loading="searching" @click="search" />
			</div>

			<div
				v-if="!sessionList.length && !searching"
				class="flex flex-col items-center gap-2.5 rounded-xl border border-dashed border-outline-gray-2 bg-surface-white px-6 py-10 text-center"
				role="status"
			>
				<span class="lucide-calendar-search size-7 text-ink-gray-4" aria-hidden="true" />
				<div class="text-base-medium text-ink-gray-9">
					No sessions match these filters in {{ termLabel(applied.academic_term) }}
				</div>
				<p class="max-w-md text-p-sm text-ink-gray-6">
					Try clearing one or more filters, or switch to another Academic Term.
				</p>
				<Button
					v-if="hasAppliedNarrowFilters"
					label="Clear filters & show all"
					variant="outline"
					size="sm"
					@click="clearAndSearch"
				/>
			</div>

			<!-- The Calendar draws its toolbar with no padding of its own -->
			<div
				class="relative h-[clamp(540px,calc(100vh-220px),820px)] overflow-hidden rounded-xl border border-outline-gray-2 bg-surface-white px-3 pb-2 pt-3 shadow-sm sm:px-5 sm:pt-4"
			>
				<SessionCalendar ref="calendar" :events="events" :sessions="sessionMap" :can="boot.can" @action="onAction" />
				<div
					v-if="searching"
					class="pointer-events-none absolute inset-0 z-10 flex items-center justify-center bg-surface-white/70 backdrop-blur-[1px]"
					aria-hidden="true"
				>
					<div class="flex items-center gap-2 rounded-lg border border-outline-gray-2 bg-surface-white px-3.5 py-2 text-p-sm font-medium text-ink-gray-8 shadow-sm">
						<span class="lucide-rotate-cw size-4 animate-spin text-ink-gray-6" />
						<span>Updating Time Table…</span>
					</div>
				</div>
			</div>
		</section>
	</div>
</template>

<script setup>
import { computed, nextTick, onUnmounted, reactive, ref, shallowRef, watch } from "vue";
import { Badge, Button, createResource, frappeRequest } from "frappe-ui";
import LoadProgress from "@/admission_dashboard/components/LoadProgress.vue";
import FilterBar from "./components/FilterBar.vue";
import SessionCalendar from "./components/SessionCalendar.vue";
import { dayToEvent, toEvent } from "./sessions.js";

const props = defineProps({
	api: { type: String, required: true },
	boot: { type: Object, required: true },
	actions: { type: Object, required: true },
});

const EMPTY_FILTERS = { programme: "", year_no: "", section: "", course: "", faculty: "", combined_only: false };
const currentTerm = props.boot.terms.find((t) => t.current);
const year = ref(currentTerm?.academic_year || props.boot.years.find((y) => y.current)?.value || props.boot.years[0]?.value || "");
const term = ref(currentTerm?.value || "");
const filters = reactive({ ...EMPTY_FILTERS });
const applied = ref(null); // the filters of the last Search
const calendar = ref(null);

// ---- Academic Year -> Term -> filter options
watch(year, (y) => {
	const terms = props.boot.terms.filter((t) => t.academic_year === y);
	if (!terms.some((t) => t.value === term.value)) term.value = (terms.find((t) => t.current) || terms[0])?.value || "";
});
const options = createResource({
	url: `${props.api}.get_filter_options`,
	method: "GET",
	makeParams: () => ({ academic_term: term.value }),
});
watch(
	term,
	(t) => {
		Object.assign(filters, EMPTY_FILTERS);
		if (t) options.reload();
	},
	{ immediate: true },
);

function clearFilters() {
	Object.assign(filters, EMPTY_FILTERS);
}

function clearAndSearch() {
	clearFilters();
	search();
}

// ---- Search: paginated sessions and Institutional Calendar days, with real progress
const PAGE_SIZE = 500;
const PAGE_CONCURRENCY = 3;
const sessionList = shallowRef([]);
const days = createResource({ url: `${props.api}.get_calendar_days`, method: "GET" });
const searching = ref(false);
const loadError = ref("");
const statusMessage = ref("");
const loadPercent = ref(0);
const loadMessage = ref("Loading sessions…");
let loadSeq = 0;
let statusTimer = null;

function notifySuccess(msg) {
	statusMessage.value = msg;
	if (statusTimer) clearTimeout(statusTimer);
	statusTimer = setTimeout(() => {
		statusMessage.value = "";
	}, 4000);
}
onUnmounted(() => {
	if (statusTimer) clearTimeout(statusTimer);
});

function search() {
	if (!term.value) return;
	applied.value = { ...filters, academic_term: term.value, combined_only: filters.combined_only ? 1 : 0 };
	load({ jump: true });
}

function fetchSessionPage(filtersJson, offset) {
	return frappeRequest({
		url: `${props.api}.get_sessions_page`,
		method: "GET",
		params: { filters: filtersJson, offset, limit: PAGE_SIZE },
	});
}

function updateLoadProgress(daysDone, loadedRows, totalRows) {
	const daysShare = daysDone ? 10 : 0;
	if (totalRows === null) {
		loadPercent.value = daysShare;
		loadMessage.value = daysDone ? "Loading sessions…" : "Loading holidays and events…";
		return;
	}
	if (totalRows === 0) {
		loadPercent.value = daysDone ? 100 : 90;
		loadMessage.value = daysDone ? "Time Table loaded" : "Loading holidays and events…";
		return;
	}
	const loaded = Math.min(loadedRows, totalRows);
	loadPercent.value = daysShare + Math.round((loaded / totalRows) * 90);
	loadMessage.value = `Loading sessions (${loaded.toLocaleString()} of ${totalRows.toLocaleString()})…`;
}

async function fetchRemainingPages(filtersJson, totalRows, onChunk) {
	const offsets = [];
	for (let offset = PAGE_SIZE; offset < totalRows; offset += PAGE_SIZE) {
		offsets.push(offset);
	}
	if (!offsets.length) return [];

	const results = new Array(offsets.length);
	let cursor = 0;
	const workers = Array.from({ length: Math.min(PAGE_CONCURRENCY, offsets.length) }, async () => {
		while (cursor < offsets.length) {
			const idx = cursor++;
			const page = await fetchSessionPage(filtersJson, offsets[idx]);
			results[idx] = page;
			onChunk(page.count || 0);
		}
	});
	await Promise.all(workers);
	return results;
}

/** Fetch for the applied filters. jump: show the term on the calendar
 * (today when it falls in the term, else its first day). */
async function load({ jump = false, successText = "" } = {}) {
	if (!applied.value) return;
	const seq = ++loadSeq;
	searching.value = true;
	loadError.value = "";
	loadPercent.value = 0;
	loadMessage.value = "Loading sessions…";

	const filtersJson = JSON.stringify(applied.value);
	let daysDone = false;
	let loadedRows = 0;
	let totalRows = null;

	try {
		const daysPromise = days
			.submit({ academic_term: applied.value.academic_term })
			.then(() => {
				daysDone = true;
				if (seq === loadSeq) updateLoadProgress(daysDone, loadedRows, totalRows);
			});

		const firstPage = await fetchSessionPage(filtersJson, 0);
		if (seq !== loadSeq) return;

		totalRows = firstPage.total ?? firstPage.count ?? 0;
		loadedRows = firstPage.count ?? 0;
		updateLoadProgress(daysDone, loadedRows, totalRows);

		const restPages = await fetchRemainingPages(filtersJson, totalRows, (count) => {
			loadedRows += count;
			if (seq === loadSeq) updateLoadProgress(daysDone, loadedRows, totalRows);
		});
		await daysPromise;
		if (seq !== loadSeq) return;

		if (days.error) {
			loadError.value = errorText(days.error) || "Try again.";
		} else {
			const all = [...(firstPage.sessions || [])];
			for (const p of restPages) {
				if (p?.sessions?.length) all.push(...p.sessions);
			}
			sessionList.value = all;
			if (successText) notifySuccess(successText);
		}
	} catch (e) {
		if (seq !== loadSeq) return;
		loadError.value = errorText(e) || "Try again.";
	} finally {
		if (seq === loadSeq) searching.value = false;
	}
	if (jump && !loadError.value && seq === loadSeq) {
		await nextTick();
		calendar.value?.goTo(startDate(applied.value.academic_term));
	}
}

const sessionMap = computed(() => new Map(sessionList.value.map((s) => [s.name, s])));
const events = computed(() => [...sessionList.value.map(toEvent), ...(days.data || []).map(dayToEvent)]);
const cancelledCount = computed(() => sessionList.value.filter((s) => s.cancelled).length);
const hasAppliedNarrowFilters = computed(() => {
	if (!applied.value) return false;
	return ["programme", "year_no", "section", "course", "faculty", "combined_only"].some((k) => Boolean(applied.value[k]));
});
const stale = computed(
	() =>
		applied.value &&
		!searching.value &&
		(term.value !== applied.value.academic_term ||
			Object.keys(EMPTY_FILTERS).some(
				(k) => String(filters[k] ? (k === "combined_only" ? 1 : filters[k]) : "") !== String(applied.value[k] || ""),
			)),
);

const ACTION_MESSAGES = {
	edit: "Session updated.",
	swap: "Sessions swapped.",
	cancel: "Session cancelled.",
	remove: "Session deleted.",
};

// ---- Actions: the desk dialogs; reload once something changed
function onAction({ type, session }) {
	if (type === "openRecord") return props.actions.openRecord(session);
	props.actions[type](session, () => load({ successText: ACTION_MESSAGES[type] || "Time Table updated." }));
}
function openCreate(type, successText) {
	props.actions[type](() => {
		if (applied.value) {
			load({ successText });
		} else {
			notifySuccess(successText);
		}
	});
}

// ---- labels
const termInfo = (name) => props.boot.terms.find((t) => t.value === name);
const termLabel = (name) => termInfo(name)?.label || name;
const activeTermBadge = computed(() => {
	const t = termInfo(applied.value?.academic_term || term.value);
	return t ? t.label : "";
});
const subtitle = computed(() => {
	const t = termInfo(applied.value?.academic_term || term.value);
	if (!t) return "Sessions of a term on a calendar";
	const range = t.start_date && t.end_date ? ` · ${fmt(t.start_date)} – ${fmt(t.end_date)}` : "";
	return `${t.label}, ${t.academic_year}${range}`;
});
const fmt = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });

function startDate(name) {
	const t = termInfo(name);
	const today = props.boot.today;
	if (!t?.start_date) return today;
	return today >= t.start_date && today <= (t.end_date || today) ? today : t.start_date;
}

function errorText(e) {
	if (!e) return "";
	if (typeof e === "string") return e;
	return (e.messages || []).join(" ") || e.message || "";
}
</script>
