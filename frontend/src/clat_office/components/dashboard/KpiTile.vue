<template>
	<!-- One figure of the KPI strip: label, value, one line of context; the whole tile opens the list -->
	<RouterLink
		:to="to"
		:aria-label="`${label}: ${valueTitle || value}${hint ? `, ${hint}` : ''}. Show them`"
		:class="attention ? 'border-outline-amber-2 bg-surface-amber-1 hover:bg-surface-amber-2' : 'border-outline-gray-2 bg-surface-base hover:border-outline-gray-3 hover:shadow'"
		class="group relative flex min-h-36 min-w-0 flex-col overflow-hidden rounded-xl border px-4 py-4 shadow-sm transition sm:px-6 sm:py-5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-clat-accent/50 sm:px-5"
	>
		<span v-if="attention" class="absolute inset-y-0 left-0 w-[3px] bg-surface-amber-7" aria-hidden="true" />
		<span class="flex items-center gap-2 text-sm font-medium" :class="attention ? 'text-ink-amber-9' : 'text-ink-gray-7'">
						<span class="truncate">{{ label }}</span>
			<span class="lucide-arrow-up-right ml-auto size-4 shrink-0 text-clat-accent opacity-0 transition group-hover:opacity-100 group-focus-visible:opacity-100" aria-hidden="true" />
		</span>
		<span class="mt-3 truncate text-[1.75rem] font-semibold leading-9 tabular-nums" :class="muted ? 'text-ink-gray-6' : 'text-ink-gray-9'" :title="valueTitle || undefined">{{ value }}</span>
		<span v-if="progress !== null" class="mt-3 h-1.5 overflow-hidden rounded-full bg-surface-gray-2" role="progressbar" :aria-valuenow="Math.round(progress)" aria-valuemin="0" aria-valuemax="100" :aria-label="`${label}: ${Math.round(progress)}%`">
			<span class="block h-full rounded-full bg-surface-green-7" :style="{ width: `${Math.min(100, Math.max(0, progress))}%` }" />
		</span>
		<span class="mt-auto line-clamp-2 pt-2 text-[0.8125rem]" :class="attention ? 'font-medium text-ink-amber-9' : 'text-ink-gray-7'">{{ hint }}</span>
	</RouterLink>
</template>

<script setup>
import { RouterLink } from "vue-router";

defineProps({
	label: { type: String, required: true },
	value: { type: [String, Number], required: true },
	hint: { type: String, default: "" },
	to: { type: [String, Object], required: true }, // route of the matching Candidates list
	attention: { type: Boolean, default: false }, // amber tint, left rule and hint: staff must act
	muted: { type: Boolean, default: false }, // nothing to show (0, ₹ 0)
	valueTitle: { type: String, default: "" }, // full figure behind a short one (₹ 18.9 L)
	progress: { type: Number, default: null }, // 0-100 bar under the value
});
</script>
