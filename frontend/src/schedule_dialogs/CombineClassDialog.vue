<template>
	<!-- Combine Class: two or more classes take one shared session series. Pick
	     the classes, check their faculty and combined roster, set the schedule,
	     preview every date, then create one Combined Class series per time slot
	     with its Attendance Sessions (combined_class.py). -->
	<StepDialog
		v-model:open="openModel"
		v-model:step="step"
		title="Combine Class"
		icon="lucide-combine"
		:subtitle="subtitle"
		:steps="steps"
		:dismissible="!busy"
		size="6xl"
		fill
		@after-leave="emit('closed')"
	>
		<!-- 1. Setup -->
		<div v-if="step === 'setup'" class="flex flex-col gap-4">
			<FormSection title="Classes to combine" description="Two or more classes that share one Time Table slot and one Attendance Session.">
				<template #actions>
					<Button v-if="classList.length" label="Add classes" size="sm" icon-left="lucide-plus" @click="pickerOpen = true" />
				</template>

				<Alert v-if="loadError" theme="red" title="Could not load the selected classes" :description="loadError">
					<template #actions><Button label="Retry" size="sm" @click="loadInfo" /></template>
				</Alert>
				<div v-if="loadingInfo && !classes.length" class="flex flex-col gap-2" aria-busy="true">
					<Skeleton v-for="n in Math.min(classList.length, 3)" :key="n" class="h-14 w-full rounded-5" />
				</div>
				<div
					v-else-if="!classList.length"
					class="flex flex-col items-center gap-2 rounded-5 border border-dashed border-outline-gray-3 px-6 py-6 text-center"
				>
					<span class="lucide-combine size-5 text-ink-gray-4" aria-hidden="true" />
					<div class="text-sm font-medium text-ink-gray-9">No classes selected yet</div>
					<p class="max-w-md text-p-xs text-ink-gray-6">
						Add two or more classes to see their faculty, combine their student rosters and schedule one shared session.
					</p>
					<Button label="Add classes" variant="outline" icon-left="lucide-plus" class="mt-1" @click="pickerOpen = true" />
				</div>
				<!-- Each class in one row: its details, then its faculty -->
				<ul v-else class="flex flex-col divide-y divide-outline-gray-2 rounded-5 bg-surface-gray-1" :aria-busy="loadingInfo">
					<li
						v-for="c in classes"
						:key="c.name"
						class="grid items-start gap-x-4 gap-y-1.5 px-3 py-2 grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]"
					>
						<div class="min-w-0">
							<div class="flex min-w-0 items-center gap-2">
								<span class="truncate text-sm font-semibold text-ink-gray-9" :title="c.course_name">{{ c.course_name }}</span>
								<Badge :label="plural(c.student_count, 'student')" size="sm" theme="blue" class="shrink-0" />
							</div>
							<div class="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-p-xs text-ink-gray-6">
								<span class="font-mono">{{ c.name }}</span>
								<Badge v-if="groupOf(c)" :label="groupOf(c)" size="sm" />
								<span v-if="c.programme_name">{{ c.programme_name }}</span>
								<span v-if="c.term_name">· {{ c.term_name }}</span>
							</div>
						</div>
						<div class="min-w-0">
							<div class="text-xs text-ink-gray-5">Faculty</div>
							<div class="mt-0.5 flex flex-wrap items-center gap-1 text-p-xs">
								<Badge v-for="f in c.faculty_items" :key="f.faculty" :label="f.faculty_name" size="sm" variant="outline" />
								<span v-if="!c.faculty_items.length" class="text-ink-gray-4">None assigned</span>
							</div>
						</div>
						<Button
							icon="lucide-x"
							size="sm"
							variant="ghost"
							:label="`Remove ${c.name}`"
							class="col-start-2 row-start-1 md:col-start-3"
							@click="removeClass(c.name)"
						/>
					</li>
				</ul>
				<Alert
					v-if="classList.length === 1 && !loadingInfo"
					theme="amber"
					title="Add at least one more class"
					description="A combined session needs two or more classes."
				/>
				<Alert v-if="info?.term_warning" :theme="info.has_overlap ? 'amber' : 'red'" :title="info.term_warning" />
				<p v-if="showErrors && !classList.length" class="text-p-xs text-ink-red-5" role="alert">
					Add at least two classes.
				</p>
			</FormSection>

			<div class="grid gap-x-8 gap-y-4 border-t border-outline-gray-1 pt-4 lg:grid-cols-2">
				<div class="flex min-w-0 flex-col gap-4">
					<FormSection title="Session details">
						<FacultyPicker
							v-model="faculty"
							:names="facultyNames"
							label="Session faculty"
							required
							description="Filled from the classes' faculty. The first is the lead faculty."
							:error="showErrors && !faculty.length ? 'Add at least one faculty.' : ''"
							@update:model-value="facultyEdited = true"
						/>
						<Button
							v-if="facultyEdited && info?.faculty?.length"
							:label="`Reset to the classes' faculty (${info.faculty.length})`"
							size="sm"
							variant="ghost"
							icon-left="lucide-rotate-ccw"
							class="self-start"
							@click="resetFaculty"
						/>
						<div class="grid gap-3 sm:grid-cols-2">
							<FormControl
								v-model="title"
								label="Title"
								required
								maxlength="500"
								description="Shown on the calendars."
								:error="showErrors && !title.trim() ? 'Enter a title.' : ''"
								@update:model-value="(v) => (titleEdited = !!v.trim() && v.trim() !== suggestedTitle)"
							/>
							<div class="flex flex-col gap-1.5">
								<FormLabel label="Colour" />
								<div class="flex flex-wrap items-center gap-1.5" role="radiogroup" aria-label="Time Table colour">
									<button
										v-for="c in COLORS"
										:key="c.value"
										type="button"
										role="radio"
										:aria-checked="color === c.value"
										:aria-label="c.label"
										:title="c.label"
										class="flex size-6 items-center justify-center rounded-full ring-offset-2 focus-visible:ring-2 focus-visible:ring-outline-gray-4"
										:class="color === c.value ? 'ring-2 ring-outline-gray-5' : ''"
										:style="{ background: c.value }"
										@click="color = c.value"
									>
										<span v-if="color === c.value" class="lucide-check size-3" style="color: #fff" aria-hidden="true" />
									</button>
									<label
										class="relative flex size-6 cursor-pointer items-center justify-center rounded-full border border-dashed border-outline-gray-4 text-ink-gray-6"
										:class="customColor ? 'ring-2 ring-outline-gray-5 ring-offset-2' : ''"
										:style="customColor ? { background: color, borderStyle: 'solid' } : {}"
										title="Another colour"
									>
										<span v-if="!customColor" class="lucide-pipette size-3" aria-hidden="true" />
										<input v-model="color" type="color" class="absolute inset-0 cursor-pointer opacity-0" aria-label="Another colour" />
									</label>
									<Button v-if="color" label="None" size="sm" variant="ghost" @click="color = ''" />
								</div>
							</div>
						</div>
					</FormSection>
				</div>

				<div class="min-w-0">
					<FormSection :title="`Combined student roster (${students.length})`" description="Attendance still counts toward each student's own class.">
						<template #actions>
							<TextInput v-if="students.length" v-model="rosterQuery" type="search" size="sm" placeholder="Student name or ID" aria-label="Search the roster" class="w-44">
								<template #prefix><span class="lucide-search size-3.5 text-ink-gray-5" aria-hidden="true" /></template>
							</TextInput>
						</template>
						<div
							v-if="!students.length"
							class="rounded-4 border border-dashed border-outline-gray-2 px-4 py-6 text-center text-p-xs text-ink-gray-6"
						>
							{{ loadingInfo ? "Loading the roster…" : classList.length ? "No students are enrolled in these classes." : "Add classes to see their combined roster." }}
						</div>
						<template v-else>
							<TabButtons v-if="classes.length > 1" v-model="rosterClass" :options="rosterTabs" class="self-start" />
							<div class="max-h-80 overflow-auto rounded-5 border border-outline-gray-2">
								<table class="w-full text-left text-p-xs">
									<thead class="sticky top-0 bg-surface-gray-1 text-ink-gray-6">
										<tr>
											<th scope="col" class="w-10 px-3 py-1.5 font-medium">#</th>
											<th scope="col" class="px-3 py-1.5 font-medium">Student</th>
											<th scope="col" class="px-3 py-1.5 font-medium">ID</th>
											<th scope="col" class="px-3 py-1.5 font-medium">Class</th>
										</tr>
									</thead>
									<tbody class="divide-y divide-outline-gray-1">
										<tr v-for="(s, i) in roster" :key="s.student">
											<td class="px-3 py-1 tabular-nums text-ink-gray-5">{{ i + 1 }}</td>
											<td class="px-3 py-1 text-ink-gray-9">{{ s.student_name }}</td>
											<td class="px-3 py-1 font-mono text-ink-gray-7">{{ s.student_id || s.student }}</td>
											<td class="px-3 py-1">
												<div class="flex flex-wrap gap-1">
													<Badge v-for="label in s.class_labels || [s.class_label]" :key="label" :label="label" size="sm" />
												</div>
											</td>
										</tr>
										<tr v-if="!roster.length">
											<td colspan="4" class="px-3 py-4 text-center text-ink-gray-6">No students match the search.</td>
										</tr>
									</tbody>
								</table>
							</div>
						</template>
					</FormSection>
				</div>
			</div>

			<div class="border-t border-outline-gray-1 pt-4">
				<ScheduleFields
					:schedule="schedule"
					:show-errors="showErrors"
					:min="termWindow.min"
					:max="termWindow.max"
					start-description="If it is not free, the schedule starts on the next free date."
					:till-description="termWindow.max ? `Within the term (${formatRange(termWindow.min, termWindow.max)}).` : ''"
				>
					<template #lead>
						<FormSection title="Academic term & holidays">
							<p v-if="!classes.length" class="text-p-xs text-ink-gray-6">Add classes to see their overlapping Academic Term.</p>
							<template v-else>
								<div class="rounded-5 bg-surface-gray-1 px-3 py-2">
									<div class="text-sm font-medium text-ink-gray-9">{{ info.term_name || "–" }}</div>
									<div v-if="info.term_start_date && info.term_end_date" class="text-p-xs text-ink-gray-6">
										{{ formatRange(info.term_start_date, info.term_end_date) }} · sessions stay within the overlapping term dates
									</div>
								</div>
								<div
									v-if="!holidays.length"
									class="rounded-4 border border-dashed border-outline-gray-2 px-3 py-3 text-center text-p-xs text-ink-gray-6"
								>
									No holidays are recorded in the Institutional Calendar for this term.
								</div>
								<div v-else class="max-h-40 overflow-auto rounded-5 border border-outline-gray-2">
									<table class="w-full text-left text-p-xs">
										<thead class="sticky top-0 bg-surface-gray-1 text-ink-gray-6">
											<tr>
												<th scope="col" class="px-3 py-1.5 font-medium">Holiday date</th>
												<th scope="col" class="px-3 py-1.5 font-medium">Holiday ({{ holidays.length }})</th>
											</tr>
										</thead>
										<tbody class="divide-y divide-outline-gray-1">
											<tr v-for="hd in holidays" :key="`${hd.start_date}-${hd.name1}`">
												<td class="whitespace-nowrap px-3 py-1 text-ink-gray-8">{{ formatRange(hd.start_date, hd.end_date) }}</td>
												<td class="px-3 py-1 text-ink-gray-9">{{ hd.name1 }}</td>
											</tr>
										</tbody>
									</table>
								</div>
							</template>
						</FormSection>
					</template>
					<template #slots-note>
						<Alert v-if="capacityNote" theme="amber" :title="capacityNote" />
					</template>
				</ScheduleFields>
			</div>

			<Alert v-if="setupError" theme="red" :title="setupError" />
			<Alert v-if="previewError" theme="red" title="Could not preview the schedule" :description="previewError" />
		</div>

		<!-- 2. Review, then the progress of the create -->
		<CreateProgress
			v-else-if="step === 'review' && run.state.running"
			:state="run.state"
			:title="`Scheduling ${plural(plan.summary.create, 'combined session')}`"
			:subtitle="payload.title"
		/>
		<div v-else-if="step === 'review' && plan" class="flex flex-col gap-4">
			<Alert v-if="run.state.error" theme="red" title="The combined class was not scheduled" :description="run.state.error" />
			<PlanSummary
				:title="payload.title"
				:subtitle="planSubtitle"
				:summary="plan.summary"
				create-label="To schedule"
				:extra-stats="[{ label: 'Students', value: students.length }]"
				warning-text="For example, a faculty member teaches another class at the same time. They are still scheduled, but flagged."
			/>
			<Alert
				v-if="canCreate && !plan.summary.warnings"
				theme="green"
				:title="`Ready to schedule ${plural(plan.summary.create, 'combined session')} for ${plural(students.length, 'student')}.`"
			/>

			<FormSection title="Week preview" description="How the combined sessions fall in a week. Nothing is saved until you schedule them.">
				<WeekPreview :sessions="plan.sessions" :start-date="plan.summary.start_date" :end-date="plan.summary.end_date" />
			</FormSection>

			<FormSection title="Sessions" description="Every date with its time, venue and status. Skipped dates show why.">
				<SessionTable :sessions="plan.sessions" ok-label="Will schedule" />
			</FormSection>
		</div>

		<!-- 3. Done -->
		<CreateResult
			v-else-if="step === 'done' && result"
			:title="`${plural(result.sessions, 'combined session')} scheduled`"
			:subtitle="`${payload.title} · ${plural(payload.combined_classes.length, 'class', 'classes')}`"
			:warnings="!!result.warnings"
			:details="doneDetails"
			note="Their Attendance Sessions are ready and show in both the Student and Faculty portals."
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
					:label="canCreate ? `Schedule ${plural(plan.summary.create, 'session')}` : 'Nothing to schedule'"
					variant="solid"
					icon-left="lucide-calendar-check"
					:disabled="!canCreate"
					:loading="run.state.running"
					@click="create"
				/>
			</template>
			<template v-else>
				<Button label="Open in Time Table" icon-left="lucide-calendar-range" @click="openResult" />
				<Button label="Done" variant="solid" @click="openModel = false" />
			</template>
		</template>
	</StepDialog>

	<ClassPickerDialog
		v-model:open="pickerOpen"
		:added="classList"
		:default-term="classes[0]?.academic_term || ''"
		:default-term-label="classes[0]?.term_name || ''"
		@pick="addClasses"
	/>
