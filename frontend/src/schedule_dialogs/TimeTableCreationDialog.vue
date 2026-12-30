<template>
	<!-- Time Table Creation: recurring sessions for one Class, with one or more
	     time slots per day and an optional venue per slot. Setup, then a
	     preview of every date (bulk_schedule.py), then create. -->
	<StepDialog
		v-model:open="openModel"
		v-model:step="step"
		title="Time Table Creation"
		icon="lucide-calendar-plus"
		:subtitle="cls ? `${cls.course_name} · ${cls.class_name}` : 'Pick a class, its dates and time slots'"
		:steps="steps"
		:dismissible="!busy"
		size="6xl"
		fill
		@after-leave="emit('closed')"
	>
		<!-- 1. Setup -->
		<div v-if="step === 'setup'" class="flex flex-col gap-4">
			<Alert
				v-if="classNames.length > 1"
				theme="blue"
				title="One class at a time"
				description="Several classes were ticked in the list. Time Table Creation schedules one class per run, so pick the class below."
			/>

			<ScheduleFields
				:schedule="schedule"
				:show-errors="showErrors"
				till-description="Set to the Academic Term's end when a class is picked."
			>
				<template #lead>
					<FormSection title="Class">
						<Alert v-if="clsError" theme="red" title="Could not load the class" :description="clsError">
							<template #actions><Button label="Retry" size="sm" @click="setClass(clsName)" /></template>
						</Alert>
						<div v-if="clsLoading" class="flex flex-col gap-2 rounded-5 bg-surface-gray-1 p-3" aria-busy="true">
							<Skeleton class="h-4 w-56 rounded-3" />
							<Skeleton class="h-3.5 w-40 rounded-3" />
							<Skeleton class="mt-1 h-7 w-full rounded-4" />
						</div>
						<button
							v-else-if="!cls"
							type="button"
							class="flex w-full items-center gap-3 rounded-5 border border-dashed border-outline-gray-3 p-3 text-left hover:border-outline-gray-4 hover:bg-surface-gray-1"
							:aria-invalid="showErrors && !cls"
							@click="pickerOpen = true"
						>
							<span class="flex size-8 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-ink-gray-7" aria-hidden="true">
								<span class="lucide-plus size-4" />
							</span>
							<span class="min-w-0">
								<span class="block text-sm font-medium text-ink-gray-9">Select a class</span>
								<span class="block text-p-xs text-ink-gray-6">Search by course or class ID.</span>
							</span>
						</button>
						<!-- One row: the class, then its faculty for these sessions -->
						<div
							v-else
							class="grid items-start gap-x-4 gap-y-3 rounded-5 bg-surface-gray-1 px-3 py-2.5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]"
						>
							<div class="flex min-w-0 items-start gap-2">
								<div class="min-w-0 flex-1">
									<div class="text-xs text-ink-gray-5">Class</div>
									<div class="truncate text-sm font-semibold text-ink-gray-9" :title="cls.course_name">{{ cls.course_name || "Untitled course" }}</div>
									<div class="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-p-xs text-ink-gray-6">
										<span class="font-mono">{{ cls.class_name }}</span>
										<Badge v-if="cls.group" :label="cls.section ? `Sec ${cls.group}` : cls.group" size="sm" />
										<span v-if="cls.academic_term">{{ cls.academic_term }}</span>
									</div>
								</div>
								<Button label="Change" size="sm" variant="outline" @click="pickerOpen = true" />
								<Button icon="lucide-x" size="sm" variant="ghost" :label="`Remove ${cls.class_name}`" @click="clearClass" />
							</div>
							<FacultyPicker
								v-model="cls.faculty"
								:names="facultyNames"
								label="Faculty"
								description="The first is the lead faculty. Leave empty to use the class's faculty."
							/>
						</div>
						<p v-if="showErrors && !cls && !clsLoading" class="text-p-xs text-ink-red-5" role="alert">Select a class.</p>
					</FormSection>
				</template>
			</ScheduleFields>

			<Alert v-if="previewError" theme="red" title="Could not preview the schedule" :description="previewError" />
		</div>

		<!-- 2. Review, then the progress of the create -->
		<CreateProgress
			v-else-if="step === 'review' && run.state.running"
			:state="run.state"
			:title="`Creating ${plural(plan.summary.create, 'session')}`"
			:subtitle="planSubtitle"
		/>
		<div v-else-if="step === 'review' && plan" class="flex flex-col gap-4">
			<Alert v-if="run.state.error" theme="red" title="The sessions were not created" :description="run.state.error" />
			<PlanSummary :title="cls?.course_name || plan.classes[0]?.course || ''" :subtitle="planSubtitle" :summary="plan.summary" />

			<div class="flex flex-col gap-4">
				<FormSection title="Week preview" description="How the sessions fall in a week. Nothing is saved until you create them.">
					<WeekPreview :sessions="plan.sessions" :start-date="plan.summary.start_date" :end-date="plan.summary.end_date" />
				</FormSection>

				<FormSection title="Sessions" description="Every date with its time, venue and status. Skipped dates show why.">
					<dl class="grid gap-2 text-p-xs sm:grid-cols-2">
						<div>
							<dt class="text-ink-gray-5">Faculty</dt>
							<dd class="text-ink-gray-9">{{ plan.classes[0]?.faculty_name || "–" }}</dd>
						</div>
						<div>
							<dt class="text-ink-gray-5">Venues</dt>
							<dd class="text-ink-gray-9">{{ plan.classes[0]?.venue || "–" }}</dd>
						</div>
					</dl>
					<SessionTable :sessions="plan.sessions" />
				</FormSection>
			</div>
		</div>

		<!-- 3. Done -->
		<CreateResult
			v-else-if="step === 'done' && result"
			:title="`${plural(result.created, 'session')} created`"
			:subtitle="`${cls?.course_name || ''} · ${result.classes.join(', ')}`"
			:warnings="!!result.warnings"
			:details="doneDetails"
			note="The sessions are on the Time Table, with their Attendance Sessions, in the Student and Faculty portals."
		/>

		<template #actions>
			<template v-if="step === 'setup'">
				<span class="mr-auto min-w-0 truncate text-p-xs text-ink-gray-6" aria-live="polite">{{ setupSummary }}</span>
				<Button label="Cancel" @click="openModel = false" />
				<Button label="Preview schedule" variant="solid" icon-right="lucide-arrow-right" :loading="previewing" @click="preview" />
			</template>
			<template v-else-if="step === 'review'">
				<Button label="Back to setup" icon-left="lucide-arrow-left" :disabled="busy" @click="step = 'setup'" />
				<Button
					:label="canCreate ? `Create ${plural(plan.summary.create, 'session')}` : 'Nothing to create'"
					variant="solid"
					icon-left="lucide-calendar-check"
					:disabled="!canCreate"
					:loading="run.state.running"
					@click="create"
				/>
			</template>
			<template v-else>
				<Button label="Open in Time Table" icon-left="lucide-calendar-range" @click="openInTimeTable" />
				<Button label="Done" variant="solid" @click="openModel = false" />
			</template>
		</template>
	</StepDialog>

	<ClassPickerDialog
		v-model:open="pickerOpen"
		single
		:current="cls?.class_name || ''"
		:default-term="cls?.academic_term || ''"
		@pick="(names) => setClass(names[0])"
	/>
