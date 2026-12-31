<template>
	<!-- Four key figures for the selected term; each opens its session list (drill-down). -->
	<div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
		<button
			v-for="t in tiles"
			:key="t.key"
			type="button"
			class="fp-stat-card fp-card group flex min-w-0 flex-col items-start gap-2.5 p-3.5 text-left sm:flex-row sm:gap-3 sm:p-4 transition-shadow hover:border-fp-accent-mid hover:shadow-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-fp-accent"
			:aria-label="`${t.label}: ${t.value}. Show the sessions`"
			@click="$emit('drill', t.key)"
		>
			<span class="flex size-9 shrink-0 items-center justify-center rounded-5 bg-fp-accent text-fp-on-accent sm:size-11">
				<span :class="[t.icon, 'size-5']" aria-hidden="true" />
			</span>
			<span class="min-w-0 flex-1">
				<span class="block text-2xl-bold leading-tight text-ink-gray-9 tabular-nums">{{ t.value }}</span>
				<span class="mt-0.5 block text-sm leading-snug text-ink-gray-6">{{ t.label }}</span>
				<span class="mt-1 flex items-center gap-1 text-xs text-ink-gray-5 group-hover:text-fp-accent">
					<span class="lucide-external-link size-3" aria-hidden="true" />More
				</span>
			</span>
		</button>
	</div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
	// { completed, marked, pending, upcoming, total }
	stats: { type: Object, required: true },
});
defineEmits(["drill"]);

const tiles = computed(() => [
	{ key: "completed", label: "Completed Sessions", icon: "lucide-calendar-check", value: `${props.stats.completed} / ${props.stats.total}` },
	{ key: "marked", label: "Marked", icon: "lucide-circle-check-big", value: props.stats.marked },
	{ key: "pending", label: "Pending", icon: "lucide-clipboard-clock", value: props.stats.pending },
	{ key: "upcoming", label: "Upcoming", icon: "lucide-calendar-clock", value: props.stats.upcoming },
]);
</script>
