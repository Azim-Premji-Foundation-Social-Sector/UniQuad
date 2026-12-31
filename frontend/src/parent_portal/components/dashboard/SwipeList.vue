<template>
	<ul
		v-if="items.length"
		:aria-label="full ? 'Entry and exit swipes' : 'Recent entry and exit swipes'"
	>
		<li v-for="lg in items" :key="lg.id || lg.iso" class="flex items-center gap-3.5 border-b border-pp-border px-4 py-3 last:border-b-0 sm:px-5">
			<span class="flex size-9 shrink-0 items-center justify-center rounded-5 bg-surface-gray-2 text-ink-gray-6" aria-hidden="true">
				<span class="lucide-contact-round size-[18px]" />
			</span>
			<div class="min-w-0 flex-1">
				<div class="text-base-semibold text-ink-gray-9">{{ lg.clock }}</div>
				<div class="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-sm text-ink-gray-6">
					<span>{{ lg.day ? `${lg.day}, ` : "" }}{{ lg.date }}</span>
					<span v-if="lg.place" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ lg.place }}</span>
					<span v-if="full && lg.location" class="inline-flex items-center gap-1"><span class="lucide-building-2 size-3.5" aria-hidden="true" />{{ lg.location }}</span>
					<span v-if="full && lg.device" class="inline-flex items-center gap-1"><span class="lucide-scan-line size-3.5" aria-hidden="true" />Device {{ lg.device }}</span>
					<span v-if="lg.course" class="inline-flex items-center gap-1"><span class="lucide-book-open size-3.5" aria-hidden="true" />{{ lg.course }}</span>
				</div>
			</div>
			<span v-if="lg.source" class="shrink-0 rounded-full border border-pp-border px-2 py-0.5 text-xs font-semibold text-ink-gray-6">{{ lg.source }}</span>
		</li>
	</ul>
	<EmptyState v-else compact icon="lucide-contact-round" title="No swipe records" :description="full ? 'No entry or exit swipes in this period.' : 'Entry and exit gate swipes will appear here once recorded.'" />
</template>

<script setup>
import EmptyState from "../common/EmptyState.vue";

defineProps({
	// [{ id, clock, date, day, place, location, device, source, course }]
	items: { type: Array, default: () => [] },
	// the Entry / exit page: no height cap, every detail
	full: { type: Boolean, default: false },
});
</script>
