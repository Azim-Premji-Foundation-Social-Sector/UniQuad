<template>
	<!-- One course's attendance: band label, %, hours, bar with the minimum marker, facts, eligibility -->
	<article class="sp-card flex min-w-0 flex-col overflow-hidden" :class="low ? 'border-sp-danger' : ''">
		<div class="flex items-start justify-between gap-3 px-4 pt-4">
			<div class="min-w-0">
				<div v-if="course.term" class="text-2xs font-bold uppercase tracking-wide text-ink-gray-5">{{ course.term }}</div>
				<h3 class="break-words text-base-semibold text-ink-gray-9">{{ course.course_name }}</h3>
				<div v-if="meta" class="text-xs text-ink-gray-5">{{ meta }}</div>
			</div>
			<StatusBadge v-if="band" :status="band.label" :tone="band.tone" :icon="false" />
			<StatusBadge v-else status="No classes yet" tone="neutral" :icon="false" />
		</div>

		<div class="flex-1 px-4 pb-4 pt-3">
			<div class="flex flex-wrap items-baseline justify-between gap-2">
				<span class="text-3xl-bold tabular-nums" :class="course.pct == null ? 'text-ink-gray-4' : low ? 'text-sp-danger' : 'text-ink-gray-9'">{{ percent(course.pct) }}</span>
				<span class="text-sm text-ink-gray-6"><strong class="text-ink-gray-8">{{ hours(course.attended_hours) }}</strong> / {{ hours(course.class_hours) }} h attended</span>
			</div>
			<div
				class="relative mt-2 h-2 rounded-full bg-surface-gray-3"
				role="img"
				:aria-label="`${course.course_name}: ${percent(course.pct)} attendance, minimum ${minimum}%`"
			>
				<div class="h-2 rounded-full" :class="low ? 'bg-sp-danger' : TONE_BAR[band?.tone] || 'bg-surface-gray-4'" :style="{ width: `${barWidth}%` }" />
				<div class="absolute -top-1 h-4 w-0.5 bg-ink-gray-7" :style="{ left: `${Math.min(minimum, 100)}%` }" aria-hidden="true" />
			</div>
			<dl class="mt-3 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
				<div><dt class="text-xs text-ink-gray-5">Minimum</dt><dd class="font-semibold text-ink-gray-8">{{ minimum }}%</dd></div>
				<div>
					<dt class="text-xs text-ink-gray-5">Shortfall</dt>
					<dd class="font-semibold" :class="course.shortfall > 0 ? 'text-sp-danger' : 'text-ink-gray-8'">{{ course.shortfall > 0 ? `${course.shortfall}%` : "None" }}</dd>
				</div>
				<div v-if="course.office_hours > 0"><dt class="text-xs text-ink-gray-5">Office Hours</dt><dd class="font-semibold text-ink-gray-8">{{ hours(course.office_hours) }}h</dd></div>
				<div v-if="course.condonation_hours > 0"><dt class="text-xs text-ink-gray-5">Condoned</dt><dd class="font-semibold text-ink-gray-8">{{ hours(course.condonation_hours) }}h</dd></div>
			</dl>
		</div>

		<div class="border-t border-sp-border bg-surface-gray-1 px-4 py-2.5">
			<StatusBadge v-if="course.eligible_for_exam === true" status="Eligible" label="Exam eligible" />
			<StatusBadge v-else-if="course.eligible_for_exam === false" status="Not Eligible" label="Not eligible for exam" />
			<StatusBadge v-else status="Pending" label="Eligibility pending" tone="neutral" />
		</div>
	</article>
</template>

<script setup>
import { computed } from "vue";
import StatusBadge from "../common/StatusBadge.vue";
import { session } from "../../stores/session";
import { attendanceBand, TONE_BAR } from "../../utils/attendance";
import { percent } from "../../utils/format";

const props = defineProps({
	// { term, course_name, course_code, credits, pct (null = no classes held), minimum, shortfall,
	//   attended_hours, class_hours, office_hours, condonation_hours, eligible_for_exam (null = pending) }
	course: { type: Object, required: true },
});

const band = computed(() => attendanceBand(props.course.pct, session.settings));
const minimum = computed(() => Math.round(Number(props.course.minimum) || 0));
const low = computed(() => props.course.pct != null && props.course.pct < Number(props.course.minimum));
const barWidth = computed(() => Math.max(0, Math.min(100, Number(props.course.pct) || 0)));
const meta = computed(() => [props.course.course_code, props.course.credits ? `${props.course.credits} credits` : ""].filter(Boolean).join(" · "));

// 7.5 → "7.5", 7 → "7" (the old page cut 7.5 h to 7)
const hours = (h) => String(Number((Number(h) || 0).toFixed(1)));
</script>
