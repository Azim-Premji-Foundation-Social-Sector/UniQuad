<template>
	<!-- One class: programme, course, status, year, figures, attendance bar, next session, actions -->
	<article class="fp-card fp-fade flex flex-col overflow-hidden">
		<div class="fp-card-pad flex flex-1 flex-col gap-3">
			<div class="flex items-start justify-between gap-2">
				<span v-if="course.programme" class="truncate rounded-full bg-fp-accent-soft px-2.5 py-0.5 text-2xs font-semibold text-fp-accent" :title="course.programme">
					{{ course.programme }}
				</span>
				<StatusBadge class="ml-auto" :status="course.status" :tone="course.status === 'Active' ? 'success' : 'neutral'" />
			</div>
			<div>
				<h3 class="text-base-semibold leading-snug text-ink-gray-9">{{ course.label }}</h3>
				<p class="mt-0.5 text-xs text-ink-gray-5">{{ course.academic_term || course.academic_year }} · <span class="font-mono">{{ course.name }}</span></p>
			</div>
			<dl class="grid grid-cols-3 gap-2 rounded-4 bg-surface-gray-1 p-2.5 text-center">
				<div v-for="m in metrics" :key="m.label">
					<dt class="text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">{{ m.label }}</dt>
					<dd class="text-lg-bold text-ink-gray-9">{{ m.value }}</dd>
				</div>
			</dl>
			<div v-if="band">
				<div class="mb-1 flex justify-between text-xs">
					<span class="text-ink-gray-6">Avg attendance</span>
					<span class="font-semibold" :class="TONE_TEXT[band.tone]">{{ course.avg_attendance }}% · {{ band.label }}</span>
				</div>
				<div class="h-1.5 overflow-hidden rounded-full bg-surface-gray-2">
					<div class="h-full rounded-full" :class="TONE_BAR[band.tone]" :style="{ width: Math.min(100, course.avg_attendance) + '%' }" />
				</div>
			</div>
			<p class="flex items-start gap-1.5 text-sm text-ink-gray-7">
				<span class="lucide-calendar-clock mt-0.5 size-4 shrink-0 text-fp-accent" aria-hidden="true" />
				<span v-if="course.next_session">
					{{ course.next_session.date_fmt }} · {{ course.next_session.from_time }}<template v-if="course.next_session.to_time"> – {{ course.next_session.to_time }}</template>
					<template v-if="course.next_session.room"> · {{ course.next_session.room }}</template>
				</span>
				<span v-else class="text-ink-gray-5">No upcoming sessions</span>
			</p>
			<p v-if="course.pending_sessions" class="flex items-center gap-1.5 text-xs font-medium text-fp-warning">
				<span class="lucide-triangle-alert size-3.5" aria-hidden="true" />{{ course.pending_sessions }} session{{ course.pending_sessions === 1 ? "" : "s" }} pending attendance
			</p>
		</div>
		<div class="flex items-stretch border-t border-fp-border">
			<RouterLink :to="{ name: 'attendance', query: { class_name: course.name } }" class="flex min-w-0 flex-1 items-center justify-center gap-1.5 py-2.5 text-sm-medium text-ink-gray-7 hover:bg-fp-accent-soft hover:text-fp-accent">
				<span class="lucide-user-check size-4 shrink-0" aria-hidden="true" />Attendance
			</RouterLink>
			<RouterLink v-if="session.menu.marks" :to="{ name: 'marks', query: { course: course.course, academic_term: course.academic_term } }" class="flex min-w-0 flex-1 items-center justify-center gap-1.5 border-l border-fp-border py-2.5 text-sm-medium text-ink-gray-7 hover:bg-fp-accent-soft hover:text-fp-accent">
				<span class="lucide-graduation-cap size-4 shrink-0" aria-hidden="true" />Grades
			</RouterLink>
			<button
				type="button"
				class="flex min-w-0 flex-1 items-center justify-center gap-1.5 border-l border-fp-border py-2.5 text-sm-medium text-ink-gray-7 hover:bg-fp-accent-soft hover:text-fp-accent"
				@click="$emit('details')"
			>
				<span class="lucide-info size-4 shrink-0" aria-hidden="true" />Details
			</button>
			<a
				v-if="lmsUrl"
				:href="lmsUrl"
				target="_blank"
				rel="noopener noreferrer"
				class="flex shrink-0 items-center justify-center border-l border-fp-border px-3.5 py-2.5 text-fp-accent hover:bg-fp-accent-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-fp-accent"
				title="Open in LMS"
				:aria-label="`Open ${course.label} in LMS`"
			>
				<span class="lucide-external-link size-4" aria-hidden="true" />
			</a>
		</div>
	</article>
</template>

<script setup>
import { computed } from "vue";
import StatusBadge from "../common/StatusBadge.vue";
import { session } from "../../stores/session";
import { attendanceBand, TONE_BAR, TONE_TEXT } from "../../utils/attendance";

const props = defineProps({
	course: { type: Object, required: true }, // a row of get_my_courses().classes
});
defineEmits(["details"]);

const lmsUrl = computed(() => props.course.lms_url || "");
const band = computed(() => attendanceBand(props.course.avg_attendance, session.settings));
const metrics = computed(() => [
	{ label: "Students", value: props.course.student_count },
	{ label: "Credits", value: props.course.credits || "—" },
	{ label: "Sessions", value: props.course.total_sessions },
]);
</script>
