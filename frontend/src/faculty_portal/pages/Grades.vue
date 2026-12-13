<template>
	<div class="fp-stack">
		<PageHeader title="Grades" :description="view === 'grades' ? 'Enter marks for the students of your classes' : 'Enter 1st and 2nd submission marks once an assessment closes, before its marks entry deadline'">
			<template v-if="courses.length" #actions>
				<TabButtons v-model="viewModel" :options="VIEWS" />
			</template>
		</PageHeader>

		<!-- Course (and, on the Grades view, exam plan) -->
		<div v-if="coursesLoading" class="fp-card p-4"><Skeleton class="h-9 w-full max-w-xl rounded-4" /></div>
		<LoadError v-else-if="coursesError" what="your courses" :error="coursesError" @retry="loadCourses" />
		<EmptyState v-else-if="!courses.length" icon="lucide-graduation-cap" title="No courses assigned" description="Courses you are assigned to as faculty will appear here." class="fp-card" />
		<template v-else>
			<div class="fp-card fp-card-pad grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
				<div class="min-w-0">
					<label class="mb-1.5 block text-xs font-semibold text-ink-gray-7" for="fg-course">Course</label>
					<Combobox id="fg-course" v-model="courseModel" :options="courseOptions" placeholder="— Select a course —" class="w-full" />
				</div>
				<div v-if="view === 'grades' && plans.length" class="min-w-0">
					<label class="mb-1.5 block text-xs font-semibold text-ink-gray-7">Assessment (Exam Plan)</label>
					<Select v-model="planModel" :options="plans" class="w-full" />
				</div>
			</div>

			<EmptyState
				v-if="!course"
				class="fp-card"
				icon="lucide-graduation-cap"
				title="Select a course"
				:description="view === 'grades' ? 'Choose one of your courses above to enter grades.' : 'Choose one of your courses above to see its assessments.'"
			/>

			<!-- Grades view -->
			<template v-else-if="view === 'grades'">
				<div v-if="g.loading.value" class="space-y-3"><Skeleton class="h-20 w-full rounded-6" /><Skeleton class="h-72 w-full rounded-6" /></div>
				<LoadError v-else-if="g.error.value" what="the grades" :error="g.error.value" :loading="g.loading.value" @retry="g.load()" />
				<template v-else-if="g.info.value">
					<GradeInfo :info="g.info.value" :student-count="g.data.value.students.length" :stats="g.data.value.stats" />
					<section v-if="g.info.value.exam_plan && !g.info.value.view_block" class="fp-card overflow-hidden" aria-label="Grade sheet">
						<div class="border-b border-fp-border px-4 pt-3">
							<div class="flex gap-1" role="tablist">
								<button
									v-for="t in TABS"
									:key="t.value"
									type="button"
									role="tab"
									:aria-selected="tab === t.value"
									class="-mb-px flex items-center gap-1.5 border-b-2 px-3 pb-2.5 text-sm font-medium"
									:class="tab === t.value ? 'border-[var(--fp-accent)] text-fp-accent' : 'border-transparent text-ink-gray-6 hover:text-ink-gray-9'"
									@click="openTab(t.value)"
								>
									<span :class="[t.icon, 'size-4']" aria-hidden="true" />{{ t.label }}
								</button>
							</div>
						</div>
						<GradeSheet v-show="tab === 'sheet'" :g="g" @save="save('sheet')" @discard="discard('sheet')" @download="openUrl(gradesApi.templateUrl(g.sel))" @upload="upload.open = true" @reload="g.load()" />
						<ReexamSheet v-if="tab === 'reexam'" :g="g" @save="save('reexam')" @discard="discard('reexam')" />
					</section>
				</template>
				<UploadDialog
					v-model:open="upload.open"
					title="Upload Marks"
					:subtitle="[g.info.value?.course_name, planLabel].filter(Boolean).join(' · ')"
					:submit="(data, name, apply) => gradesApi.importMarks(g.sel, data, name, apply)"
					@saved="g.load()"
				/>
			</template>

			<!-- Assessment Marks view -->
			<template v-else>
				<AssessmentCards :a="a" @open="openAssessment" @retry="a.loadList(course)" />
				<div ref="sheetEl">
					<AssessmentSheet
						v-if="a.current.value"
						:a="a"
						@download="openUrl(assessmentApi.sheetUrl(course, a.current.value))"
						@upload="amUpload = true"
						@save="saveAssessment"
						@retry="a.openSheet(course, a.current.value)"
					/>
				</div>
				<UploadDialog
					v-model:open="amUpload"
					title="Upload Assessment Marks"
					:subtitle="[a.list.value?.course_name, a.sheet.value?.info?.label].filter(Boolean).join(' · ')"
					error-file="assessment_marks_upload_errors.csv"
					:submit="(data, name, apply) => assessmentApi.importSheet(course, a.current.value, data, name, apply)"
					@saved="a.openSheet(course, a.current.value)"
				/>
			</template>
		</template>
	</div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { Combobox, Select, Skeleton, TabButtons, dialog } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import EmptyState from "../components/common/EmptyState.vue";