</template>

<script setup>
import { computed, onMounted, provide, reactive, ref, watch } from "vue";
import { Alert, Badge, Button, Skeleton } from "frappe-ui";
import StepDialog from "@/timetable/components/StepDialog.vue";
import { BULK, errorText, getClass, getTermEnd, post, venueChecker } from "./api.js";
import { formatRange, openTimeTable, today } from "./desk.js";
import { plural } from "./format.js";
import { useCreateRun } from "./run.js";
import { useSchedule } from "./schedule.js";
import ClassPickerDialog from "./components/ClassPickerDialog.vue";
import CreateProgress from "./components/CreateProgress.vue";
import CreateResult from "./components/CreateResult.vue";
import FacultyPicker from "./components/FacultyPicker.vue";
import FormSection from "./components/FormSection.vue";
import PlanSummary from "./components/PlanSummary.vue";
import ScheduleFields from "./components/ScheduleFields.vue";
import SessionTable from "./components/SessionTable.vue";
import WeekPreview from "./components/WeekPreview.vue";

const props = defineProps({
	classNames: { type: Array, default: () => [] }, // ticked in the Classes list
});
const emit = defineEmits(["done", "closed"]);

provide("checkVenues", venueChecker());

const open = ref(false);
const step = ref("setup");
const schedule = useSchedule(today());
const showErrors = ref(false);

onMounted(() => {
	schedule.setDefaultDay();
	if (props.classNames.length === 1) setClass(props.classNames[0]);
	open.value = true;
});

// ---- Class
const cls = ref(null); // { class_name, course_name, group, section, academic_term, faculty }
const clsName = ref("");
const clsLoading = ref(false);
const clsError = ref("");
const facultyNames = reactive({});
const pickerOpen = ref(false);
let clsSeq = 0;

