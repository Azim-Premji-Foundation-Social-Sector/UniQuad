<template>
	<!-- One class session: time, course, venue / students, and its attendance state -->
	<li class="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
		<div class="flex w-[4.5rem] shrink-0 flex-col items-center rounded-4 px-1 py-1.5 text-center" :class="s.cancelled ? 'bg-surface-gray-2 text-ink-gray-5' : 'bg-fp-accent-soft text-fp-accent'">
			<span v-if="showDate" class="text-2xs font-bold uppercase">{{ s.date_label }}</span>
			<span class="text-xs-semibold tabular-nums">{{ s.from_time || "—" }}</span>
			<span v-if="!showDate && s.to_time" class="text-2xs text-ink-gray-5">to {{ s.to_time }}</span>
		</div>
		<div class="min-w-0 flex-1">
			<p class="truncate text-sm-semibold text-ink-gray-9" :class="s.cancelled ? 'line-through' : ''" :title="s.course_name">{{ s.course_name }}</p>
			<p class="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-ink-gray-5">
				<span v-if="s.venue" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ s.venue }}</span>
				<span v-if="!showDate" class="inline-flex items-center gap-1"><span class="lucide-users size-3.5" aria-hidden="true" />{{ s.total_students }} students</span>
			</p>
		</div>
		<template v-if="!showDate">
			<StatusBadge v-if="s.cancelled" :status="s.status" tone="neutral" />
			<RouterLink
				v-else-if="s.attendance_marked"
				:to="markLink"
				class="shrink-0"
				:aria-label="`View attendance for ${s.course_name}`"
			>
				<StatusBadge status="Marked" tone="success" />
			</RouterLink>
			<RouterLink v-else :to="markLink" class="shrink-0 rounded-full" :aria-label="`Mark attendance for ${s.course_name}`">
				<StatusBadge status="Pending" tone="warning" />
			</RouterLink>
		</template>
	</li>
</template>

<script setup>
import { computed } from "vue";
import StatusBadge from "../common/StatusBadge.vue";

const props = defineProps({
	// { name, course_name, date_label, from_time, to_time, venue, total_students, status, cancelled, attendance_marked }
	s: { type: Object, required: true },
	// Upcoming list: show the date instead of the end time / students / state
	showDate: { type: Boolean, default: false },
});

const markLink = computed(() => ({ name: "attendance", query: { mark: props.s.name, from: "dashboard" } }));
</script>
