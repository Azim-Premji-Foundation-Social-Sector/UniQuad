<template>
	<!-- Delete / Swap Sessions: pick dates, pick the sessions, then delete them
	     or move them to another date at the same time, with live progress.
	     Uses the page filters. Each session is deleted or moved as the Edit
	     dialog does for "this session" (session_batch.py), so sessions with
	     attendance taken are kept. -->
	<StepDialog
		v-model:open="openModel"
		v-model:step="step"
		title="Delete / Swap Sessions"
		icon="lucide-calendar-cog"
		:subtitle="term.label"
		:steps="steps"
		:heading="heading"
		:description="description"
		:dismissible="!runner.state.running"
	>
		<template v-if="modeOptions.length > 1" #tabs>
			<TabButtons v-model="mode" :options="modeOptions" class="self-start" />
		</template>

		<!-- 1. Dates -->
		<div v-if="step === 'dates'" class="flex flex-col gap-5">
			<div class="grid gap-4 sm:grid-cols-2">
				<DatePicker format="DD-MM-YYYY" v-model="fromDate" label="From" :min="term.start_date" :max="term.end_date" :clearable="false" placeholder="From date" />
				<DatePicker format="DD-MM-YYYY" v-model="toDate" label="To" :min="fromDate || term.start_date" :max="term.end_date" :clearable="false" placeholder="To date" />
			</div>
			<p class="-mt-3 text-p-sm text-ink-gray-6">{{ rangeText }}</p>

			<div class="rounded-lg border border-outline-gray-2 p-4">
				<div class="text-p-sm font-medium text-ink-gray-8">Filters used</div>
				<div class="mt-2 flex flex-wrap gap-1.5">
					<Badge v-for="f in filterChips" :key="f" :label="f" theme="gray" variant="subtle" />
				</div>
				<p class="mt-2 text-p-xs text-ink-gray-5">Change them on the page (and Search) to narrow down the sessions.</p>
			</div>

			<Alert v-if="dateError" theme="red" :title="dateError" />
			<Alert v-if="list.error" theme="red" title="Could not list the sessions" :description="list.error" />
		</div>

		<!-- 2. Select (and, to swap, the new dates) -->
		<div v-else-if="step === 'select'" class="flex flex-col gap-4">
			<div
				v-if="!list.sessions.length"
				class="flex flex-col items-center gap-2 rounded-xl border border-dashed border-outline-gray-2 px-6 py-12 text-center"
				role="status"
			>
				<span class="lucide-calendar-check size-7 text-ink-gray-4" aria-hidden="true" />
				<div class="text-base font-medium text-ink-gray-9">No sessions on these dates</div>
				<p class="max-w-sm text-p-sm text-ink-gray-6">Nothing matches the page filters between {{ rangeText }}.</p>
				<Button label="Change Dates" class="mt-1" @click="step = 'dates'" />
			</div>
			<template v-else>
				<div v-if="swapping" class="grid gap-1.5 rounded-lg border border-outline-gray-2 p-4 sm:grid-cols-[18rem_1fr] sm:items-end sm:gap-4">
					<DatePicker
						format="DD-MM-YYYY"
						v-model="sharedDate"
						label="New date for all"
						:min="moveMin"
						:max="term.end_date"
						placeholder="Pick a date"
					/>
					<span class="text-p-xs text-ink-gray-5 sm:pb-2">
						Same time, new date. Change any session's date on its row. Each is checked for its venue, faculty and holidays.
					</span>
				</div>
				<Alert v-if="swapping && swapNotice" :theme="swapNotice.theme" :title="swapNotice.title" />
				<SessionPickList v-model="picked" :sessions="list.sessions" :status-of="swapping ? swapStatus : null" :lock-cancelled="swapping">
					<template v-if="swapping" #row="{ session, picked: on }">
						<DatePicker
							format="DD-MM-YYYY"
							v-if="on"
							:model-value="dateOf(session)"
							size="sm"
							:min="moveMin"
							:max="term.end_date"
							placeholder="New date"
							class="ml-7 w-40 sm:ml-0"
							:aria-label="`New date for ${session.course_name || session.title}`"
							@update:model-value="(v) => (rows[session.name] = v)"
						/>
					</template>
				</SessionPickList>
			</template>
		</div>

		<!-- 3. Delete or Swap -->
		<div v-else class="flex flex-col gap-4">
			<template v-if="phase === 'confirm'">
				<Alert
					v-if="swapping"
					theme="blue"
					:title="`Move ${plural(picked.size)}?`"
					description="Each keeps its time, venue and faculty, and its Attendance Session moves with it. The series it belongs to stays as it is for its other dates."
				/>
				<template v-else>
					<Alert
						theme="red"
						:title="`Delete ${plural(picked.size)}?`"
						description="This cannot be undone. Each session's Attendance Session and Google Calendar event go with it; the series it belongs to stays intact for its other dates."
					/>
					<p v-if="cancelledPicked" class="text-p-sm text-ink-gray-6">
						{{ plural(cancelledPicked) }} of these {{ cancelledPicked === 1 ? "is" : "are" }} already cancelled and will be removed too.
					</p>
				</template>
			</template>
			<RunProgress
				v-else
				:state="runner.state"
				:names="sent.map((a) => a.name)"
				:running-label="swapping ? 'Moving sessions' : 'Deleting sessions'"
				:done-label="swapping ? 'Moved' : 'Deleted'"
				@stop="runner.stop"
			/>
			<SessionPickList :model-value="runNames" :sessions="runSessions" :status-of="applyStatus" readonly />
		</div>

		<template #actions>
			<template v-if="step === 'dates'">
				<Button label="Close" @click="openModel = false" />
				<Button
					label="Find Sessions"
					variant="solid"
					icon-left="lucide-search"
					:loading="list.loading"
					:disabled="!!dateError || !fromDate || !toDate"
					@click="findSessions"
				/>
			</template>
			<template v-else-if="step === 'select'">
				<Button label="Back" icon-left="lucide-arrow-left" @click="step = 'dates'" />
				<Button
					v-if="swapping"
					label="Review Swap"
					variant="solid"
					icon-right="lucide-arrow-right"
					:disabled="!swapReady"
					@click="toApply"
				/>
				<Button v-else :label="`Delete ${plural(picked.size)}`" variant="solid" theme="red" :disabled="!picked.size" @click="toApply" />
			</template>
			<template v-else-if="phase === 'confirm'">
				<Button label="Back" icon-left="lucide-arrow-left" @click="step = 'select'" />
				<Button
					v-if="swapping"
					:label="`Move ${plural(picked.size)}`"
					variant="solid"
					icon-left="lucide-calendar-sync"
					@click="run()"
				/>
				<Button v-else :label="`Delete ${plural(picked.size)}`" variant="solid" theme="red" icon-left="lucide-trash-2" @click="run()" />
			</template>
			<template v-else-if="phase === 'done'">
				<Button v-if="failed.length" label="Retry Failed" icon-left="lucide-rotate-cw" @click="run(failed)" />
				<Button :label="swapping ? 'Swap More' : 'Delete More'" @click="startOver" />
				<Button label="Close" variant="solid" @click="openModel = false" />
			</template>
		</template>
	</StepDialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Alert, Badge, Button, DatePicker, frappeRequest, TabButtons } from "frappe-ui";
