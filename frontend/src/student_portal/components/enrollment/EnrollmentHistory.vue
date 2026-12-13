<template>
	<!-- One entry per Academic Log year; open one to see that year's courses -->
	<div class="space-y-2">
		<details v-for="e in history" :key="e.key" class="sp-card group overflow-hidden" :class="e.is_current ? 'border-sp-accent' : ''">
			<summary class="flex min-h-14 cursor-pointer list-none items-center gap-3 px-4 py-3">
				<span class="size-2.5 shrink-0 rounded-full" :class="e.is_current ? 'bg-sp-accent' : 'bg-surface-gray-4'" aria-hidden="true" />
				<div class="min-w-0 flex-1">
					<div class="text-base-semibold text-ink-gray-9">
						{{ e.year_no ? `Year ${e.year_no}` : e.academic_year || "Enrolment" }}
						<span v-if="e.year_no && e.academic_year" class="font-normal text-ink-gray-5">· {{ e.academic_year }}</span>
					</div>
					<div class="truncate text-xs text-ink-gray-5">{{ meta(e) }}</div>
				</div>
				<div class="flex shrink-0 flex-wrap items-center justify-end gap-1.5">
					<span v-if="e.is_current" class="rounded-full bg-sp-accent-soft px-2 py-0.5 text-xs font-semibold text-sp-accent">Current</span>
					<StatusBadge :status="e.is_upcoming ? 'Upcoming' : e.status" />
				</div>
				<span class="lucide-chevron-down size-5 shrink-0 text-ink-gray-5 transition-transform group-open:rotate-180" aria-hidden="true" />
			</summary>
			<div class="border-t border-sp-border px-4 py-3">
				<ul v-if="e.courses.length" class="divide-y divide-sp-border">
					<li v-for="(c, i) in e.courses" :key="i" class="flex flex-wrap items-center gap-x-3 gap-y-1 py-2" :class="c.status === 'Dropped' ? 'opacity-60' : ''">
						<div class="min-w-0 flex-1 basis-48">
							<div class="break-words text-sm font-semibold text-ink-gray-8">{{ c.course_name }}</div>
							<div class="text-xs text-ink-gray-5">{{ c.course_code }} · {{ c.course_type }} · {{ plural(c.credits, "credit") }}</div>
						</div>
						<span class="text-sm text-ink-gray-7">Grade <strong class="text-ink-gray-9">{{ c.grade || "—" }}</strong></span>
						<StatusBadge :status="c.status" />
					</li>
				</ul>
				<p v-else class="py-1 text-sm text-ink-gray-5">No courses recorded for this year.</p>
				<p v-if="e.faculty_advisor_name" class="mt-2 text-xs text-ink-gray-5">Faculty adviser: {{ e.faculty_advisor_name }}</p>
			</div>
		</details>
	</div>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import { formatDate, plural } from "../../utils/format";

defineProps({
	// [{ key, name, academic_year, year_no, status, is_current, is_upcoming, enrollment_date,
	//    faculty_advisor_name, total_credits, courses: [{ course_code, course_name, course_type, credits, status, grade }] }]
	history: { type: Array, default: () => [] },
});

function meta(e) {
	const parts = [e.name, plural(e.courses.length, "course")];
	if (e.total_credits) parts.push(`${e.total_credits} credits`);
	if (e.enrollment_date) parts.push(`Enrolled ${formatDate(e.enrollment_date)}`);
	return parts.join(" · ");
}
</script>
