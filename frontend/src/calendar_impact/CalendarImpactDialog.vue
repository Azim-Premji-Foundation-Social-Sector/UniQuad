<template>
	<!-- Classes on the dates of an Institutional Calendar entry: review them,
	     choose to reschedule (same time, new date), cancel or delete each, then
	     apply with live progress (session_batch.py). -->
	<StepDialog
		v-model:open="openModel"
		v-model:step="step"
		title="Time Table check"
		icon="lucide-calendar-clock"
		:subtitle="`${entry.type}: ${entry.title}`"
		:steps="steps"
		:heading="heading"
		:description="description"
		:dismissible="!runner.state.running"
	>
		<!-- 1. Review -->
		<div v-if="step === 'review'" class="flex flex-col gap-4">
			<Alert v-if="loadError" theme="red" title="Could not check the Time Table" :description="loadError" />
			<div
				v-if="!sessions.length"
				class="flex flex-col items-center gap-2 rounded-xl border border-dashed border-outline-gray-2 px-6 py-12 text-center"
				role="status"
			>
				<span class="lucide-calendar-check size-7 text-ink-gray-4" aria-hidden="true" />
				<div class="text-base font-medium text-ink-gray-9">No classes on these dates</div>
				<p class="max-w-sm text-p-sm text-ink-gray-6">Every class scheduled on {{ entry.title }} has been moved, cancelled or deleted.</p>
			</div>
			<template v-else>
				<Alert
					theme="amber"
					:title="`${plural(sessions.length, 'class')} scheduled while ${entry.title} is on`"
					:description="lockedCount ? `Choose the ones to change. ${plural(lockedCount, 'class')} with attendance taken cannot be changed.` : 'Choose the ones to change; untick a class to leave it as it is.'"
				/>
				<SessionPickList v-model="picked" :sessions="sessions" />
			</template>
		</div>

		<!-- 2. Plan -->
		<div v-else-if="step === 'plan'" class="flex flex-col gap-4">
			<div class="flex flex-col gap-4 rounded-lg border border-outline-gray-2 p-4">
				<div class="flex flex-col gap-1.5">
					<span class="text-p-sm font-medium text-ink-gray-8">For all selected classes</span>
					<TabButtons v-model="sharedAction" :options="actionOptions" class="self-start" />
				</div>
				<div v-if="uses('reschedule')" class="grid gap-1.5 sm:grid-cols-[18rem_1fr] sm:items-end sm:gap-4">
					<DatePicker format="DD-MM-YYYY" v-model="sharedDate" label="New date" :min="today" :is-date-unavailable="isBlocked" placeholder="Pick a date" />
					<span class="text-p-xs text-ink-gray-5 sm:pb-2">Same time, new date. Each class is checked for its venue, faculty and holidays.</span>
				</div>
				<FormControl
					v-if="uses('cancel')"
					v-model="reason"
					type="textarea"
					label="Reason for cancelling"
					:rows="2"
					required
					placeholder="Why the classes are cancelled"
				/>
			</div>

			<Alert v-if="notice" :theme="notice.theme" :title="notice.title" />

			<SessionPickList v-model="picked" :sessions="planSessions" :status-of="planStatus">
				<template #row="{ session, picked: on }">
					<div v-if="on" class="flex flex-wrap items-center gap-2 pl-7 sm:pl-0">
						<Select
							:model-value="actionOf(session)"
							:options="selectOptions"
							side="bottom"
							size="sm"
							class="w-36"
							:aria-label="`Action for ${session.course_name || session.title}`"
							@update:model-value="(v) => setRow(session, { action: v })"
						/>
						<DatePicker
							format="DD-MM-YYYY"
							v-if="actionOf(session) === 'reschedule'"
							:model-value="dateOf(session)"
							size="sm"
							:min="today"
							:is-date-unavailable="isBlocked"
							placeholder="New date"
							class="w-40"
							:aria-label="`New date for ${session.course_name || session.title}`"
							@update:model-value="(v) => setRow(session, { date: v })"
						/>
					</div>
				</template>
			</SessionPickList>
		</div>

		<!-- 3. Apply -->
		<div v-else class="flex flex-col gap-4">
			<template v-if="phase === 'confirm'">
				<div class="grid gap-3 sm:grid-cols-3">
					<div v-for="c in actionCounts" :key="c.value" class="rounded-lg border border-outline-gray-2 p-3">
						<div class="flex items-center gap-2 text-p-sm text-ink-gray-6">
							<span :class="[c.glyph, 'size-4']" aria-hidden="true" />{{ c.label }}
						</div>
						<div class="mt-1 text-2xl font-semibold tabular-nums text-ink-gray-9">{{ c.count }}</div>
					</div>
				</div>
				<Alert
					v-if="counts.delete"
					theme="red"
					:title="`${plural(counts.delete, 'class')} will be deleted`"
					description="Deleting cannot be undone. Each class's Attendance Session and Google Calendar event go with it."
				/>
			</template>
			<RunProgress
				v-else
				:state="runner.state"
				:names="sent.map((a) => a.name)"
				running-label="Applying changes"
				done-label="Changed"
				@stop="runner.stop"
			/>
			<SessionPickList :model-value="listedNames" :sessions="applySessions" :status-of="applyStatus" readonly />
		</div>

		<template #actions>
			<template v-if="step === 'review'">
				<Button label="Close" @click="openModel = false" />
				<Button
					v-if="sessions.length"
					label="Next: Choose Action"
					variant="solid"
					icon-right="lucide-arrow-right"
					:disabled="!picked.size || !actionOptions.some((o) => !o.disabled)"
					@click="toPlan"
				/>
			</template>
			<template v-else-if="step === 'plan'">
				<Button label="Back" icon-left="lucide-arrow-left" @click="step = 'review'" />
				<Button label="Review Changes" variant="solid" icon-right="lucide-arrow-right" :disabled="!planReady" @click="toApply" />
			</template>
			<template v-else-if="phase === 'confirm'">
				<Button label="Back" icon-left="lucide-arrow-left" @click="step = 'plan'" />
				<Button label="Apply Changes" variant="solid" :theme="counts.delete ? 'red' : 'gray'" icon-left="lucide-check" @click="apply()" />
			</template>
			<template v-else-if="phase === 'done'">
				<Button v-if="failed.length" label="Retry Failed" icon-left="lucide-rotate-cw" @click="apply(failed)" />
				<Button label="Check Again" icon-left="lucide-refresh-cw" :loading="reloading" @click="checkAgain" />
				<Button label="Close" variant="solid" @click="openModel = false" />
			</template>
		</template>
	</StepDialog>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { Alert, Button, DatePicker, FormControl, frappeRequest, Select, TabButtons } from "frappe-ui";
