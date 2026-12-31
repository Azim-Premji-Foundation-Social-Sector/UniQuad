<template>
	<!-- Current courses with their attendance (Student Portal Settings > Course Insights Panel).
	     Full width on the dashboard: one tile per course, up to three across. -->
	<SectionCard title="Course Insights" icon="lucide-book-open">
		<template v-if="coursesOn" #actions>
			<Button variant="ghost" size="sm" icon-right="lucide-chevron-right" label="All courses" :route="{ name: 'courses' }" />
		</template>
		<ul v-if="courses.length" class="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
			<li v-for="c in courses" :key="c.class_name || c.course" class="rounded-5 border border-sp-border px-3 py-2.5">
				<div class="flex items-start justify-between gap-3">
					<div class="min-w-0">
						<p class="truncate text-sm-semibold text-ink-gray-9" :title="c.course_name">{{ c.course_name }}</p>
						<p class="truncate text-xs text-ink-gray-5">
							{{ c.faculty !== "—" ? c.faculty : "Faculty not assigned" }}<template v-if="c.credits"> · {{ c.credits }} credit{{ c.credits == 1 ? "" : "s" }}</template>
						</p>
					</div>
					<div class="shrink-0 text-right">
						<p class="text-sm-semibold tabular-nums" :class="c.band ? TONE_TEXT[c.band.tone] : 'text-ink-gray-4'">{{ c.has_attendance ? percent(c.attendance_pct) : "—" }}</p>
						<p v-if="c.band" class="text-[11px] text-ink-gray-5">{{ c.band.label }}</p>
					</div>
				</div>
				<div v-if="c.band" class="mt-2 h-1 overflow-hidden rounded-full bg-surface-gray-2" aria-hidden="true">
					<div class="h-full rounded-full" :class="TONE_BAR[c.band.tone]" :style="{ width: `${Math.min(100, c.attendance_pct)}%` }" />
				</div>
			</li>
		</ul>
		<EmptyState v-else compact icon="lucide-book-x" title="No current courses" description="Your courses appear here once you are enrolled in classes." />
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import { TONE_BAR, TONE_TEXT, attendanceBand } from "../../utils/attendance";
import { percent } from "../../utils/format";

const props = defineProps({
	// [{ class_name, course, course_name, credits, faculty, attendance_pct, has_attendance }]
	items: { type: Array, default: () => [] },
	settings: { type: Object, default: () => ({}) },
	coursesOn: { type: Boolean, default: false },
});

const courses = computed(() =>
	props.items.map((c) => ({ ...c, band: c.has_attendance ? attendanceBand(c.attendance_pct, props.settings) : null })),
);
</script>
