<template>
	<div class="space-y-4">
		<PageHeader
			title="Exam Timetable"
			description="Your end-term and re-exam papers for the current term: date, time and your room. Quizzes, projects and submission deadlines are on Assessment Schedule."
		>
			<template v-if="data?.term" #actions><TermChip :term="data.term" /></template>
		</PageHeader>
		<PageSkeleton v-if="page.loading && !data" :blocks="['kpi-2', 'table-5']" what="the exam timetable" />
		<LoadError v-else-if="page.error && !data" what="your exam timetable" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<section class="grid gap-3 sm:grid-cols-2" aria-label="Exam summary">
				<KpiTile label="Upcoming exams" icon="lucide-calendar-clock" :value="data.upcoming_count" sub="from today" />
				<KpiTile label="Next exam" icon="lucide-calendar-check" :empty="!next" :sub="nextSub">
					<div class="truncate text-xl-bold leading-tight" :class="next ? 'text-ink-gray-9' : 'text-ink-gray-4'">{{ next ? next.date : "–" }}</div>
				</KpiTile>
			</section>

			<div v-if="!data.plans.length" class="sp-card">
				<EmptyState
					icon="lucide-calendar-x"
					title="No exam timetable for this term yet"
					description="Your exam dates for the current term appear here once the Examinations Office publishes the timetable."
				/>
			</div>
			<TimetablePlan v-for="p in data.plans" :key="p.name" :plan="p" />
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import KpiTile from "../components/common/KpiTile.vue";
import TermChip from "../components/common/TermChip.vue";
import TimetablePlan from "../components/exams/TimetablePlan.vue";
import { examsApi } from "../services/exams";

const page = examsApi.examTimetable();
const data = computed(() => page.data);
const next = computed(() => data.value?.next_exam || null);
const nextSub = computed(() => (next.value ? [next.value.course_name, next.value.time, next.value.room].filter(Boolean).join(" · ") : "none scheduled"));
</script>
