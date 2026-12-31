<template>
	<ul v-if="items.length" class="max-h-[424px] overflow-y-auto overscroll-contain" tabindex="0" aria-label="Upcoming sessions">
		<li v-for="(sc, i) in items" :key="i" class="flex items-center gap-3.5 border-b border-pp-border px-4 py-3 last:border-b-0 sm:px-5">
			<div
				class="w-12 shrink-0 rounded-5 border py-1 text-center"
				:class="sc.is_today ? 'border-pp-accent bg-pp-accent-soft' : 'border-pp-border'"
				aria-hidden="true"
			>
				<div class="text-lg-bold leading-tight text-ink-gray-9">{{ sc.day_num }}</div>
				<div class="text-[10.5px] font-bold tracking-[0.05em] text-pp-accent">{{ sc.month }}</div>
			</div>
			<div class="min-w-0 flex-1">
				<div class="truncate text-base-semibold text-ink-gray-9" :title="sc.course_name">{{ sc.course_name }}</div>
				<div class="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-sm text-ink-gray-6">
					<span class="sr-only">{{ sc.weekday }} {{ sc.day_num }} {{ sc.month }},</span>
					<span v-if="sc.venue" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ sc.venue }}</span>
					<span v-if="sc.instructor" class="inline-flex items-center gap-1"><span class="lucide-user size-3.5" aria-hidden="true" />{{ sc.instructor }}</span>
				</div>
			</div>
			<div class="shrink-0 text-right">
				<div v-if="sc.is_today" class="text-[10.5px] font-bold uppercase tracking-[0.05em] text-pp-accent">Today</div>
				<div class="whitespace-nowrap text-sm-bold text-ink-gray-9">{{ sc.from_time || "—" }}</div>
				<div v-if="sc.to_time" class="whitespace-nowrap text-xs text-ink-gray-5">to {{ sc.to_time }}</div>
				<div v-if="sc.status && sc.status !== 'Scheduled'" class="text-xs font-semibold" :class="sc.status === 'Completed' ? 'text-pp-success' : 'text-pp-warning'">
					{{ sc.status }}
				</div>
			</div>
		</li>
	</ul>
	<EmptyState v-else compact icon="lucide-calendar-days" title="No sessions scheduled" description="No sessions found for the next 7 days." />
</template>

<script setup>
import EmptyState from "../common/EmptyState.vue";

defineProps({
	// [{ course_name, day_num, month, weekday, is_today, from_time, to_time, venue, instructor, status }]
	items: { type: Array, default: () => [] },
});
</script>
