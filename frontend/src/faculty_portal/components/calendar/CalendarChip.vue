<template>
	<!-- One calendar item (month chip or time-grid block) with its details on hover -->
	<Tooltip :hover-delay="300" side="top" :disabled="noTooltip">
		<button
			type="button"
			class="flex w-full min-w-0 items-center gap-1 overflow-hidden rounded-2 text-left text-[11px] leading-tight transition-[filter] hover:brightness-95"
			:class="block ? 'h-full flex-col items-start px-1.5 py-1' : 'px-1.5 py-0.5'"
			:style="chipStyle"
			:aria-label="`${item.title}, ${timeLabel(item)}${item.status ? ', ' + item.status : ''}`"
			@click.stop="$emit('select', item)"
		>
			<span class="flex min-w-0 items-center gap-1">
				<span v-if="statusColor(item)" class="size-2 shrink-0 rounded-full" :style="{ background: statusColor(item) }" aria-hidden="true" />
				<span v-if="item.kind === 'oh'" class="shrink-0 rounded-1 bg-black/10 px-0.5 text-[9px] font-bold" :class="block ? '' : 'max-xl:hidden'">Office Hours</span>
				<span v-if="!item.all_day && item.start_time && !block" class="shrink-0 tabular-nums max-xl:hidden">{{ fmt(item.start_time) }}</span>
				<span class="truncate font-semibold" :class="item.status === 'Cancelled' ? 'line-through opacity-70' : ''">{{ item.title }}</span>
			</span>
			<span v-if="block" class="truncate opacity-80">{{ timeLabel(item) }}<template v-if="item.venue"> · {{ item.venue }}</template></span>
		</button>
		<template #content>
			<div class="max-w-xs space-y-1.5 p-1 text-xs">
				<div class="flex items-start justify-between gap-2">
					<span class="text-sm-semibold">{{ item.title }}</span>
					<span v-if="item.is_holiday" class="rounded-full bg-white/20 px-1.5 py-0.5 text-[10px] font-bold">Holiday</span>
					<span v-else-if="item.status" class="rounded-full bg-white/20 px-1.5 py-0.5 text-[10px] font-bold">{{ item.status }}</span>
				</div>
				<p v-if="item.subtitle" class="opacity-80">{{ item.subtitle }}</p>
				<p class="flex items-center gap-1"><span class="lucide-clock size-3" aria-hidden="true" />{{ dateLabel }} · {{ timeLabel(item) }}</p>
				<p v-if="item.venue" class="flex items-center gap-1"><span class="lucide-map-pin size-3" aria-hidden="true" />{{ item.venue }}</p>
				<p v-if="item.description" class="line-clamp-4 opacity-80">{{ item.description }}</p>
				<p class="flex items-center gap-1 opacity-70"><span class="lucide-mouse-pointer-click size-3" aria-hidden="true" />{{ hint(item) }}</p>
			</div>
		</template>
	</Tooltip>
</template>

<script setup>
import { computed } from "vue";
import { Tooltip } from "frappe-ui";
import { fmt, hint, itemColor, statusColor, timeLabel } from "./calendarStyle";

const props = defineProps({
	// calendar item (get_faculty_calendar)
	item: { type: Object, required: true },
	// a block in the week/day grid (title + time on two lines)
	block: { type: Boolean, default: false },
});
defineEmits(["select"]);

// Touch screens have no hover: the Day view's details dialog shows the same information
const noTooltip = window.matchMedia("(hover: none)").matches;
const chipStyle = computed(() => ({
	background: `color-mix(in srgb, ${itemColor(props.item)} 14%, var(--fp-card))`,
	borderLeft: `3px solid ${itemColor(props.item)}`,
	color: "var(--ink-gray-9)",
}));
const dateLabel = computed(() => {
	const [y, m, d] = props.item.start_date.split("-").map(Number);
	return new Date(y, m - 1, d).toLocaleDateString(undefined, { day: "numeric", month: "short" });
});
</script>
