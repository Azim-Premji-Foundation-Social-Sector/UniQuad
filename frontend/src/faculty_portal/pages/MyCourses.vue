<template>
	<div class="fp-stack">
		<PageHeader title="Courses" description="The classes you teach: students, sessions and quick links to attendance and grades." />

		<LoadError v-if="res.error" what="your courses" :error="res.error" :loading="res.loading" @retry="res.reload()" />
		<PageSkeleton v-else-if="res.loading && !res.data" />

		<template v-else-if="res.data">
			<div v-if="all.length" class="grid grid-cols-2 fp-gap lg:grid-cols-3">
				<KpiTile label="Courses" icon="lucide-library" :value="summary.courses" sub="All classes you teach" />
				<KpiTile label="Students" icon="lucide-users" :value="summary.students" sub="Distinct students enrolled" :details="!!summary.students" @details="drill.show('students', { all_years: 1 })" />
				<KpiTile class="col-span-2 lg:col-span-1" label="Sessions held" icon="lucide-calendar-check" :value="summary.sessions" sub="With attendance marked" />
			</div>

			<div v-if="!all.length" class="fp-card">
				<EmptyState
					icon="lucide-book-open"
					title="No courses assigned"
					description="You don't have any assigned courses yet. Contact your academic administrator for assistance."
				>
					<template #action>
						<div class="flex flex-wrap justify-center gap-2">
							<Button v-if="session.menu.support" icon-left="lucide-headset" label="Contact administrator" :route="{ name: 'support' }" />
							<Button icon-left="lucide-layout-dashboard" label="Go to dashboard" :route="{ name: 'dashboard' }" />
						</div>
					</template>
				</EmptyState>
			</div>

			<template v-else>
				<CourseFilters
					v-model:search="search"
					v-model:years="years"
					v-model:terms="terms"
					v-model:statuses="statuses"
					v-model:view="view"
					:year-options="res.data.years"
					:term-options="termOptions"
					:shown="rows.length"
					:total="all.length"
					@reset="reset"
				/>

				<div v-if="!rows.length" class="fp-card">
					<EmptyState icon="lucide-search-x" title="No courses found" description="Try changing your search or filters.">
						<template #action><Button icon-left="lucide-rotate-ccw" label="Clear filters" @click="clearAll" /></template>
					</EmptyState>
				</div>
				<div v-else-if="view === 'grid'" class="grid fp-gap grid-cols-[repeat(auto-fill,minmax(min(100%,290px),1fr))]">
					<CourseCard v-for="c in rows" :key="c.name" :course="c" @details="details = c" />
				</div>
				<CourseTable v-else :rows="rows" @details="(c) => (details = c)" />
			</template>
		</template>

		<CourseDetailsDialog :course="details" @close="details = null" />
		<!-- Students figure: the same list as the dashboard's, for every year's classes -->
		<DrillDialog :d="drill" />
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import KpiTile from "../components/common/KpiTile.vue";
import CourseFilters from "../components/courses/CourseFilters.vue";
import CourseCard from "../components/courses/CourseCard.vue";
import CourseTable from "../components/courses/CourseTable.vue";
import CourseDetailsDialog from "../components/courses/CourseDetailsDialog.vue";
import DrillDialog from "../components/dashboard/DrillDialog.vue";
import { useDrilldown } from "../composables/useDrilldown";
import { useMyCourses } from "../composables/usePortalData";
import { session } from "../stores/session";

const res = useMyCourses();
const all = computed(() => res.data?.classes || []);
const summary = computed(() => res.data?.summary || {});

const search = ref("");
const years = ref([]);
const terms = ref([]);
const statuses = ref([]);
const details = ref(null);
const drill = useDrilldown();

// Grid or list: this device's last choice (key "fp-course-view")
const view = ref(readView());
function readView() {
	try {
		const saved = localStorage.getItem("fp-course-view");
		if (saved === "grid" || saved === "list") return saved;
	} catch {
		/* storage blocked */
	}
	return "grid";
}
watch(view, (v) => {
	try {
		localStorage.setItem("fp-course-view", v);
	} catch {
		/* storage blocked */
	}
});

// Opens on the current academic year (as before); every year on the classes can be picked
watch(
	() => res.data,
	(d) => {
		if (d && !years.value.length && d.current_year) years.value = [d.current_year];
	},
	{ immediate: true },
);

// Terms of the chosen years only; a term of a year no longer chosen is dropped
const termOptions = computed(() =>
	(res.data?.terms || []).filter(([, year]) => !years.value.length || years.value.includes(year)).map(([term]) => term),
);
watch(termOptions, (opts) => (terms.value = terms.value.filter((t) => opts.includes(t))));

const rows = computed(() => {
	const q = search.value.trim().toLowerCase();
	return all.value.filter(
		(c) =>
			(!q || [c.label, c.course, c.programme, c.name].some((v) => String(v || "").toLowerCase().includes(q))) &&
			(!years.value.length || years.value.includes(c.academic_year)) &&
			(!terms.value.length || terms.value.includes(c.academic_term)) &&
			(!statuses.value.length || statuses.value.includes(c.status)),
	);
});

function clearAll() {
	search.value = "";
	years.value = [];
	terms.value = [];
	statuses.value = [];
}
function reset() {
	clearAll();
	if (res.data?.current_year) years.value = [res.data.current_year];
}
</script>
