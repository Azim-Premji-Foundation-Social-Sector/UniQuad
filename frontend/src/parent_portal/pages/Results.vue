<template>
	<div class="pp-stack">
		<PageTitle title="Grades" />
		<PageSkeleton v-if="page.loading && !data" />
		<LoadError v-else-if="(page.error && !data) || data?.load_error" what="grades" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<WardBanner :extra-facts="[{ label: 'Enrolment no.', value: session.activeWard }]" />

			<div v-if="!results.length" class="pp-card">
				<EmptyState icon="lucide-clipboard-check" title="No grades published yet" description="Grades appear here once faculty publish the assessment results. Check back after the assessment cycle." />
			</div>

			<template v-else>
				<section class="grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-3" aria-label="Grades summary">
					<KpiTile label="Assessments published" icon="lucide-graduation-cap" :value="results.length" sub="With grades released" />
					<KpiTile label="Courses passed" icon="lucide-circle-check" :value="totals.passed" sub="Across all assessments" />
					<KpiTile
						class="col-span-2 lg:col-span-1"
						label="Courses failed"
						icon="lucide-circle-x"
						:value="totals.failed"
						:tone="totals.failed ? 'danger' : ''"
						:sub="totals.pending ? `${totals.pending} pending` : 'None pending'"
					/>
				</section>

				<div>
					<h2 class="mb-2 flex items-center gap-2 text-lg-semibold text-ink-gray-9">
						<span class="lucide-clipboard-check size-[18px] text-pp-accent" aria-hidden="true" />Assessments
					</h2>
					<AssessmentRail v-model="exam" :results="results" />
				</div>

				<TrendChart v-if="trend.length > 1" :points="trend" />

				<div>
					<h2 class="mb-2 flex items-center gap-2 text-lg-semibold text-ink-gray-9">
						<span class="lucide-book-open size-[18px] text-pp-accent" aria-hidden="true" />Course grades
					</h2>
					<div class="pp-card mb-3 flex flex-wrap items-center gap-2 p-3" role="search">
						<TextInput v-model="query" class="min-w-0 flex-[1_1_220px]" type="search" placeholder="Search by course name or code…" aria-label="Search courses">
							<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
						</TextInput>
						<Select v-model="examSelect" class="w-full sm:w-56" :options="examOptions" aria-label="Assessment" />
						<Select v-model="status" class="w-full sm:w-40" :options="STATUS_OPTIONS" aria-label="Grade status" />
						<span class="text-sm text-ink-gray-6" aria-live="polite"><strong class="text-ink-gray-9">{{ rows.length }}</strong> / {{ allRows.length }} courses</span>
						<div class="ml-auto flex items-center gap-1.5">
							<Button icon="lucide-rotate-ccw" aria-label="Reset filters" tooltip="Reset filters" @click="reset" />
							<TabButtons v-model="view" class="hidden md:flex" :options="VIEW_OPTIONS" />
						</div>
					</div>
					<div v-if="legend.length" class="mb-3 flex flex-wrap items-center gap-2 text-xs text-ink-gray-6">
						<span>Grade colours:</span>
						<span v-for="l in legend" :key="l.band" class="rounded-3 px-2 py-0.5 font-semibold" :class="GRADE_CLASS[l.band]">{{ l.label }}</span>
					</div>
					<CourseGrades v-if="rows.length" :rows="rows" :view="view" @marks="(row) => (marksRow = row)" />
					<div v-else class="pp-card">
						<EmptyState compact icon="lucide-filter" title="No courses match these filters" description="Try a different assessment, status or search term.">
							<template #action><Button icon-left="lucide-rotate-ccw" label="Reset filters" @click="reset" /></template>
						</EmptyState>
					</div>
				</div>
			</template>
		</template>

		<MarksDialog :row="marksRow" @close="marksRow = null" />
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, Select, TabButtons, TextInput } from "frappe-ui";
import PageTitle from "../components/common/PageTitle.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import WardBanner from "../components/common/WardBanner.vue";
import KpiTile from "../components/common/KpiTile.vue";
import EmptyState from "../components/common/EmptyState.vue";
import AssessmentRail from "../components/results/AssessmentRail.vue";
import TrendChart from "../components/results/TrendChart.vue";
import CourseGrades from "../components/results/CourseGrades.vue";
import MarksDialog from "../components/results/MarksDialog.vue";
import { parentPortalApi } from "../services/parentPortal";
import { session } from "../stores/session";
import { GRADE_CLASS, gradeLegend } from "../utils/grades";
import { courseStatus } from "../utils/results";

const STATUS_OPTIONS = [
	{ label: "All statuses", value: "all" },
	{ label: "Passed", value: "Pass" },
	{ label: "Failed", value: "Fail" },
	{ label: "Pending", value: "Pending" },
];
const VIEW_OPTIONS = [
	{ value: "grid", label: "Cards", icon: "lucide-layout-grid" },
	{ value: "list", label: "List", icon: "lucide-list" },
];

const page = parentPortalApi.results(() => session.activeWard);
const data = computed(() => page.data);
const results = computed(() => data.value?.results || []);
const trend = computed(() => (data.value?.trend || []).filter((p) => p.pct != null));
const legend = computed(() => gradeLegend(session.settings));

const totals = computed(() =>
	results.value.reduce(
		(t, r) => ({ passed: t.passed + r.pass_count, failed: t.failed + r.fail_count, pending: t.pending + r.pending_count }),
		{ passed: 0, failed: 0, pending: 0 },
	),
);

// Filters: the assessment cards and the select are the same filter ("" = all)
const exam = ref("");
const examSelect = computed({ get: () => exam.value || "all", set: (v) => (exam.value = v === "all" ? "" : v) });
const examOptions = computed(() => [
	{ label: "All assessments", value: "all" },
	...results.value.map((r) => ({ label: r.term && r.term !== r.exam_name ? `${r.exam_name} · ${r.term}` : r.exam_name, value: r.exam_plan })),
]);
const status = ref("all");
const query = ref("");

// Card or list view, remembered on this device
const VIEW_KEY = "pp-results-view";
const view = ref(readView());
watch(view, (v) => {
	try {
		localStorage.setItem(VIEW_KEY, v);
	} catch {
		// storage blocked: the choice lasts for this page only
	}
});
function readView() {
	try {
		return localStorage.getItem(VIEW_KEY) === "list" ? "list" : "grid";
	} catch {
		return "grid";
	}
}

const allRows = computed(() =>
	results.value.flatMap((r, ri) => r.courses.map((c, ci) => ({ key: `${ri}-${ci}`, r, c, status: courseStatus(c) }))),
);
const rows = computed(() => {
	const q = query.value.trim().toLowerCase();
	return allRows.value.filter(
		(row) =>
			(!exam.value || row.r.exam_plan === exam.value) &&
			(status.value === "all" || row.status === status.value) &&
			(!q || `${row.c.course_name} ${row.c.course} ${row.c.course_code} ${row.r.exam_name}`.toLowerCase().includes(q)),
	);
});

function reset() {
	exam.value = "";
	status.value = "all";
	query.value = "";
}

const marksRow = ref(null);
</script>