import { runStatus, useBatchRunner } from "@/timetable/batchRunner.js";
import { planNotice, useMoveChecks } from "@/timetable/moveChecks.js";
import { errorText } from "@/timetable/sessionLoader.js";
import { formatDay } from "@/timetable/sessions.js";
import RunProgress from "@/timetable/components/RunProgress.vue";
import SessionPickList from "@/timetable/components/SessionPickList.vue";
import StepDialog from "@/timetable/components/StepDialog.vue";

const props = defineProps({
	api: { type: String, required: true }, // session_impact module
	initial: { type: Object, required: true }, // get_calendar_impact() result
	onClosed: { type: Function, required: true }, // (changed count) after the dialog closes
});

const ACTIONS = [
	{ value: "reschedule", label: "Reschedule", iconLeft: "lucide-calendar-sync", glyph: "lucide-calendar-sync", done: "Rescheduled" },
	{ value: "cancel", label: "Cancel", iconLeft: "lucide-ban", glyph: "lucide-ban", done: "Cancelled" },
	{ value: "delete", label: "Delete", iconLeft: "lucide-trash-2", glyph: "lucide-trash-2", done: "Deleted" },
];

const open = ref(false);
const data = ref(props.initial);
const step = ref("review");
const picked = ref(new Set());
const loadError = ref("");
const reloading = ref(false);
let changed = 0;

