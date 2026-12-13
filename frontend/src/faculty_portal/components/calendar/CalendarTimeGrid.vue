<template>
	<!-- Week / Day: a 24-hour grid (48px an hour) with an all-day row, overlapping items side by
	     side, a "now" line, and the first item (or 8 AM) scrolled into view. -->
	<div class="overflow-hidden rounded-5 border border-fp-border">
		<div class="grid border-b border-fp-border bg-surface-gray-1" :style="cols">
			<div />
			<button
				v-for="d in days"
				:key="d.iso"
				type="button"
				class="border-l border-fp-border px-1 py-2 text-center text-xs"
				:class="d.iso === cal.today.value ? 'text-fp-success' : 'text-ink-gray-6'"
				:disabled="days.length === 1"
				@click="cal.openDay(d.iso)"
			>
				<span class="block font-bold uppercase tracking-wide">{{ d.wd }}</span>
				<span class="block text-base-semibold" :class="d.iso === cal.today.value ? '' : 'text-ink-gray-9'">{{ d.n }}</span>
			</button>
		</div>
		<!-- All-day row -->
		<div v-if="hasAllDay" class="grid border-b border-fp-border" :style="cols">
			<div class="px-1 py-1.5 text-right text-[10px] text-ink-gray-5">All day</div>
			<div v-for="d in days" :key="d.iso" class="space-y-0.5 border-l border-fp-border p-1" :class="cal.isHoliday(d.iso) ? 'bg-[color-mix(in_srgb,#ec4899_8%,transparent)]' : ''">
				<CalendarChip v-for="it in d.allDay" :key="it.id" :item="it" @select="(i) => $emit('select', i, d.iso)" />
			</div>
		</div>
		<div ref="scroller" class="relative max-h-[32rem] overflow-y-auto">
			<div class="grid" :style="{ ...cols, height: `${24 * HOUR}px` }">
				<div class="relative">
					<span v-for="h in 24" :key="h" class="absolute right-1 -translate-y-1/2 text-[10px] text-ink-gray-5" :style="{ top: `${(h - 1) * HOUR}px` }">{{ h > 1 ? hourLabel(h - 1) : "" }}</span>
				</div>
				<div v-for="d in days" :key="d.iso" class="relative border-l border-fp-border" :class="cal.isHoliday(d.iso) ? 'bg-[color-mix(in_srgb,#ec4899_5%,transparent)]' : ''">
					<div v-for="h in 24" :key="h" class="absolute inset-x-0 border-t border-fp-border opacity-60" :style="{ top: `${(h - 1) * HOUR}px` }" />
					<div
						v-for="b in d.blocks"
						:key="b.item.id"
						class="absolute p-px"
						:style="{ top: `${b.top}px`, height: `${b.height}px`, left: `${(b.col / b.cols) * 100}%`, width: `${100 / b.cols}%` }"
					>
						<CalendarChip :item="b.item" block @select="(i) => $emit('select', i, d.iso)" />
					</div>
					<div v-if="d.iso === cal.today.value" class="pointer-events-none absolute inset-x-0 z-[1] h-0.5 bg-fp-danger" :style="{ top: `${nowTop}px` }" aria-hidden="true">
						<span class="absolute -left-1 -top-1 size-2.5 rounded-full bg-fp-danger" />
					</div>
				</div>
			</div>
		</div>
		<p v-if="days.length === 1 && !days[0].blocks.length && !days[0].allDay.length" class="border-t border-fp-border p-4 text-center text-sm text-ink-gray-5">
			Nothing scheduled for this day.
		</p>
	</div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import CalendarChip from "./CalendarChip.vue";
import { addDays, iso } from "../../composables/useCalendar";

const props = defineProps({
	// the useCalendar() state
	cal: { type: Object, required: true },
});
defineEmits(["select"]);

const HOUR = 48;
const scroller = ref(null);

function minutes(hhmm) {
	const [h, m] = String(hhmm || "0:0").split(":").map(Number);
	return (h || 0) * 60 + (m || 0);
}
function hourLabel(h) {
	return `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}`;
}

/** Greedy column packing: items that overlap in time sit side by side. */
function pack(items) {
	const blocks = items
		.map((item) => {
			const s = minutes(item.start_time);
			const e = Math.max(s + 30, item.end_time ? minutes(item.end_time) : s + 60);
			return { item, s, e, top: (s / 60) * HOUR, height: Math.max(22, ((e - s) / 60) * HOUR - 2), col: 0, cols: 1 };
		})
		.sort((a, b) => a.s - b.s || b.e - a.e);
	let group = [];
	let groupEnd = -1;
	const flush = () => {
		const cols = Math.max(1, ...group.map((b) => b.col + 1));
		group.forEach((b) => (b.cols = cols));
		group = [];
	};
	for (const b of blocks) {
		if (b.s >= groupEnd && group.length) flush();
		const used = new Set(group.filter((g) => g.e > b.s).map((g) => g.col));
		let col = 0;
		while (used.has(col)) col++;
		b.col = col;
		group.push(b);
		groupEnd = Math.max(groupEnd, b.e);
	}
	if (group.length) flush();
	return blocks;
}

const days = computed(() => {
	const { start, end } = props.cal.range.value;
	const out = [];
	for (let d = new Date(start); d <= end; d = addDays(d, 1)) {
		const key = iso(d);
		const items = props.cal.itemsOn(key);
		out.push({
			iso: key,
			wd: d.toLocaleDateString(undefined, { weekday: "short" }),
			n: d.getDate(),
			allDay: items.filter((i) => i.all_day || !i.start_time),
			blocks: pack(items.filter((i) => !i.all_day && i.start_time)),
		});
	}
	return out;
});
const hasAllDay = computed(() => days.value.some((d) => d.allDay.length));
const cols = computed(() => ({ gridTemplateColumns: `3rem repeat(${days.value.length}, minmax(0, 1fr))` }));

const now = ref(new Date());
const timer = setInterval(() => (now.value = new Date()), 60000);
onBeforeUnmount(() => clearInterval(timer));
const nowTop = computed(() => ((now.value.getHours() * 60 + now.value.getMinutes()) / 60) * HOUR);

// Scroll to the earliest item of the range, else 8 AM
watch(
	() => days.value.map((d) => d.iso).join() + props.cal.loading.value,
	async () => {
		await nextTick();
		const first = Math.min(...days.value.flatMap((d) => d.blocks.map((b) => b.top)), 8 * HOUR);
		if (scroller.value) scroller.value.scrollTop = Math.max(0, first - HOUR / 2);
	},
	{ immediate: true },
);
</script>
