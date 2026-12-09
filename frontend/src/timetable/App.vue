<template>
	<div class="mx-auto flex max-w-[1500px] flex-col gap-4 px-5 pb-10 pt-5 sm:px-8">
		<!-- Header: title, and the two ways to schedule -->
		<header class="flex flex-wrap items-center justify-between gap-3">
			<div class="min-w-0">
				<h1 class="text-2xl-semibold text-ink-gray-9">Time Table</h1>
				<p class="mt-1 text-p-sm text-ink-gray-6">{{ subtitle }}</p>
			</div>
			<div v-if="boot.can.create" class="flex flex-wrap items-center gap-2">
				<Button label="Create Time Table" icon-left="lucide-calendar-plus" variant="outline" @click="openCreate('createTimeTable')" />
				<Button label="Combine Class" icon-left="lucide-combine" variant="outline" @click="openCreate('createCombinedClass')" />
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
		/>

		<LoadProgress v-if="searching" :steps="steps" label="Time Table loaded" />

		<!-- Error -->
		<div v-if="loadError" class="flex flex-wrap items-start gap-3 rounded-lg border border-outline-red-1 bg-surface-red-2 px-4 py-3" role="alert">
			<span class="lucide-circle-alert mt-0.5 size-4 shrink-0 text-ink-red-4" />
			<div class="min-w-0 flex-1">
				<div class="text-p-base font-medium text-ink-gray-9">Could not load the Time Table</div>
				<div class="mt-0.5 text-p-sm text-ink-gray-7">{{ loadError }}</div>
			</div>
			<Button label="Retry" icon-left="lucide-rotate-cw" @click="load()" />
		</div>

		<!-- Before the first Search -->
		<div v-else-if="!applied" class="flex flex-col items-center gap-2 rounded-lg border border-dashed border-outline-gray-2 px-6 py-16 text-center">
			<span class="lucide-calendar-search size-8 text-ink-gray-4" aria-hidden="true" />
			<div class="text-base-medium text-ink-gray-8">Choose a term and press Search</div>
			<div class="max-w-md text-p-sm text-ink-gray-6">
				Pick the Academic Year and Term, narrow down by programme, year, section, course or faculty if you like,
				then Search to see the sessions on the calendar.
			</div>
		</div>

		<!-- Results -->
		<section v-else class="flex flex-col gap-3" aria-label="Sessions">
			<!-- Summary on the left, legend and hint on the right -->
			<div class="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-1 text-p-sm text-ink-gray-6">
				<div class="flex items-center gap-3">
					<span><b class="text-ink-gray-9">{{ sessionList.length }}</b> {{ sessionList.length === 1 ? "session" : "sessions" }}</span>
					<template v-if="cancelledCount">
						<span class="h-3 w-px bg-outline-gray-2" aria-hidden="true" />
						<span>{{ cancelledCount }} cancelled</span>
					</template>
				</div>
				<div class="flex flex-wrap items-center gap-x-4 gap-y-2">
					<span class="flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-surface-amber-3" aria-hidden="true" />Cancelled</span>
					<span class="flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-surface-pink-3" aria-hidden="true" />Holiday or event</span>
					<span class="text-ink-gray-5 max-lg:hidden">Click a session for details · right-click for actions</span>
				</div>
			</div>
			<div v-if="stale" class="flex items-center gap-2 rounded-md bg-surface-gray-2 px-3 py-2 text-p-sm text-ink-gray-7" role="status">
				<span class="lucide-info size-4 shrink-0" aria-hidden="true" />
				The filters have changed. Press Search to update the calendar.
			</div>
			<div v-if="!sessionList.length && !searching" class="rounded-md bg-surface-gray-2 px-3 py-2 text-p-sm text-ink-gray-7" role="status">
				No sessions match these filters in {{ termLabel(applied.academic_term) }}.
			</div>
			<!-- The Calendar draws its toolbar with no padding of its own -->
			<div class="h-[calc(100vh-150px)] min-h-[560px] overflow-hidden rounded-lg border border-outline-gray-2 bg-surface-white px-4 pb-2 pt-4 sm:px-5 sm:pt-5">
				<SessionCalendar ref="calendar" :events="events" :sessions="sessionMap" :can="boot.can" @action="onAction" />
			</div>
		</section>
	</div>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from "vue";
import { Button, createResource } from "frappe-ui";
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
watch(term, (t) => {
	Object.assign(filters, EMPTY_FILTERS);
	if (t) options.reload();
}, { immediate: true });

function clearFilters() {
	Object.assign(filters, EMPTY_FILTERS);
}

// ---- Search: sessions and Institutional Calendar days, with a two-step progress bar
const sessions = createResource({ url: `${props.api}.get_sessions`, method: "GET" });
const days = createResource({ url: `${props.api}.get_calendar_days`, method: "GET" });
const searching = ref(false);
const loadError = ref("");
const steps = computed(() => [
	{ label: "Sessions", done: !sessions.loading },
	{ label: "Holidays and events", done: !days.loading },
]);

function search() {
	if (!term.value) return;
	applied.value = { ...filters, academic_term: term.value, combined_only: filters.combined_only ? 1 : 0 };
	load({ jump: true });
}

/** Fetch for the applied filters. jump: show the term on the calendar
 * (today when it falls in the term, else its first day). */
async function load({ jump = false } = {}) {
	if (!applied.value) return;
	searching.value = true;
	loadError.value = "";
	try {
		await Promise.all([
			sessions.submit({ filters: JSON.stringify(applied.value) }),
			days.submit({ academic_term: applied.value.academic_term }),
		]);
		// A resource may keep its error rather than throw it
		const failed = sessions.error || days.error;
		if (failed) loadError.value = errorText(failed) || "Try again.";
	} catch (e) {
		loadError.value = errorText(e) || "Try again.";
	} finally {
		searching.value = false;
	}
	if (jump && !loadError.value) {
		await nextTick();
		calendar.value?.goTo(startDate(applied.value.academic_term));
	}
}

const sessionList = computed(() => sessions.data || []);
const sessionMap = computed(() => new Map(sessionList.value.map((s) => [s.name, s])));
const events = computed(() => [...sessionList.value.map(toEvent), ...(days.data || []).map(dayToEvent)]);
const cancelledCount = computed(() => sessionList.value.filter((s) => s.cancelled).length);
const stale = computed(() => applied.value && !searching.value && (term.value !== applied.value.academic_term
	|| Object.keys(EMPTY_FILTERS).some((k) => String(filters[k] ? (k === "combined_only" ? 1 : filters[k]) : "") !== String(applied.value[k] || ""))));

// ---- Actions: the desk dialogs; reload once something changed
function onAction({ type, session }) {
	if (type === "openRecord") return props.actions.openRecord(session);
	props.actions[type](session, () => load());
}
function openCreate(type) {
	props.actions[type](() => load());
}

// ---- labels
const termInfo = (name) => props.boot.terms.find((t) => t.value === name);
const termLabel = (name) => termInfo(name)?.label || name;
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