onMounted(() => {
	reset();
	open.value = true;
});

const entry = computed(() => data.value.entry);
const sessions = computed(() => data.value.sessions || []);
const can = computed(() => data.value.can || {});
const today = computed(() => data.value.today);
const blocked = computed(() => new Set(entry.value.dates));
const lockedCount = computed(() => sessions.value.filter((s) => s.locked).length);

// While applying, the dialog stays open; Stop ends the run first.
const openModel = computed({
	get: () => open.value,
	set: (v) => {
		if (!v && runner.state.running) return;
		open.value = v;
		if (!v) setTimeout(() => props.onClosed(changed), 300); // after the closing animation
	},
});

function reset() {
	picked.value = new Set(sessions.value.filter((s) => !s.locked).map((s) => s.name));
	Object.keys(rows).forEach((k) => delete rows[k]);
	clearChecks();
	sharedAction.value = actionOptions.value.find((o) => !o.disabled)?.value || "reschedule";
	sharedDate.value = "";
	reason.value = `${entry.value.type}: ${entry.value.title}`;
	phase.value = "confirm";
	sent.value = [];
	step.value = "review";
}

// ---- 1. Review
const whenText = computed(() => {
	const e = entry.value;
	const range = e.start_date === e.end_date ? formatDay(e.start_date) : `${formatDay(e.start_date)} to ${formatDay(e.end_date)}`;
	if (e.type === "Weekly Off") return `${e.type} · every ${e.weekly_off_days.join(", ")} · ${range}`;
	return `${e.type} · ${range}`;
});

// ---- 2. Plan: one action (and date) for all, any row changed on its own
const actionOptions = computed(() =>
	ACTIONS.map((a) => ({ value: a.value, label: a.label, iconLeft: a.iconLeft, disabled: a.value === "delete" ? !can.value.delete : !can.value.write })),
);
const selectOptions = computed(() => actionOptions.value.map(({ value, label, disabled }) => ({ value, label, disabled })));
const sharedAction = ref("reschedule");
const sharedDate = ref("");
const reason = ref("");
const rows = reactive({}); // name -> { action, date } set on the row
const planSessions = ref([]); // the classes picked when the plan step opened

function toPlan() {
	planSessions.value = sessions.value.filter((s) => picked.value.has(s.name));
	step.value = "plan";
}

const actionOf = (s) => rows[s.name]?.action || sharedAction.value;
const dateOf = (s) => rows[s.name]?.date || sharedDate.value;
const isBlocked = (d) => blocked.value.has(d.format("YYYY-MM-DD"));
const uses = (action) => sharedAction.value === action || planned.value.some((s) => actionOf(s) === action);
const planned = computed(() => planSessions.value.filter((s) => picked.value.has(s.name)));

function setRow(s, change) {
	rows[s.name] = { ...rows[s.name], ...change };
}

/** Each class to reschedule is checked on its date as soon as the date is set. */
const toCheck = computed(() =>
	planned.value
		.filter((s) => actionOf(s) === "reschedule" && dateOf(s) && !blocked.value.has(dateOf(s)))
		.map((s) => ({ name: s.name, date: dateOf(s) })),
);
const { moveState, clear: clearChecks } = useMoveChecks(toCheck);

/** Whether a planned class can go ahead, and what its row says. */
function planState(s) {
	const action = actionOf(s);
	if (action === "delete") return { ready: true, tone: "gray", label: "Will be deleted", icon: "lucide-trash-2" };
	if (action === "cancel") {
		return reason.value.trim()
			? { ready: true, tone: "gray", label: "Will be cancelled (stays on the calendar)", icon: "lucide-ban" }
			: { ready: false, tone: "amber", label: "Enter the reason for cancelling", icon: "lucide-circle-alert" };
	}
	const date = dateOf(s);
	if (date && blocked.value.has(date)) return { ready: false, tone: "red", label: `${formatDay(date)} is part of ${entry.value.title}`, icon: "lucide-circle-x" };
	return moveState(s.name, date);
}
const planStatus = (s) => (picked.value.has(s.name) ? planState(s) : null);
const planReady = computed(() => planned.value.length > 0 && planned.value.every((s) => planState(s).ready));
const notice = computed(() => planNotice(planned.value.map(planState), "class"));

