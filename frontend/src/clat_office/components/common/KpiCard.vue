<template>
	<!-- Number card: label, value, one line of context; a link when it opens the records behind the number -->
	<component
		:is="to ? RouterLink : 'div'"
		:to="to || undefined"
		:aria-label="to ? `${label}: ${valueTitle || display}${hint ? `, ${hint}` : ''}. Show them` : undefined"
		class="group flex min-w-0 flex-col gap-2 rounded-xl border p-4 shadow-sm transition"
		:class="[
			attention ? 'border-outline-amber-2 bg-surface-amber-1' : 'border-outline-gray-2 bg-surface-base',
			to ? 'hover:-translate-y-0.5 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-clat-accent/50' : '',
			to && !attention ? 'hover:border-clat-accent/30' : '',
		]"
	>
		<div class="flex items-center justify-between gap-2">
			<div class="truncate text-sm font-medium" :class="attention ? 'text-ink-amber-8' : 'text-ink-gray-7'">{{ label }}</div>
			<div
				v-if="icon"
				class="flex size-8 shrink-0 items-center justify-center rounded-lg transition-colors"
				:class="
					attention
						? 'bg-surface-amber-2 text-ink-amber-7'
						: empty
							? 'bg-surface-gray-2 text-ink-gray-5'
							: 'bg-clat-accent-soft text-clat-accent group-hover:bg-clat-accent group-hover:text-clat-on-accent'
				"
			>
				<span :class="[icon, 'size-4']" aria-hidden="true" />
			</div>
		</div>
		<div class="truncate text-[1.75rem] font-bold leading-none tabular-nums sm:text-[2rem]" :class="empty ? 'text-ink-gray-6' : 'text-ink-gray-9'" :title="valueTitle || undefined">{{ display }}</div>
		<div v-if="progress !== null" class="h-1.5 overflow-hidden rounded-full bg-surface-gray-2" role="progressbar" :aria-valuenow="Math.round(progress)" aria-valuemin="0" aria-valuemax="100" :aria-label="`${label}: ${Math.round(progress)}%`">
			<div class="h-full rounded-full bg-surface-green-7" :style="{ width: `${Math.min(100, Math.max(0, progress))}%` }" />
		</div>
		<div v-if="hint || to" class="mt-auto flex items-center gap-1 pt-1 text-xs" :class="attention ? 'text-ink-amber-8' : 'text-ink-gray-7'">
			<span v-if="attention" class="lucide-circle-alert size-3.5 shrink-0" aria-hidden="true" />
			<span class="min-w-0 line-clamp-2" :title="hint">{{ hint }}</span>
			<span v-if="to" class="lucide-arrow-right ml-auto size-3.5 shrink-0 text-ink-gray-4 transition group-hover:translate-x-0.5 group-hover:text-clat-accent" aria-hidden="true" />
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
	attention: { type: Boolean, default: false }, // amber: work is waiting (use on 1-2 cards at most)
	valueTitle: { type: String, default: "" }, // tooltip, e.g. the full amount behind ₹ 1.07 Cr
	progress: { type: Number, default: null }, // 0-100: a thin bar under the value (e.g. share paid)
});
// 0, "0", "₹ 0", "0%" and no value all read as empty (greyed)
const empty = computed(() => props.value === null || props.value === undefined || /^[^\d]*0(\.0+)?[^\d]*$/.test(String(props.value).trim()));
const display = computed(() => (props.value === null || props.value === undefined ? "—" : props.value));
</script>