import LoadError from "../components/common/LoadError.vue";
import GradeInfo from "../components/grades/GradeInfo.vue";
import GradeSheet from "../components/grades/GradeSheet.vue";
import ReexamSheet from "../components/grades/ReexamSheet.vue";
import UploadDialog from "../components/grades/UploadDialog.vue";
import AssessmentCards from "../components/grades/AssessmentCards.vue";
import AssessmentSheet from "../components/grades/AssessmentSheet.vue";
import { useGradeSheet } from "../composables/useGradeSheet";
import { useAssessmentMarks } from "../composables/useAssessmentMarks";
import { assessmentApi, gradesApi } from "../services/grades";
import { notify } from "../utils/notify";

const VIEWS = [
	{ value: "grades", label: "Grades", iconLeft: "lucide-table-2" },
	{ value: "assessments", label: "Assessment Marks", iconLeft: "lucide-clipboard-list" },
];
const TABS = [
	{ value: "sheet", label: "Grade Sheet", icon: "lucide-table-2" },
	{ value: "reexam", label: "Re-Exam & Improvement", icon: "lucide-rotate-ccw" },
];

const route = useRoute();
const router = useRouter();
const g = useGradeSheet();
const a = useAssessmentMarks();

const courses = ref([]);
const coursesLoading = ref(true);
const coursesError = ref(null);
const view = ref(route.query.view === "assessments" ? "assessments" : "grades");
const courseKey = ref("");
const tab = ref("sheet");
const upload = reactive({ open: false });
const amUpload = ref(false);
const sheetEl = ref(null);

const course = computed(() => courses.value.find((c) => c.key === courseKey.value) || null);
const courseOptions = computed(() =>
	courses.value.map((c) => ({
		value: c.key,
		label: [c.course_name, c.programme_name].filter(Boolean).join(" — ") + (c.academic_term ? ` · ${c.academic_term}` : ""),
	})),
);
const plans = computed(() =>
	(g.info.value?.exam_plans || []).map((p) => ({ value: p.name, label: p.label + (p.status && p.status !== "Active" ? ` (${p.status})` : "") })),
);
const planLabel = computed(() => plans.value.find((p) => p.value === g.sel.exam_plan)?.label || "");

// ── Unsaved changes ─────────────────────────────────────────────────────────
const anyDirty = () => g.sheetCells.dirty.value.length + g.reexamCells.dirty.value.length + a.dirtyStudents.value.length > 0;
function dropEdits() {
	g.sheetCells.clear();
	g.reexamCells.clear();
	a.clearEdits();
}
/** Run `fn` now, or after the faculty member agrees to drop unsaved marks. Resolves true if run. */
function guard(fn) {
	if (!anyDirty()) {
		fn();
		return Promise.resolve(true);
	}
	return new Promise((resolve) => {
		dialog.confirm({
			title: "Unsaved changes",
			message: "You have marks that are not saved yet. Continue without saving them?",
			confirmLabel: "Continue without saving",
			icon: "lucide-triangle-alert",
			onConfirm: () => {
				dropEdits();
				fn();
				resolve(true);
			},
			onCancel: () => resolve(false),
		});
	});
}
onBeforeRouteLeave(() => (anyDirty() ? guard(() => {}) : true));
const beforeUnload = (e) => {
	if (anyDirty()) {
		e.preventDefault();
		e.returnValue = "";
	}
};