</template>

<script setup>
import { computed, onMounted, provide, reactive, ref, watch } from "vue";
import { Alert, Badge, Button, FormControl, FormLabel, Skeleton, TabButtons, TextInput } from "frappe-ui";
import StepDialog from "@/timetable/components/StepDialog.vue";
import { COMBINE, errorText, getVenueCapacities, post, venueChecker } from "./api.js";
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

const COLORS = [
	{ label: "Blue", value: "#3b82f6" },
	{ label: "Green", value: "#22c55e" },
	{ label: "Violet", value: "#8b5cf6" },
	{ label: "Orange", value: "#f97316" },
	{ label: "Cyan", value: "#06b6d4" },
	{ label: "Pink", value: "#ec4899" },
	{ label: "Red", value: "#ef4444" },
	{ label: "Grey", value: "#6b7280" },
];

provide("checkVenues", venueChecker());

const open = ref(false);
const step = ref("setup");
const schedule = useSchedule(today());
const showErrors = ref(false);

onMounted(() => {
	schedule.setDefaultDay();
	if (classList.value.length) loadInfo();
	open.value = true;
});

// ---- Classes and what the server knows about them
const classList = ref([...new Set(props.classNames.filter(Boolean))]);
const info = ref(null); // get_combine_classes_info()
const loadingInfo = ref(false);
const loadError = ref("");
const pickerOpen = ref(false);
let infoSeq = 0;