import { runStatus, useBatchRunner } from "../batchRunner.js";
import { planNotice, useMoveChecks } from "../moveChecks.js";
import { errorText } from "../sessionLoader.js";
import { formatDay } from "../sessions.js";
import RunProgress from "./RunProgress.vue";
import SessionPickList from "./SessionPickList.vue";
import StepDialog from "./StepDialog.vue";

const props = defineProps({
	api: { type: String, required: true },
	filters: { type: Object, required: true }, // the page filters (academic_term, programme, …)
	filterChips: { type: Array, required: true }, // ["Term: …", "Section: A", …]
	term: { type: Object, required: true }, // { label, start_date, end_date }
	today: { type: String, required: true },
	can: { type: Object, required: true }, // { delete, write }
});
const open = defineModel("open", { type: Boolean, default: false });
const emit = defineEmits(["done"]); // ({ deleted, moved }) on close, when any

const step = ref("dates");
const mode = ref("delete"); // delete | swap
const fromDate = ref("");
const toDate = ref("");
const list = reactive({ loading: false, error: "", sessions: [], from: "", to: "" });
const picked = ref(new Set());
const phase = ref("confirm"); // confirm -> running -> done
const runner = useBatchRunner();
const sent = ref([]); // the actions sent in the last run
const totals = { deleted: 0, moved: 0 };

