<template>
	<!-- Today's Sessions and the next 7 days (Faculty Portal Settings > Today's Schedule Panel) -->
	<div class="grid fp-gap lg:grid-cols-2">
		<SectionCard title="Today's Sessions" icon="lucide-calendar-check">
			<template #actions>
				<span class="rounded-full border border-fp-border bg-surface-gray-1 px-2.5 py-0.5 text-xs-semibold text-ink-gray-6">{{ todayLabel }}</span>
			</template>
			<ul v-if="today.length" class="max-h-80 divide-y divide-[var(--fp-border)] overflow-y-auto pr-1">
				<SessionRow v-for="s in today" :key="s.name" :s="s" />
			</ul>
			<EmptyState v-else compact icon="lucide-calendar-off" title="No sessions today" description="Your schedule is clear. Enjoy your day!" />
		</SectionCard>
		<SectionCard title="Upcoming Sessions" icon="lucide-calendar-days">
			<template #actions>
				<span class="rounded-full border border-fp-border bg-surface-gray-1 px-2.5 py-0.5 text-xs-semibold text-ink-gray-6">Next 7 days</span>
			</template>
			<ul v-if="upcoming.length" class="max-h-80 divide-y divide-[var(--fp-border)] overflow-y-auto pr-1">
				<SessionRow v-for="s in upcoming" :key="s.name" :s="s" show-date />
			</ul>
			<EmptyState v-else compact icon="lucide-calendar" title="No upcoming sessions" description="Nothing scheduled in the next 7 days." />
		</SectionCard>
	</div>
</template>

<script setup>
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import SessionRow from "./SessionRow.vue";

defineProps({
	today: { type: Array, default: () => [] },
	upcoming: { type: Array, default: () => [] },
	todayLabel: { type: String, default: "" },
});
</script>