async function setClass(name) {
	if (!name || (cls.value?.class_name === name && !clsError.value)) return;
	const id = ++clsSeq;
	clsName.value = name;
	clsLoading.value = true;
	clsError.value = "";
	try {
		const c = await getClass(name);
		if (id !== clsSeq) return;
		if (!c) throw new Error(`Class ${name} was not found.`);
		// A class in another term has another end date
		if (cls.value?.academic_term !== c.academic_term) schedule.form.repeats_till = "";
		Object.assign(facultyNames, c.faculty_names);
		cls.value = c;
		defaultRepeatsTill(c.academic_term);
	} catch (e) {
		if (id === clsSeq) clsError.value = errorText(e);
	} finally {
		if (id === clsSeq) clsLoading.value = false;
	}
}

function clearClass() {
	clsSeq++;
	cls.value = null;
	clsError.value = "";
}

/** The term's end, unless a date is set or it is before the Start Date (an old term). */
async function defaultRepeatsTill(term) {
	if (!term || schedule.form.repeats_till) return;
	try {
		const end = await getTermEnd(term);
		const start = schedule.form.start_date;
		if (end && !schedule.form.repeats_till && !(start && end < start)) schedule.form.repeats_till = end;
	} catch {
		// Left empty: the user sets it
	}
}

// ---- Preview
const plan = ref(null);
const args = ref(null);
const previewing = ref(false);
const previewError = ref("");
const run = useCreateRun();
const result = ref(null);
const busy = computed(() => previewing.value || run.state.running);

const setupValid = computed(() => !!cls.value && !Object.keys(schedule.errors.value).length);

// A changed setup makes the old preview stale
watch(
	() => [cls.value?.class_name, cls.value?.faculty.join(","), JSON.stringify(schedule.payload())],
	() => {
		if (step.value === "setup") plan.value = null;
	},
);

async function preview() {
	showErrors.value = true;
	previewError.value = "";
	if (!setupValid.value || previewing.value) return;
	const c = cls.value;
	const payload = {
		classes: [{ class_name: c.class_name, faculty: c.faculty, instructor: c.faculty[0] || "" }],
		...schedule.payload(),
	};
	previewing.value = true;
	try {
		plan.value = await post(`${BULK}.preview_bulk_schedule`, { args: payload });
		args.value = payload;
		run.state.error = "";
		step.value = "review";
	} catch (e) {
		previewError.value = errorText(e);
	} finally {
		previewing.value = false;
	}
}

const canCreate = computed(() => {
	const s = plan.value?.summary;
	return !!s && s.create > 0 && s.create <= s.max_sessions;
});

async function create() {
	if (!canCreate.value || run.state.running) return;
	const res = await run.run(() => post(`${BULK}.create_bulk_schedule`, { args: args.value }));
	if (!res) return;
	result.value = res;
	step.value = "done";
	emit("done", res);
}

function openInTimeTable() {
	const r = result.value;
	openTimeTable({
		academic_term: r.academic_term || cls.value?.academic_term,
		series: r.roots,
		first_date: r.first_date,
		label: [cls.value?.course_name, r.classes.join(", ")].filter(Boolean).join(" · "),
	});
	openModel.value = false;
}

// ---- Dialog
// While a request runs the dialog stays open
const openModel = computed({
	get: () => open.value,
	set: (v) => {
		if (!v && busy.value) return;
		open.value = v;
	},
});

const steps = computed(() => {
	const done = step.value === "done";
	return [
		{ value: "setup", label: "Schedule setup", done: !!plan.value || done, disabled: busy.value || done },
		{ value: "review", label: "Review & create", done, disabled: busy.value || done || !plan.value },
		{ value: "done", label: "Created", done, disabled: !done },
	];
});

const planSubtitle = computed(() => {
	const s = plan.value?.summary;
	if (!s) return "";
	const repeat = s.repeat === "Never" ? "One session" : s.repeat;
	return [cls.value?.class_name, repeat, formatRange(s.start_date, s.repeat === "Never" ? "" : s.end_date)].filter(Boolean).join(" · ");
});

const setupSummary = computed(() => {
	const f = schedule.form;
	const parts = [cls.value ? cls.value.class_name : "No class selected", schedule.summary.value];
	if (f.start_date) parts.push(formatRange(f.start_date, schedule.repeats.value ? f.repeats_till : ""));
	return parts.join(" · ");
});

const doneDetails = computed(() => {
	const r = result.value;
	return [
		{ label: "Created", value: r.created },
		{ label: "Series", value: r.series },
		{ label: "Skipped", value: r.skipped, hint: "Holidays, exams or clashes" },
		{ label: "With warnings", value: r.warnings },
	];
});
</script>
