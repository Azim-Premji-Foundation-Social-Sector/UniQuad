<template>
	<ul v-if="items.length" class="max-h-[424px] overflow-y-auto overscroll-contain" tabindex="0" aria-label="Recent entry and exit swipes">
		<li v-for="(lg, i) in items" :key="i" class="flex items-center gap-3.5 border-b border-pp-border px-4 py-3 last:border-b-0 sm:px-5">
			<span class="flex size-9 shrink-0 items-center justify-center rounded-5 bg-surface-gray-2 text-ink-gray-6" aria-hidden="true">
				<span class="lucide-contact-round size-[18px]" />
			</span>
			<div class="min-w-0 flex-1">
				<div class="text-base-semibold text-ink-gray-9">{{ lg.clock }}</div>
				<div class="mt-0.5 flex flex-wrap items-center gap-x-2.5 text-sm text-ink-gray-6">
					<span>{{ lg.date }}</span>
					<span v-if="lg.place" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ lg.place }}</span>
				</div>
			</div>
			<span v-if="lg.source" class="shrink-0 rounded-full border border-pp-border px-2 py-0.5 text-xs font-semibold text-ink-gray-6">{{ lg.source }}</span>
		</li>
	</ul>
	<EmptyState v-else compact icon="lucide-contact-round" title="No swipe records" description="Entry and exit gate swipes will appear here once recorded." />
</template>

<script setup>
import EmptyState from "../common/EmptyState.vue";

defineProps({
	// [{ clock, date, place, source }]
	items: { type: Array, default: () => [] },
});
</script>
