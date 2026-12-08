<template>
	<!-- Today's sessions, the coming week's classes and the next attendance sessions
	     (Student Portal Settings > Today's Sessions Panel) -->
	<SectionCard title="Today's Sessions" icon="lucide-clock">
		<template v-if="timetableOn" #actions>
			<Button variant="ghost" size="sm" icon-right="lucide-chevron-right" label="Timetable" :route="{ name: 'timetable' }" />
		</template>
		<div class="space-y-4">
			<ul v-if="today.length" class="space-y-2">
				<li v-for="c in today" :key="c.name" class="flex items-center gap-3 rounded-5 border border-sp-border px-3 py-2.5">
					<div class="w-[5.5rem] shrink-0 border-r border-sp-border pr-3">
						<p class="text-sm-semibold tabular-nums text-ink-gray-9">{{ c.from_time || "—" }}</p>
						<p v-if="c.to_time" class="text-xs tabular-nums text-ink-gray-5">{{ c.to_time }}</p>
					</div>
					<div class="min-w-0">
						<p class="break-words text-sm-semibold text-ink-gray-9">{{ c.course_name }}</p>
						<p class="flex flex-wrap gap-x-3 text-xs text-ink-gray-6">
							<span v-if="c.venue" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3" aria-hidden="true" />{{ c.venue }}</span>
							<span v-if="c.faculty" class="inline-flex items-center gap-1"><span class="lucide-user size-3" aria-hidden="true" />{{ c.faculty }}</span>
						</p>
					</div>
				</li>
			</ul>
			<EmptyState v-else compact icon="lucide-coffee" title="No classes today" description="Enjoy the free time, or check the week ahead below." />

			<div v-if="later.length">
				<h3 class="mb-1.5 text-xs font-bold uppercase tracking-wide text-ink-gray-5">This week</h3>
				<ul class="divide-y divide-[var(--sp-border)]">
					<li v-for="c in later" :key="c.name" class="flex items-baseline justify-between gap-3 py-1.5 text-sm">
						<span class="min-w-0 truncate text-ink-gray-8">{{ c.course_name }}</span>
						<span class="shrink-0 text-xs tabular-nums text-ink-gray-5">{{ c.date_fmt }} · {{ c.from_time }}</span>
					</li>
				</ul>
			</div>

			<div v-if="sessions.length">
				<h3 class="mb-1.5 text-xs font-bold uppercase tracking-wide text-ink-gray-5">Upcoming attendance sessions</h3>
				<ul class="divide-y divide-[var(--sp-border)]">
					<li v-for="s in sessions" :key="s.name" class="flex items-baseline justify-between gap-3 py-1.5 text-sm">
						<span class="min-w-0 truncate text-ink-gray-8">{{ s.course_name }}<span v-if="s.session_type" class="text-ink-gray-5"> · {{ s.session_type }}</span></span>
						<span class="shrink-0 text-xs tabular-nums text-ink-gray-5">{{ s.date_fmt }}<template v-if="s.from_time"> · {{ s.from_time }}</template></span>
					</li>
				</ul>
			</div>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";

const props = defineProps({
	// [{ name, course_name, from_time, to_time, venue, faculty }]
	today: { type: Array, default: () => [] },
	// next 7 days: [{ name, course_name, date_fmt, from_time, is_today }]
	week: { type: Array, default: () => [] },
	// [{ name, course_name, session_type, date_fmt, from_time }]
	sessions: { type: Array, default: () => [] },
	timetableOn: { type: Boolean, default: false },
});

const later = computed(() => props.week.filter((c) => !c.is_today));
</script>