const swapping = computed(() => mode.value === "swap");
const modeOptions = computed(() => {
	const out = [];
	if (props.can.delete) out.push({ value: "delete", label: "Delete", iconLeft: "lucide-trash-2", disabled: runner.state.running });
	if (props.can.write) out.push({ value: "swap", label: "Swap", iconLeft: "lucide-calendar-sync", disabled: runner.state.running });
	return out;
});

// While running, the dialog stays open; Stop ends the run first.
const openModel = computed({
	get: () => open.value,
	set: (v) => {
		if (!v && runner.state.running) return;
		open.value = v;
	},
});

watch(open, (v) => {
	if (v) reset();
	else if (totals.deleted || totals.moved) emit("done", { ...totals });
});

function reset() {
	const day = clampToTerm(props.today);
	fromDate.value = day;
	toDate.value = day;
	mode.value = modeOptions.value[0]?.value || "delete";
	totals.deleted = 0;
	totals.moved = 0;
	startOver();
}

/** Back to the dates: done sessions are gone or moved, so the list is read again. */
function startOver() {
	Object.assign(list, { loading: false, error: "", sessions: [], from: "", to: "" });
	picked.value = new Set();
	clearPlan();
	step.value = "dates";
}

function clearPlan() {
	Object.keys(rows).forEach((k) => delete rows[k]);
	sharedDate.value = "";
	phase.value = "confirm";
	sent.value = [];
}

// Switching Delete / Swap keeps the list unless a run changed it
watch(mode, () => {
	if (phase.value !== "confirm") return startOver();
	if (swapping.value) picked.value = new Set([...picked.value].filter((n) => !byName.value.get(n)?.cancelled));
	if (step.value === "apply") step.value = "select";
});

function clampToTerm(day) {
	const { start_date: start, end_date: end } = props.term;
	if (!day || (start && day < start)) return start || day;
	if (end && day > end) return end;
	return day;
}

// ---- 1. Dates
watch(fromDate, (d) => {
	if (d && toDate.value && toDate.value < d) toDate.value = d; // keep To in step
});

const dateError = computed(() => (fromDate.value && toDate.value && toDate.value < fromDate.value ? "The To date cannot be before the From date." : ""));
const rangeText = computed(() => describeRange(fromDate.value, toDate.value));

function describeRange(from, to) {
	if (!from || !to) return "Choose both dates.";
	return from === to ? formatDay(from) : `${formatDay(from)} to ${formatDay(to)}`;
}

async function findSessions() {
	list.loading = true;
	list.error = "";
	try {
		const r = await frappeRequest({
			url: `${props.api}.get_sessions_by_date`,
			method: "GET",
			params: { filters: JSON.stringify(props.filters), from_date: fromDate.value, to_date: toDate.value },
		});
		Object.assign(list, { sessions: r.sessions, from: fromDate.value, to: toDate.value });
		picked.value = new Set(r.sessions.filter((s) => !s.locked && !(swapping.value && s.cancelled)).map((s) => s.name));
		clearPlan();
		step.value = "select";
	} catch (e) {
		list.error = errorText(e);
	} finally {
		list.loading = false;
	}
}

// ---- 2. Select, and the new dates to swap to
const byName = computed(() => new Map(list.sessions.map((s) => [s.name, s])));
const pickedSessions = computed(() => list.sessions.filter((s) => picked.value.has(s.name)));
const lockedCount = computed(() => list.sessions.filter((s) => s.locked).length);
const cancelledPicked = computed(() => pickedSessions.value.filter((s) => s.cancelled).length);