const classes = computed(() => info.value?.classes || []);
const students = computed(() => info.value?.students || []);
const holidays = computed(() => info.value?.holidays || []);
const groupOf = (c) => (c.section ? `Sec ${c.section}` : c.group_name || "");

async function loadInfo() {
	const id = ++infoSeq;
	plan.value = null;
	if (!classList.value.length) {
		info.value = null;
		loadError.value = "";
		applyDefaults();
		return;
	}
	loadingInfo.value = true;
	loadError.value = "";
	try {
		const res = await post(`${COMBINE}.get_combine_classes_info`, { class_names: classList.value });
		if (id !== infoSeq) return;
		info.value = res;
		applyDefaults();
	} catch (e) {
		if (id === infoSeq) loadError.value = errorText(e);
	} finally {
		if (id === infoSeq) loadingInfo.value = false;
	}
}

function addClasses(names) {
	const added = names.filter((n) => n && !classList.value.includes(n));
	if (!added.length) return;
	classList.value = [...classList.value, ...added];
	loadInfo();
}

function removeClass(name) {
	classList.value = classList.value.filter((c) => c !== name);
	if (rosterClass.value === name) rosterClass.value = "all";
	loadInfo();
}

// ---- Title, faculty and dates follow the classes until changed by hand
const title = ref("");
const titleEdited = ref(false);
const color = ref("");
const faculty = ref([]);
const facultyEdited = ref(false);
const facultyNames = reactive({});

