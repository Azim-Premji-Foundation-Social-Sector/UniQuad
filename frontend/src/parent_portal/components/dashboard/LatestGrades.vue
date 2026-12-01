<template>
	<!-- Parent Portal Settings > Dashboard Features > Latest Result Card -->
	<SectionCard title="Grades" icon="lucide-graduation-cap" flush>
		<template v-if="link" #actions>
			<RouterLink :to="link" class="inline-flex items-center gap-1 whitespace-nowrap text-sm-semibold text-pp-accent hover:underline">
				View all grades <span class="lucide-arrow-right size-4" aria-hidden="true" />
			</RouterLink>
		</template>
		<LoadError v-if="failed" compact what="grades" @retry="$emit('retry')" />
		<template v-else-if="result">
			<div class="px-5 pb-1 pt-4">
				<div class="text-base-semibold text-ink-gray-9">{{ result.exam_name }}</div>
				<div class="mt-0.5 text-sm text-ink-gray-6">
					Published {{ formatDate(result.published_on) }}
					<template v-if="publishedCount > 1"> · {{ publishedCount }} assessments published</template>
				</div>
			</div>
			<ul v-if="grades.length">
				<li v-for="g in grades.slice(0, 6)" :key="g.course_name" class="flex items-center gap-3 border-b border-pp-border px-5 py-3 last:border-b-0">
					<span class="min-w-0 flex-1 truncate text-base-medium text-ink-gray-9" :title="g.course_name">{{ g.course_name }}</span>
					<GradeChip :grade="g.grade" />
				</li>
			</ul>
			<p v-if="grades.length > 6" class="px-5 pb-4 text-sm text-ink-gray-6">+ {{ grades.length - 6 }} more on the Grades page</p>
			<EmptyState v-if="!grades.length" compact icon="lucide-award" title="Grades not available" description="Course grades are not available yet." />
		</template>
		<EmptyState v-else compact icon="lucide-clipboard-check" title="No grades published yet" description="Grades will appear once published." />
	</SectionCard>
</template>

<script setup>
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import GradeChip from "../common/GradeChip.vue";
import { formatDate } from "../../utils/format";

defineProps({
	// { exam_name, published_on }
	result: { type: Object, default: null },
	// [{ course_name, grade }]
	grades: { type: Array, default: () => [] },
	publishedCount: { type: Number, default: 0 },
	failed: { type: Boolean, default: false },
	link: { type: Object, default: null },
});
defineEmits(["retry"]);
</script>
