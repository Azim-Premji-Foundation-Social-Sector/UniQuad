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
			<div v-if="boot.can.create || canByDate" class="flex flex-wrap items-center gap-2">
				<Button
					v-if="canByDate"
					label="Delete / Swap"
					icon-left="lucide-calendar-cog"
					variant="outline"
					:disabled="!term"
					@click="byDateOpen = true"
				/>
				<Button
					v-if="boot.can.create"
					label="Create Time Table"
					icon-left="lucide-calendar-plus"
					variant="outline"
					@click="openCreate('createTimeTable', 'Time Table sessions created.')"
				/>
				<Button
					v-if="boot.can.create"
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

		<!-- Only the sessions just created (Open in Time Table after a create) -->
		<div
			v-if="created && applied?.series"
			class="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-outline-gray-2 bg-surface-gray-1 px-4 py-2.5 text-p-sm text-ink-gray-8"
			role="status"
		>
			<div class="flex min-w-0 items-center gap-2">
				<span class="lucide-sparkles size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
				<span class="min-w-0">
					Showing only the sessions just created<template v-if="created.label">: <b class="font-medium text-ink-gray-9">{{ created.label }}</b></template>
				</span>
			</div>
			<Button label="Show all sessions" size="sm" variant="outline" icon-left="lucide-list" @click="showAll" />
		</div>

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
						<template v-if="counts">
							<b class="font-semibold text-ink-gray-9">{{ totalCount.toLocaleString() }}</b>
							{{ totalCount === 1 ? "session" : "sessions" }} in the term
						</template>
						<span v-else class="text-ink-gray-5">Counting sessions…</span>
					</span>
					<template v-if="cancelledCount">
						<span class="h-3.5 w-px bg-outline-gray-2" aria-hidden="true" />
						<span>{{ cancelledCount.toLocaleString() }} cancelled</span>
					</template>
				</div>
				<div class="flex flex-wrap items-center gap-x-4 gap-y-1.5">
					<span class="flex items-center gap-1.5">
						<span class="size-2.5 rounded-sm bg-surface-amber-3" aria-hidden="true" />Cancelled
					</span>
					<span class="flex items-center gap-1.5">
						<span class="size-2.5 rounded-sm bg-surface-pink-3" aria-hidden="true" />Holiday or event
					</span>
					<span v-if="grouped" class="flex items-center gap-1.5">
						<span class="size-2.5 rounded-sm bg-surface-gray-4" aria-hidden="true" />Several sessions in the hour
					</span>
					<span class="text-ink-gray-5 max-lg:hidden">
						{{ grouped ? "Busy view: click a block to list its sessions" : "Click a session for details · right-click for actions" }}
					</span>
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
				v-if="counts && !totalCount && !searching"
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
				<SessionCalendar
					ref="calendar"
					:events="events"
					:sessions="sessionMap"
					:can="boot.can"
					@action="onAction"
					@range="loader.show"
					@grouped="(v) => (grouped = v)"
				/>
				<div
					v-if="viewLoading"
					class="pointer-events-none absolute inset-0 z-10 flex items-center justify-center bg-surface-white/70 backdrop-blur-[1px]"
					aria-hidden="true"
				>
					<div class="flex items-center gap-2 rounded-lg border border-outline-gray-2 bg-surface-white px-3.5 py-2 text-p-sm font-medium text-ink-gray-8 shadow-sm">
						<span class="lucide-rotate-cw size-4 animate-spin text-ink-gray-6" />
						<span>Loading sessions…</span>
					</div>
				</div>
			</div>
		</section>

		<SessionsByDateDialog
			v-if="canByDate && byDateTerm"
			v-model:open="byDateOpen"
			:api="api"
			:filters="byDateFilters"
			:filter-chips="byDateChips"
			:term="byDateTerm"
			:today="boot.today"
			:can="boot.can"
			@done="onByDateDone"
		/>
	</div>
</template>

<script setup>
import { computed, nextTick, onUnmounted, reactive, ref, watch } from "vue";
import { Badge, Button, createResource } from "frappe-ui";
import FilterBar from "./components/FilterBar.vue";
import SessionCalendar from "./components/SessionCalendar.vue";
import SessionsByDateDialog from "./components/SessionsByDateDialog.vue";
import { errorText, useSessionLoader } from "./sessionLoader.js";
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

// ---- Search: the term's counts, then only the weeks on screen (sessionLoader.js)
const loader = useSessionLoader(props.api, (name) => termInfo(name));
const { sessions: sessionMap, counts } = loader;
const days = createResource({ url: `${props.api}.get_calendar_days`, method: "GET" });
const searching = ref(false);
const grouped = ref(false); // the calendar shows hour blocks (a crowded view)
const statusMessage = ref("");
let statusTimer = null;
let searchSeq = 0;

