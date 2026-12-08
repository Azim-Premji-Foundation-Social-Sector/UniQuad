<template>
	<div class="space-y-4">
		<PageHeader title="Courses" />
		<PageSkeleton v-if="page.loading && !data" :blocks="['cards-6']" what="your courses" />
		<LoadError v-else-if="page.error && !data" what="your courses" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<div v-if="!data.sections.length" class="sp-card">
				<EmptyState
					icon="lucide-book-open"
					title="No courses found"
					description="No classes are linked to your cohort yet. Please contact the Registrar's Office if this seems incorrect."
				/>
			</div>

			<section v-for="s in data.sections" :key="s.key" class="space-y-3" :aria-labelledby="`term-${s.key}`">
				<div class="sp-card flex items-center gap-3 px-4 py-3 sm:px-5">
					<span class="lucide-graduation-cap size-6 shrink-0 text-sp-accent" aria-hidden="true" />
					<div class="min-w-0">
						<h2 :id="`term-${s.key}`" class="text-lg text-ink-gray-9">{{ s.term_label }}</h2>
						<p class="text-sm text-ink-gray-5">{{ s.academic_year }}</p>
					</div>
				</div>
				<CourseCard v-for="c in s.courses" :key="c.class_name || c.course || c.course_name" :course="c" />
			</section>

			<div v-if="data.sections.length" class="sp-card flex flex-wrap items-center justify-between gap-4 p-5">
				<div class="flex items-start gap-4">
					<span class="flex size-12 shrink-0 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent">
						<span class="lucide-calendar size-6" aria-hidden="true" />
					</span>
					<div>
						<h3 class="text-lg-semibold text-ink-gray-9">Want to see your full schedule?</h3>
						<p class="text-p-sm text-ink-gray-5">View your complete timetable with all courses and sessions.</p>
					</div>
				</div>
				<Button variant="solid" class="sp-btn-brand" size="md" icon-left="lucide-calendar" label="View Timetable" :route="{ name: 'timetable' }" />
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import CourseCard from "../components/courses/CourseCard.vue";
import { academicsApi } from "../services/academics";

const page = academicsApi.courses();
const data = computed(() => page.data);
</script>
