<template>
	<!-- One current course: code, name, type, credits, term, faculty, attendance bar, eligibility -->
	<article class="sp-card flex min-w-0 flex-col p-4" :class="elective ? 'border-l-4 border-l-sp-accent-mid' : 'border-l-4 border-l-sp-accent'">
		<div class="text-xs font-semibold text-sp-accent">{{ course.course_code }}</div>
		<h3 class="break-words text-base-semibold text-ink-gray-9">{{ course.course_name }}</h3>
		<div class="mt-2 flex flex-wrap gap-1.5 text-xs">
			<span class="rounded-full px-2 py-0.5 font-semibold" :class="elective ? 'bg-sp-accent-soft text-sp-accent' : 'bg-surface-gray-2 text-ink-gray-7'">{{ course.course_type || "—" }}</span>
			<span class="rounded-full bg-surface-gray-2 px-2 py-0.5 font-semibold text-ink-gray-7">{{ plural(course.credits, "credit") }}</span>
			<span v-if="course.term" class="max-w-full truncate rounded-full bg-surface-gray-2 px-2 py-0.5 text-ink-gray-7">{{ course.term }}</span>
		</div>
		<div class="mt-3 flex items-center gap-1.5 text-sm" :class="course.faculty ? 'text-ink-gray-7' : 'text-ink-gray-4'">
			<span class="lucide-user size-4 shrink-0" aria-hidden="true" />
			<span class="truncate">{{ course.faculty || "Faculty not assigned" }}</span>
		</div>

		<div class="mt-3 border-t border-sp-border pt-3">
			<div class="flex items-center justify-between gap-2 text-sm">
				<span class="text-ink-gray-5">Attendance</span>
				<span v-if="course.attendance_pct == null" class="text-ink-gray-4">Not recorded yet</span>
				<span v-else class="font-bold tabular-nums" :class="TONE_TEXT[band?.tone]">{{ percent(course.attendance_pct) }}</span>
			</div>
			<div class="relative mt-1.5 h-1.5 rounded-full bg-surface-gray-3" role="img" :aria-label="`Attendance ${percent(course.attendance_pct)}, minimum ${minimum}%`">
				<div v-if="course.attendance_pct != null" class="h-1.5 rounded-full" :class="TONE_BAR[band?.tone]" :style="{ width: `${Math.max(0, Math.min(100, course.attendance_pct))}%` }" />
				<div class="absolute -top-1 h-3.5 w-0.5 bg-ink-gray-7" :style="{ left: `${Math.min(minimum, 100)}%` }" aria-hidden="true" />
			</div>
			<div class="mt-2.5 flex items-center justify-between gap-2">
				<StatusBadge v-if="course.eligible == null" status="Pending" label="Eligibility pending" tone="neutral" />
				<StatusBadge v-else-if="course.eligible" status="Eligible" label="Exam eligible" />
				<StatusBadge v-else status="Not Eligible" label="Not eligible" />
				<RouterLink :to="{ name: 'attendance' }" class="inline-flex min-h-10 items-center text-sm text-ink-gray-5 hover:text-sp-accent">Details ›</RouterLink>
			</div>
		</div>
	</article>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import StatusBadge from "../common/StatusBadge.vue";
import { session } from "../../stores/session";
import { attendanceBand, TONE_BAR, TONE_TEXT } from "../../utils/attendance";
import { percent, plural } from "../../utils/format";

const props = defineProps({
	// { course_code, course_name, course_type, credits, term, faculty, attendance_pct (null = none),
	//   minimum, eligible (null = pending) }
	course: { type: Object, required: true },
});

const elective = computed(() => props.course.course_type === "Elective");
const band = computed(() => attendanceBand(props.course.attendance_pct, session.settings));
// The course's own minimum, else the portal's "good" threshold (the old page hard-coded 75)
const minimum = computed(() => Math.round(Number(props.course.minimum) || Number(session.settings.att_good_threshold) || 75));
</script>