const loadError = computed(() => loader.error.value || errorText(days.error));
const viewLoading = computed(() => searching.value || loader.viewLoading.value);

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
	created.value = null;
	applied.value = { ...filters, academic_term: term.value, combined_only: filters.combined_only ? 1 : 0 };
	load({ jump: true, fresh: true });
}

/** Read for the applied filters. jump: show the term on the calendar (today
 * when it falls in the term, else its first day). fresh: new filters, so
 * clear what is shown; otherwise it stays until the new data arrives. */
async function load({ jump = false, jumpTo = "", fresh = false, successText = "" } = {}) {
	if (!applied.value) return;
	const seq = ++searchSeq;
	searching.value = true;
	days.submit({ academic_term: applied.value.academic_term }).catch(() => null); // shown through days.error
	const done = loader.reload(applied.value, { fresh });
	if (jump) {
		await nextTick();
		calendar.value?.goTo(jumpTo || startDate(applied.value.academic_term));
	}
	await done;
	if (seq !== searchSeq) return;
	searching.value = false;
	if (successText && !loadError.value) notifySuccess(successText);
}

// ---- Sessions just created: Time Table Creation and Combine Class send the
// first session of each series they made (timetable.js show_created)
const created = ref(null); // { academic_term, series, first_date, label }

function showCreated(c) {
	const t = termInfo(c?.academic_term);
	if (!t || !c.series?.length) return;
	year.value = t.academic_year;
	term.value = t.value;
	clearFilters();
	created.value = c;
	applied.value = { ...EMPTY_FILTERS, academic_term: t.value, combined_only: 0, series: c.series };
	load({ jump: true, jumpTo: c.first_date, fresh: true });
}

function showAll() {
	created.value = null;
	search();
}

defineExpose({ showCreated });

// The filter bar no longer matches the last Search
const stale = computed(() => {
	const a = applied.value;
	if (!a || a.series) return false;
	if (a.academic_term !== term.value) return true;
	return Object.keys(EMPTY_FILTERS).some((k) => filterKey(k, a[k]) !== filterKey(k, filters[k]));
});
// One spelling per filter value: Combined only is 0/1 when applied, false/true in the bar
const filterKey = (k, v) => (k === "combined_only" ? (Number(v) ? "1" : "0") : String(v ?? ""));
const hasAppliedNarrowFilters = computed(() => {
	const a = applied.value;
	return !!a && (!!a.series || Object.keys(EMPTY_FILTERS).some((k) => k !== "combined_only" ? !!a[k] : !!Number(a[k])));
});

const dayEvents = computed(() => (days.data || []).map(dayToEvent));
const eventOf = new WeakMap(); // session -> calendar event, so unchanged sessions keep theirs
const events = computed(() => {
	const out = [];
	for (const s of sessionMap.value.values()) {
		if (!eventOf.has(s)) eventOf.set(s, toEvent(s));
		out.push(eventOf.get(s));
	}
	return out.concat(dayEvents.value);
});
const totalCount = computed(() => counts.value?.total ?? 0);
const cancelledCount = computed(() => counts.value?.cancelled ?? 0);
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

// ---- Delete / Swap Sessions: the dates and the filters of the last Search
// (or the filter bar before the first one)
const canByDate = computed(() => props.boot.can.delete || props.boot.can.write);
const byDateOpen = ref(false);
const byDateFilters = computed(() =>
	applied.value || { ...filters, academic_term: term.value, combined_only: filters.combined_only ? 1 : 0 },
);
const byDateTerm = computed(() => termInfo(byDateFilters.value.academic_term));
const byDateChips = computed(() => {
	const f = byDateFilters.value;
	const o = options.data || {};
	const label = (list, v) => (list || []).find((x) => String(x.value) === String(v))?.label || v;
	const chips = [`Term: ${termLabel(f.academic_term)}`];
	if (f.series) chips.push(`Just created${created.value?.label ? `: ${created.value.label}` : ""}`);
	if (f.programme) chips.push(`Programme: ${label(o.programmes, f.programme)}`);
	if (f.year_no) chips.push(`Year ${f.year_no}`);
	if (f.section) chips.push(`Section ${label(o.sections, f.section)}`);
	if (f.course) chips.push(`Course: ${label(o.courses, f.course)}`);
	if (f.faculty) chips.push(`Faculty: ${label(o.faculty, f.faculty)}`);
	if (f.combined_only) chips.push("Combined classes only");
	if (chips.length === 1) chips.push("All programmes, sections and faculty");
	return chips;
});
function onByDateDone({ deleted, moved }) {
	const count = (n, what) => n && `${n} ${n === 1 ? "session" : "sessions"} ${what}`;
	const text = `${[count(deleted, "deleted"), count(moved, "moved")].filter(Boolean).join(", ")}.`;
	if (applied.value) load({ successText: text });
	else notifySuccess(text);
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

</script>
