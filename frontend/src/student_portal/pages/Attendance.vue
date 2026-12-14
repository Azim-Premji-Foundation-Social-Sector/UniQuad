<template>
	<div class="space-y-4">
		<PageHeader title="Attendance" />
		<PageSkeleton v-if="page.loading && !data" :blocks="['kpi-4', 'tabs', 'list-4', 'calendar']" what="attendance" />
		<LoadError v-else-if="page.error && !data" what="your attendance" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<section class="grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-4" aria-label="Attendance summary">
				<KpiTile label="Ongoing courses" icon="lucide-book-open" :value="String(data.stats.total ?? 0)" sub="With attendance records" />
				<KpiTile label="Average" icon="lucide-chart-column" :value="percent(data.stats.avg)" :empty="data.stats.avg == null" sub="Across courses with classes held" />
				<KpiTile :label="`Below ${threshold}%`" icon="lucide-triangle-alert" :value="String(data.stats.below ?? 0)" :tone="data.stats.below ? 'danger' : ''" sub="Courses to watch" />
				<KpiTile label="Exam eligible" icon="lucide-shield-check" :value="String(data.stats.eligible ?? 0)" :sub="`of ${data.stats.total} courses`" />
			</section>

			<!-- Underlined tab bar: the active view is clear at a glance -->
			<div class="sp-card sp-scroll-x px-2">
				<div class="flex min-w-max gap-1" role="tablist" aria-label="Attendance views" @keydown="onTabKey">
					<button
						v-for="t in TABS"
						:id="`att-tab-${t.value}`"
						:key="t.value"
						type="button"
						role="tab"
						:aria-selected="tab === t.value"
						:tabindex="tab === t.value ? 0 : -1"
						class="-mb-px flex min-h-11 items-center gap-2 border-b-2 px-3 text-base-medium transition-colors"
						:class="tab === t.value ? 'border-sp-accent text-sp-accent' : 'border-transparent text-ink-gray-6 hover:text-ink-gray-9'"
						@click="tab = t.value"
					>
						<span :class="[t.iconLeft, 'size-4 shrink-0']" aria-hidden="true" />{{ t.label }}
					</button>
				</div>
			</div>

			<template v-if="tab === 'overview'">
				<div v-if="!data.courses.length" class="sp-card">
					<EmptyState icon="lucide-calendar-check" title="No attendance records yet" description="Attendance will appear here once sessions have been recorded." />
				</div>
				<template v-else>
					<div class="flex flex-wrap items-center justify-between gap-2 px-1">
						<h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9">
							<span class="lucide-chart-column size-[18px] text-sp-accent" aria-hidden="true" />Course-wise attendance
						</h2>
						<span class="inline-flex items-center gap-1.5 text-xs text-ink-gray-5"><span class="h-3 w-0.5 bg-ink-gray-7" aria-hidden="true" />Minimum required</span>
					</div>
					<div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
						<CourseBox v-for="c in data.courses" :key="c.class_name || c.course_name" :course="c" />
					</div>
				</template>
				<AttendanceCalendar :initial="data.calendar" @open-day="openDay" />
			</template>

			<ParticipationTab
				v-else-if="tab === 'oh'"
				kind="OH"
				title="Office Hours"
				:groups="data.oh"
				empty-icon="lucide-clock"
				empty-title="No Office Hours yet"
				empty-description="Office Hours sessions for your group will appear here."
				@view="(v) => (viewing = v)"
			/>
			<ParticipationTab
				v-else
				kind="Class Participation"
				title="Class Participation"
				:groups="data.cp"
				empty-icon="lucide-users"
				empty-title="No Class Participation yet"
				empty-description="Class Participation weeks for your courses will appear here."
				@view="(v) => (viewing = v)"
			/>
		</template>

		<DayDialog :open="!!day.date" :date="day.date" :day="day.data" @close="day.date = ''" />
		<SessionDialog :item="viewing" @close="viewing = null" />
	</div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import KpiTile from "../components/common/KpiTile.vue";
import EmptyState from "../components/common/EmptyState.vue";
import CourseBox from "../components/attendance/CourseBox.vue";
import AttendanceCalendar from "../components/attendance/AttendanceCalendar.vue";
import DayDialog from "../components/attendance/DayDialog.vue";
import ParticipationTab from "../components/attendance/ParticipationTab.vue";
import SessionDialog from "../components/attendance/SessionDialog.vue";
import { academicsApi } from "../services/academics";
import { session } from "../stores/session";
import { percent } from "../utils/format";

const page = academicsApi.attendance();
const data = computed(() => page.data);
const threshold = computed(() => Math.round(Number(data.value?.thresholds?.good ?? session.settings.att_good_threshold) || 75));

// Tabs, deep-linkable: /student-portal/attendance?tab=oh | cp
const TABS = [
	{ value: "overview", label: "Overview", iconLeft: "lucide-calendar-check" },
	{ value: "oh", label: "Office Hours", iconLeft: "lucide-clock" },
	{ value: "cp", label: "Class Participation", iconLeft: "lucide-users" },
];
const route = useRoute();
const router = useRouter();
const tab = computed({
	get: () => (TABS.some((t) => t.value === route.query.tab) ? route.query.tab : "overview"),
	set: (v) => router.replace({ query: { ...route.query, tab: v === "overview" ? undefined : v } }),
});

// Arrow keys move between tabs (WAI-ARIA tabs pattern)
function onTabKey(e) {
	const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
	if (!step) return;
	const i = TABS.findIndex((t) => t.value === tab.value);
	const next = TABS[(i + step + TABS.length) % TABS.length].value;
	tab.value = next;
	document.getElementById(`att-tab-${next}`)?.focus();
}

const day = reactive({ date: "", data: null });
function openDay(date, info) {
	day.date = date;
	day.data = info;
}
const viewing = ref(null);
</script>
