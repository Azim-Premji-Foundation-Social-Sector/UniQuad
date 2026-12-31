<template>
	<!-- One calendar item (month chip or time-grid block); details on hover (mouse) or tap (dialog) -->
	<Tooltip :hover-delay="300" side="top" :disabled="noTooltip">
		<button
			type="button"
			class="flex w-full min-w-0 overflow-hidden rounded-2 text-left text-[11px] leading-tight transition-[filter] active:brightness-95"
			:class="block ? (wide ? 'h-full items-start gap-3 px-2 py-1' : 'h-full flex-col items-start px-1.5 py-1') : 'items-center gap-1 px-1.5 py-0.5'"
			:style="chipStyle"
			:aria-label="`${item.title}, ${timeLabel(item)}${item.venue ? ', ' + item.venue : ''}`"
			@click.stop="$emit('select', item)"
		>
			<span v-if="block" class="shrink-0 text-[10px] font-medium tabular-nums" :style="{ color: itemColor(item) }">{{ timeLabel(item) }}</span>
			<span v-else-if="!item.all_day && item.start_time" class="shrink-0 tabular-nums text-ink-gray-6 max-xl:hidden">{{ fmt(item.start_time) }}</span>
			<span class="min-w-0" :class="block && wide ? 'flex flex-col' : 'contents'">
				<!-- shrink-0: in a short block the lines must not be squeezed into each other; the
				     button clips what does not fit (details stay in the tooltip / dialog) -->
				<span class="w-full shrink-0 truncate font-semibold">{{ item.title }}</span>
				<span v-if="block && item.venue && !(short && !wide)" class="flex w-full min-w-0 shrink-0 items-center gap-1 truncate text-ink-gray-6">
					<span class="lucide-map-pin size-3 shrink-0" aria-hidden="true" />{{ item.venue }}
				</span>
			</span>
		</button>
		<template #content>
			<div class="max-w-xs space-y-1.5 p-1 text-xs">
				<div class="flex items-start justify-between gap-2">
					<span class="text-sm-semibold">{{ item.title }}</span>
					<span v-if="item.is_holiday" class="rounded-full bg-white/20 px-1.5 py-0.5 text-[10px] font-bold">Holiday</span>
				</div>
				<p class="opacity-80">{{ item.subtitle || layerOf(item).item }}</p>
				<p class="flex items-center gap-1"><span class="lucide-calendar size-3" aria-hidden="true" />{{ dateLabel(item) }}</p>
				<p class="flex items-center gap-1"><span class="lucide-clock size-3" aria-hidden="true" />{{ timeLabel(item) }}</p>
				<p v-if="item.venue" class="flex items-center gap-1"><span class="lucide-map-pin size-3" aria-hidden="true" />{{ item.venue }}</p>
				<p v-if="item.faculty" class="flex items-center gap-1"><span class="lucide-user size-3" aria-hidden="true" />{{ item.faculty }}</p>
				<p v-if="item.description" class="line-clamp-4 whitespace-pre-line opacity-80">{{ item.description }}</p>
			</div>
		</template>
	</Tooltip>
</template>

<script setup>
import { computed } from "vue";
import { Tooltip } from "frappe-ui";
import { dateLabel, fmt, itemColor, layerOf, timeLabel } from "./calendarStyle";

const props = defineProps({
	// calendar item (get_student_calendar)
	item: { type: Object, required: true },
	// a block in the week/day grid
	block: { type: Boolean, default: false },
	// Day view: time beside the title instead of above it
	wide: { type: Boolean, default: false },
	// block too short for time, title and venue stacked (under ~1 h): the venue is left out
	short: { type: Boolean, default: false },
});
defineEmits(["select"]);

// Touch screens have no hover: a tap opens the details dialog instead
const noTooltip = window.matchMedia("(hover: none)").matches;
const chipStyle = computed(() => ({
	background: `color-mix(in srgb, ${itemColor(props.item)} 13%, var(--sp-card))`,
	borderLeft: `3px solid ${itemColor(props.item)}`,
	color: "var(--ink-gray-9)",
}));
</script>