// ── Selection (kept in the address: course, academic_term, exam_plan, view, assessment) ──
function syncUrl() {
	const c = course.value;
	const q = { view: view.value === "assessments" ? "assessments" : undefined };
	if (c) Object.assign(q, { course: c.course, academic_term: c.academic_term || undefined });
	if (c && view.value === "grades" && g.sel.exam_plan) q.exam_plan = g.sel.exam_plan;
	if (c && view.value === "assessments" && a.current.value) q.assessment = a.current.value;
	router.replace({ query: Object.fromEntries(Object.entries(q).filter(([, v]) => v)) });
}

function refresh() {
	const c = course.value;
	tab.value = "sheet";
	if (!c) {
		g.reset();
		a.closeSheet();
		return syncUrl();
	}
	if (view.value === "grades") {
		Object.assign(g.sel, { course: c.course, academic_term: c.academic_term });
		g.load().then(syncUrl);
	} else {
		a.closeSheet();
		a.loadList(c);
	}
	syncUrl();
}

const viewModel = computed({
	get: () => view.value,
	set: (v) => guard(() => ((view.value = v), refresh())),
});
const courseModel = computed({
	get: () => courseKey.value,
	set: (v) => guard(() => ((courseKey.value = v || ""), (g.sel.exam_plan = ""), refresh())),
});
const planModel = computed({
	get: () => g.sel.exam_plan,
	set: (v) => guard(() => ((g.sel.exam_plan = v), g.load().then(syncUrl))),
});

function openTab(t) {
	tab.value = t;
	if (t === "reexam" && !g.reexam.value && !g.reexamLoading.value) g.loadReexam();
}

function openAssessment(name) {
	guard(async () => {
		await a.openSheet(course.value, name);
		syncUrl();
		await nextTick();
		sheetEl.value?.scrollIntoView({ behavior: "smooth", block: "start" });
	});
}

// ── Save ────────────────────────────────────────────────────────────────────
async function save(which) {
	try {
		await g.save(which);
	} catch (e) {
		notify.error(e, "Couldn't save the marks. Please try again.");
	}
}
async function saveAssessment() {
	try {
		await a.save(course.value);
	} catch (e) {
		notify.error(e, "Couldn't save the marks. Please try again.");
	}
}
function discard(which) {
	const cells = which === "sheet" ? g.sheetCells : g.reexamCells;
	dialog.confirm({
		title: "Discard changes?",
		message: `${cells.dirty.value.length} unsaved change(s) will be undone.`,
		confirmLabel: "Discard",
		icon: "lucide-undo-2",
		onConfirm: () => cells.clear(),
	});
}
// Ctrl / Cmd + S saves what is on screen
function onKey(e) {
	if (!(e.key === "s" && (e.ctrlKey || e.metaKey))) return;
	e.preventDefault();
	if (view.value === "grades") save(tab.value);
	else if (a.current.value && !a.saving.value) saveAssessment();
}

const openUrl = (url) => window.open(url, "_blank", "noopener");

async function loadCourses() {
	coursesLoading.value = true;
	coursesError.value = null;
	try {
		courses.value = await gradesApi.courses();
	} catch (e) {
		coursesError.value = e;
	} finally {
		coursesLoading.value = false;
	}
}

onMounted(async () => {
	window.addEventListener("keydown", onKey);
	window.addEventListener("beforeunload", beforeUnload);
	await loadCourses();
	const q = route.query;
	const match = courses.value.find((c) => c.course === q.course && (c.academic_term || "") === (q.academic_term || ""));
	if (!match) return;
	courseKey.value = match.key;
	g.sel.exam_plan = String(q.exam_plan || "");
	refresh();
	if (view.value === "assessments" && q.assessment) openAssessment(String(q.assessment));
});
onBeforeUnmount(() => {
	window.removeEventListener("keydown", onKey);
	window.removeEventListener("beforeunload", beforeUnload);
});
</script>