// ---- 3. Apply
const runner = useBatchRunner();
const phase = ref("confirm"); // confirm -> running -> done
const sent = ref([]); // the actions sent in the last run

const counts = computed(() => {
	const out = { reschedule: 0, cancel: 0, delete: 0 };
	for (const s of planned.value) out[actionOf(s)]++;
	return out;
});
const actionCounts = computed(() => ACTIONS.map((a) => ({ ...a, count: counts.value[a.value] })));

function toApply() {
	phase.value = "confirm";
	step.value = "apply";
}

const applySessions = computed(() => {
	const names = phase.value === "confirm" ? new Set(planned.value.map((s) => s.name)) : new Set(sent.value.map((a) => a.name));
	return planSessions.value.filter((s) => names.has(s.name));
});
const listedNames = computed(() => new Set(applySessions.value.map((s) => s.name)));
const failed = computed(() => sent.value.filter((a) => runner.state.results[a.name] && !runner.state.results[a.name].ok));

function describe(action) {
	if (action.action === "reschedule") return `Move to ${formatDay(action.date)}`;
	return ACTIONS.find((a) => a.value === action.action).label;
}

function applyStatus(s) {
	const action = sent.value.find((a) => a.name === s.name);
	if (phase.value === "confirm" || !action) {
		const plan = { name: s.name, action: actionOf(s), date: dateOf(s) };
		return { tone: "gray", label: describe(plan), icon: ACTIONS.find((a) => a.value === plan.action).glyph };
	}
	const done = ACTIONS.find((a) => a.value === action.action).done;
	return runStatus(runner.state, s.name, action.action === "reschedule" ? `${done} to ${formatDay(action.date)}` : done);
}

async function apply(actions = null) {
	sent.value =
		actions ||
		planned.value.map((s) => ({
			name: s.name,
			action: actionOf(s),
			date: actionOf(s) === "reschedule" ? dateOf(s) : undefined,
			reason: actionOf(s) === "cancel" ? reason.value.trim() : undefined,
		}));
	phase.value = "running";
	const results = await runner.run("apply_session_actions", "actions", sent.value);
	changed += sent.value.filter((a) => results[a.name]?.ok).length;
	phase.value = "done";
}

/** Read the entry's classes again and start over. */
async function checkAgain() {
	reloading.value = true;
	loadError.value = "";
	try {
		data.value = await frappeRequest({ url: `${props.api}.get_calendar_impact`, method: "GET", params: { entry: entry.value.name } });
		reset();
	} catch (e) {
		loadError.value = errorText(e);
		step.value = "review";
	} finally {
		reloading.value = false;
	}
}

const heading = computed(() => {
	if (step.value === "review") return sessions.value.length ? `${plural(sessions.value.length, "class")} on ${entry.value.title}` : entry.value.title;
	if (step.value === "plan") return "Choose what to do";
	return { confirm: "Apply changes", running: "Applying changes", done: "Done" }[phase.value];
});
const description = computed(() => {
	if (step.value === "review") return whenText.value;
	return step.value === "plan" ? "Pick an action for all the classes, then change any class on its own." : "";
});

const steps = computed(() => {
	const busy = runner.state.running;
	const started = phase.value !== "confirm";
	return [
		{ value: "review", label: "Review classes", done: step.value !== "review", disabled: busy || started },
		{ value: "plan", label: "Choose action", done: step.value === "apply", disabled: busy || started || !planSessions.value.length },
		{ value: "apply", label: "Apply", done: phase.value === "done", disabled: busy || !planReady.value },
	];
});

function plural(n, word) {
	return `${n} ${n === 1 ? word : `${word}es`}`;
}
</script>
