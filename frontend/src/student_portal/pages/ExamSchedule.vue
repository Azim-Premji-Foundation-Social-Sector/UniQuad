<template>
	<div class="space-y-4">
		<PageHeader title="Assessment Schedule" description="Assessment dates and submission deadlines of your courses this term.">
			<template v-if="data?.term" #actions><TermChip :term="data.term" /></template>
		</PageHeader>
		<PageSkeleton v-if="page.loading && !data" :blocks="['kpi-2', 'table-5']" what="the assessment schedule" />
		<LoadError v-else-if="page.error && !data" what="your assessment schedule" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<section class="grid gap-3 sm:grid-cols-2" aria-label="Assessment summary">
				<KpiTile label="Upcoming assessments" icon="lucide-calendar-clock" :value="data.upcoming_count" sub="scheduled ahead" />
				<KpiTile label="Next assessment date" icon="lucide-calendar-check" :sub="data.next_date ? data.next_course : 'none scheduled'">
					<div class="truncate text-xl-bold leading-tight" :class="data.next_date ? 'text-ink-gray-9' : 'text-ink-gray-4'">{{ data.next_date || "–" }}</div>
				</KpiTile>
			</section>

			<div v-if="!data.plans.length" class="sp-card">
				<EmptyState
					icon="lucide-calendar-x"
					title="No assessment schedule for this term yet"
					description="Assessment plans for your current courses will appear here once published by the Examinations Office."
				/>
			</div>
			<AssessmentPlan v-for="p in data.plans" :key="p.name" :plan="p" />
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
import AssessmentPlan from "../components/exams/AssessmentPlan.vue";
import { examsApi } from "../services/exams";

const page = examsApi.examSchedule();
const data = computed(() => page.data);
</script>