const suggestedTitle = computed(() => info.value?.suggested_title || "");
const customColor = computed(() => !!color.value && !COLORS.some((c) => c.value === color.value));

function applyDefaults() {
	const i = info.value;
	Object.assign(facultyNames, i?.faculty_names || {});
	if (!titleEdited.value) title.value = suggestedTitle.value;
	if (!facultyEdited.value) faculty.value = [...(i?.faculty || [])];

	// Keep the dates inside the classes' overlapping term
	const { term_start_date: start, term_end_date: end, has_overlap } = i || {};
	if (!(has_overlap && start && end)) return;
	const f = schedule.form;
	if (!f.start_date || f.start_date < start || f.start_date > end) {
		const now = today();
		f.start_date = now >= start && now <= end ? now : start;
	}
	if (!f.repeats_till || f.repeats_till > end) f.repeats_till = end;
}

function resetFaculty() {
	facultyEdited.value = false;
	faculty.value = [...(info.value?.faculty || [])];
}

const termWindow = computed(() => {
	const i = info.value;
	return i?.has_overlap && i.term_start_date && i.term_end_date ? { min: i.term_start_date, max: i.term_end_date } : { min: "", max: "" };
});

// A repeat that needs an end date starts with the term's end
watch(
	() => schedule.form.repeat,
	(repeat) => {
		if (repeat !== "Never" && !schedule.form.repeats_till && info.value?.term_end_date) schedule.form.repeats_till = info.value.term_end_date;
	},
);