const moveMin = computed(() => (props.term.start_date > props.today ? props.term.start_date : props.today));
const sharedDate = ref("");
const rows = reactive({}); // name -> new date set on the row
const dateOf = (s) => rows[s.name] || sharedDate.value;

const toCheck = computed(() =>
	swapping.value ? pickedSessions.value.filter((s) => dateOf(s)).map((s) => ({ name: s.name, date: dateOf(s) })) : [],
);
const { moveState } = useMoveChecks(toCheck);
const swapStatus = (s) => (picked.value.has(s.name) ? moveState(s.name, dateOf(s)) : null);
const swapStates = computed(() => pickedSessions.value.map((s) => moveState(s.name, dateOf(s))));
const swapReady = computed(() => swapStates.value.length > 0 && swapStates.value.every((st) => st.ready));
const swapNotice = computed(() => planNotice(swapStates.value, "session", "choose another date"));

function toApply() {
	phase.value = "confirm";
	step.value = "apply";
}

// ---- 3. Delete or Swap
const runSessions = computed(() => {
	if (phase.value === "confirm") return pickedSessions.value;
	const names = new Set(sent.value.map((a) => a.name));
	return list.sessions.filter((s) => names.has(s.name));
});
const runNames = computed(() => new Set(runSessions.value.map((s) => s.name)));
const failed = computed(() => sent.value.filter((a) => runner.state.results[a.name] && !runner.state.results[a.name].ok));

function applyStatus(s) {
	if (phase.value === "confirm") {
		return swapping.value ? { tone: "gray", label: `Move to ${formatDay(dateOf(s))}`, icon: "lucide-calendar-sync" } : null;
	}
	const action = sent.value.find((a) => a.name === s.name);
	return runStatus(runner.state, s.name, action?.date ? `Moved to ${formatDay(action.date)}` : "Deleted");
}

async function run(actions = null) {
	sent.value =
		actions ||
		pickedSessions.value.map((s) => (swapping.value ? { name: s.name, action: "reschedule", date: dateOf(s) } : { name: s.name, action: "delete" }));
	phase.value = "running";
	const results = await runner.run("apply_session_actions", "actions", sent.value);
	const ok = sent.value.filter((a) => results[a.name]?.ok).length;
	totals[swapping.value ? "moved" : "deleted"] += ok;
	phase.value = "done";
}

// ---- Steps and headings
const steps = computed(() => {
	const busy = runner.state.running;
	const started = phase.value !== "confirm";
	const ready = swapping.value ? swapReady.value : picked.value.size > 0;
	return [
		{ value: "dates", label: "Choose dates", done: !!list.from, disabled: busy },
		{ value: "select", label: swapping.value ? "Select and set dates" : "Select sessions", done: started || step.value === "apply", disabled: busy || !list.from || started },
		{ value: "apply", label: swapping.value ? "Swap" : "Delete", done: phase.value === "done", disabled: busy || !ready },
	];
});

const heading = computed(() => {
	if (step.value === "dates") return "Choose dates";
	if (step.value === "select") return list.from === list.to ? `Sessions on ${formatDay(list.from)}` : "Sessions in the dates";
	if (phase.value === "confirm") return swapping.value ? "Confirm swap" : "Confirm delete";
	if (phase.value === "running") return swapping.value ? "Moving sessions" : "Deleting sessions";
	return "Done";
});

const description = computed(() => {
	if (step.value === "dates") {
		return swapping.value
			? "Sessions between these dates that match the page filters are listed next, to move to another date."
			: "Sessions between these dates that match the page filters are listed next.";
	}
	if (step.value !== "select" || !list.sessions.length) return "";
	const parts = [`${plural(list.sessions.length)} found${list.from !== list.to ? ` from ${describeRange(list.from, list.to)}` : ""}.`];
	parts.push(swapping.value ? "Untick a session to leave it where it is." : "Untick a session to keep it.");
	if (lockedCount.value) parts.push(`${plural(lockedCount.value)} with attendance taken cannot be ${swapping.value ? "moved" : "deleted"}.`);
	return parts.join(" ");
});

function plural(n) {
	return `${n} ${n === 1 ? "session" : "sessions"}`;
}
</script>
