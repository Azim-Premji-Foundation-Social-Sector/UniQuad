<template>
	<div class="space-y-4">
		<PageHeader title="My Enrolment" description="Current enrolment status, courses, and credit summary" />
		<PageSkeleton v-if="page.loading && !data" :blocks="['hero-lg', 'kpi-4', 'table-5']" what="your enrolment" />
		<LoadError v-else-if="page.error && !data" what="your enrolment" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<template v-if="data.active">
				<EnrollmentHero :active="data.active" :student="session.student || {}" :credits="data.credits" />

				<section class="grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-4" aria-label="Credit summary">
					<KpiTile label="Current courses" icon="lucide-book-open" :value="data.courses.length" :sub="data.dropped.length ? `${data.dropped.length} dropped` : ''" />
					<KpiTile label="Total credits" icon="lucide-star" :value="data.credits.total" />
					<KpiTile label="Core credits" icon="lucide-graduation-cap" :value="data.credits.core" />
					<KpiTile label="Elective credits" icon="lucide-library" :value="data.credits.elective" />
				</section>

				<SectionCard v-if="!data.courses.length" title="Enrolled courses" icon="lucide-book-open">
					<EmptyState compact icon="lucide-book-open" title="No courses yet" description="Courses will appear here once they are added to your enrolment." />
				</SectionCard>
				<section v-else class="space-y-3" aria-labelledby="enr-courses">
					<div class="flex flex-wrap items-baseline justify-between gap-2 px-1">
						<h2 id="enr-courses" class="flex items-center gap-2 text-lg-semibold text-ink-gray-9">
							<span class="lucide-book-open size-[18px] text-sp-accent" aria-hidden="true" />Enrolled courses
						</h2>
						<span class="text-xs text-ink-gray-5">Marker on each bar: minimum attendance for exam eligibility</span>
					</div>
					<div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
						<EnrolledCourseCard v-for="c in data.courses" :key="c.class_name || c.course || c.course_name" :course="c" />
					</div>
				</section>

				<SectionCard v-if="data.dropped.length" title="Dropped courses" icon="lucide-circle-minus" flush>
					<ul class="divide-y divide-sp-border">
						<li v-for="c in data.dropped" :key="c.class_name || c.course_name" class="flex items-center justify-between gap-3 px-4 py-3">
							<div class="min-w-0">
								<div class="break-words text-sm font-semibold text-ink-gray-8">{{ c.course_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ c.course_code }} · {{ c.course_type }} · {{ plural(c.credits, "credit") }}</div>
							</div>
							<StatusBadge status="Dropped" />
						</li>
					</ul>
				</SectionCard>
			</template>
			<div v-else class="sp-card flex items-start gap-2.5 border-sp-warning px-4 py-3 text-sm text-ink-gray-8" role="status">
				<span class="lucide-triangle-alert mt-0.5 size-4 shrink-0 text-sp-warning" aria-hidden="true" />
				<span><strong>No active enrolment found.</strong> Contact the Registrar's Office for assistance.</span>
			</div>

			<section v-if="data.history.length > 1" class="space-y-3" aria-labelledby="enr-history">
				<div class="flex flex-wrap items-baseline justify-between gap-2 px-1">
					<h2 id="enr-history" class="flex items-center gap-2 text-lg-semibold text-ink-gray-9">
						<span class="lucide-history size-[18px] text-sp-accent" aria-hidden="true" />Enrolment history
					</h2>
					<span class="text-xs text-ink-gray-5">{{ data.history.length }} academic years · select one to see its courses</span>
				</div>
				<EnrollmentHistory :history="data.history" />
			</section>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import KpiTile from "../components/common/KpiTile.vue";
import SectionCard from "../components/common/SectionCard.vue";
import EmptyState from "../components/common/EmptyState.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import EnrollmentHero from "../components/enrollment/EnrollmentHero.vue";
import EnrolledCourseCard from "../components/enrollment/EnrolledCourseCard.vue";
import EnrollmentHistory from "../components/enrollment/EnrollmentHistory.vue";
import { academicsApi } from "../services/academics";
import { session } from "../stores/session";
import { plural } from "../utils/format";

const page = academicsApi.enrollment();
const data = computed(() => page.data);
</script>