// ---- Roster
const rosterQuery = ref("");
const rosterClass = ref("all");
const rosterTabs = computed(() => [
	{ value: "all", label: `All ${students.value.length}` },
	...classes.value.map((c) => ({ value: c.name, label: `${groupOf(c) || c.name} ${c.student_count}` })),
]);
const roster = computed(() => {
	const q = rosterQuery.value.trim().toLowerCase();
	return students.value.filter((s) => {
		if (rosterClass.value !== "all" && !(s.all_classes || [s.class_name]).includes(rosterClass.value)) return false;
		return !q || [s.student_name, s.student_id, s.student, s.class_label].some((v) => String(v || "").toLowerCase().includes(q));
	});
});

// ---- Venues with fewer seats than the combined roster
const capacityNote = ref("");
let capacitySeq = 0;
watch(
	() => [schedule.venues.value.join("|"), students.value.length],
	async () => {
		const id = ++capacitySeq;
		const venues = schedule.venues.value;
		const total = students.value.length;
		if (!venues.length || !total) return (capacityNote.value = "");
		try {
			const rows = await getVenueCapacities(venues);
			if (id !== capacitySeq) return;
			const small = rows.filter((r) => r.capacity && r.capacity < total);
			capacityNote.value = small.length
				? `Fewer seats than the combined roster (${total} students): ${small.map((r) => `${r.name} (${r.capacity})`).join(", ")}`
				: "";
		} catch {
			if (id === capacitySeq) capacityNote.value = "";
		}
	},
);

