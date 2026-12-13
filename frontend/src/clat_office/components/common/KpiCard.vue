<template>
	<!-- Pathways-style number card; a link when it opens the records behind the number -->
	<component
		:is="to ? RouterLink : 'div'"
		:to="to || undefined"
		class="group flex items-start justify-between gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm transition"
		:class="to ? 'hover:-translate-y-0.5 hover:border-clat-accent/30 hover:shadow-md' : ''"
	>
		<div class="min-w-0">
			<div class="text-2xl font-bold tabular-nums" :class="empty ? 'text-ink-gray-4' : 'text-ink-gray-9'">
				<template v-if="value === null || value === undefined">—</template>
				<template v-else>{{ value }}</template>
			</div>
			<div class="mt-1 text-xs text-ink-gray-5" :class="to ? 'group-hover:text-clat-accent' : ''">{{ label }}</div>
			<div v-if="hint" class="mt-0.5 truncate text-xs text-ink-gray-4" :title="hint">{{ hint }}</div>
		</div>
		<div
			v-if="icon"
			class="flex size-9 shrink-0 items-center justify-center rounded-full transition-colors"
			:class="empty ? 'bg-surface-gray-2 text-ink-gray-4' : 'bg-clat-accent-soft text-clat-accent group-hover:bg-clat-accent group-hover:text-clat-on-accent'"
		>
			<span :class="[icon, 'size-4']" aria-hidden="true" />
		</div>
	</component>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";

const props = defineProps({
	label: { type: String, required: true },
	value: { type: [String, Number], default: null },
	hint: { type: String, default: "" },
	icon: { type: String, default: "" }, // lucide-* class
	to: { type: Object, default: null }, // route that lists the records behind the number
});
const empty = computed(() => props.value === 0 || props.value === "0" || props.value === null || props.value === undefined);
</script>