// ---- Preview and create
const plan = ref(null);
const payload = ref(null);
const previewing = ref(false);
const previewError = ref("");
const run = useCreateRun();
const result = ref(null);
const busy = computed(() => previewing.value || run.state.running);

const setupError = computed(() => {
	if (!showErrors.value) return "";
	if (classList.value.length === 1) return "Add at least one more class to combine.";
	if (info.value && !info.value.has_overlap) return "The selected classes have no overlapping Academic Term dates.";
	return "";
});

const setupValid = computed(
	() =>
		classList.value.length >= 2 &&
		!!info.value?.has_overlap &&
		faculty.value.length > 0 &&
		!!title.value.trim() &&
		!Object.keys(schedule.errors.value).length,
);

// A changed setup makes the old preview stale
watch(
	() => [classList.value.join(","), faculty.value.join(","), title.value, color.value, JSON.stringify(schedule.payload())],
	() => {
		if (step.value === "setup") plan.value = null;
	},
);

async function preview() {
	showErrors.value = true;
	previewError.value = "";
	if (!setupValid.value || busy.value || loadingInfo.value) return;
	const data = {
		combined_classes: classList.value,
		faculty: faculty.value,
		title: title.value.trim(),
		color: color.value,
		...schedule.payload(),
	};
	previewing.value = true;
	try {
		plan.value = await post(`${COMBINE}.preview_combine_class`, { data });
		payload.value = data;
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
	const res = await run.run(() => post(`${COMBINE}.create_combine_class`, { data: payload.value }));
	if (!res) return;
	result.value = res;
	step.value = "done";
	emit("done", res);
}

function openResult() {
	const r = result.value;
	openTimeTable({
		academic_term: r.academic_term || info.value?.classes?.[0]?.academic_term,
		series: r.roots,
		first_date: r.first_date,
		label: payload.value.title,
	});
	openModel.value = false;
}

// ---- Dialog
// While a request runs the dialog stays open
const openModel = computed({
	get: () => open.value,
	set: (v) => {
		if (!v && (previewing.value || run.state.running)) return;
		open.value = v;
	},
});

const steps = computed(() => {
	const done = step.value === "done";
	const locked = previewing.value || run.state.running;
	return [
		{ value: "setup", label: "Classes, roster & schedule", done: !!plan.value || done, disabled: locked || done },
		{ value: "review", label: "Preview & schedule", done, disabled: locked || done || !plan.value },
		{ value: "done", label: "Scheduled", done, disabled: !done },
	];
});

const subtitle = computed(() => {
	const n = classList.value.length;
	if (!n) return "No classes selected";
	const parts = [plural(n, "class", "classes")];
	if (students.value.length) parts.push(plural(students.value.length, "student"));
	return parts.join(" · ");
});

const setupSummary = computed(() => [subtitle.value, schedule.summary.value].join(" · "));

const planSubtitle = computed(() => {
	const s = plan.value?.summary;
	if (!s) return "";
	const repeat = s.repeat === "Never" ? "One session" : s.repeat;
	const names = payload.value.faculty.map((f) => facultyNames[f] || f).join(", ");
	return [repeat, formatRange(s.start_date, s.repeat === "Never" ? "" : s.end_date), names].filter(Boolean).join(" · ");
});

const doneDetails = computed(() => {
	const r = result.value;
	return [
		{ label: "Scheduled", value: r.sessions },
		{ label: "Students", value: students.value.length },
		{ label: "Skipped", value: r.skipped, hint: "Holidays, exams or clashes" },
		{ label: "With warnings", value: r.warnings, hint: "Faculty teaching elsewhere at the same time" },
	];
});
</script>
