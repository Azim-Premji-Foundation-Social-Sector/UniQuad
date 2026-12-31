<template>
	<!-- Week / Day: a 24-hour grid with an all-day row, overlapping items side by side, a "now"
	     line, and the first item (or 8 AM) scrolled into view. A week column header opens its day. -->
	<div class="overflow-hidden rounded-5 border border-sp-border" :class="fill ? 'xl:flex xl:min-h-0 xl:flex-1 xl:flex-col' : ''">
		<div class="grid border-b border-sp-border bg-surface-gray-1" :style="cols">
			<div />
			<button
				v-for="d in days"
				:key="d.iso"
				type="button"
				class="min-h-10 border-l border-sp-border px-0.5 py-1.5 text-center text-xs disabled:cursor-default"
				:class="d.holiday ? 'bg-sp-danger-soft' : ''"
				:disabled="days.length === 1"
				:aria-label="days.length === 1 ? undefined : `Open ${d.long}`"
				@click="cal.openDay(d.iso)"
			>
				<span class="block font-bold uppercase tracking-wide text-ink-gray-5">{{ d.wd }}</span>
				<span
					class="mx-auto mt-0.5 flex size-7 items-center justify-center rounded-full text-base-semibold"
					:class="d.iso === cal.today.value ? 'bg-sp-accent text-sp-on-accent' : 'text-ink-gray-9'"
					>{{ d.n }}</span
				>
			</button>
		</div>
		<!-- All-day row -->
		<div v-if="hasAllDay" class="grid border-b border-sp-border" :style="cols">
			<div class="px-1 py-1.5 text-right text-[10px] text-ink-gray-5">all-day</div>
			<div v-for="d in days" :key="d.iso" class="min-w-0 space-y-0.5 border-l border-sp-border p-0.5" :class="d.holiday ? 'bg-sp-danger-soft' : ''">
				<CalendarChip v-for="it in d.allDay" :key="it.id" :item="it" @select="(i) => $emit('select', i)" />
			</div>
		</div>
		<p v-if="days.length === 1 && !days[0].blocks.length && !days[0].allDay.length" class="border-b border-sp-border p-4 text-center text-sm text-ink-gray-5">
			Nothing scheduled for this day.
		</p>
		<div ref="scroller" class="relative overflow-y-auto overscroll-contain" :class="tall ? 'h-[34rem] max-sm:h-[28rem]' : fill ? 'h-[26rem] xl:h-auto xl:min-h-[12rem] xl:flex-1' : 'h-[26rem]'">
			<div class="grid" :style="{ ...cols, height: `${24 * HOUR}px` }">
				<div class="relative">
					<span v-for="h in 23" :key="h" class="absolute right-1 -translate-y-1/2 text-[10px] text-ink-gray-5" :style="{ top: `${h * HOUR}px` }">{{ hourLabel(h) }}</span>
				</div>
				<div v-for="d in days" :key="d.iso" class="relative min-w-0 border-l border-sp-border" :class="d.holiday ? 'bg-sp-danger-soft' : ''">
					<div v-for="h in 24" :key="h" class="absolute inset-x-0 border-t border-sp-border opacity-60" :style="{ top: `${(h - 1) * HOUR}px` }" />
					<div
						v-for="b in d.blocks"
						:key="b.item.id"
						class="absolute p-px"
						:style="{ top: `${b.top}px`, height: `${b.height}px`, left: `${(b.col / b.cols) * 100}%`, width: `${100 / b.cols}%` }"
					>
						<CalendarChip :item="b.item" block :wide="days.length === 1 && b.cols === 1" :short="b.height < 50" @select="(i) => $emit('select', i)" />
					</div>
					<div v-if="d.iso === cal.today.value" class="pointer-events-none absolute inset-x-0 z-[1] h-0.5 bg-sp-danger" :style="{ top: `${nowTop}px` }" aria-hidden="true" />
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import CalendarChip from "./CalendarChip.vue";
import { addDays, isAllDay, iso } from "../../composables/useStudentCalendar";

const props = defineProps({
	// the useStudentCalendar() state
	cal: { type: Object, required: true },
	// taller body (Timetable page)
	tall: { type: Boolean, default: false },
	// wide screens: the hour grid takes the card's remaining height (Dashboard)
	fill: { type: Boolean, default: false },
});
defineEmits(["select"]);

const HOUR = 46;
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
			const end = item.end_time ? minutes(item.end_time) : 0;
			const e = end > s ? end : s + 30;
			return { item, s, e, top: (s / 60) * HOUR, height: Math.max(20, ((e - s) / 60) * HOUR - 2), col: 0, cols: 1 };
		})
		.sort((a, b) => a.s - b.s || b.e - a.e);
	let group = [];
	let groupEnd = -1;
	const flush = () => {
		const n = Math.max(1, ...group.map((b) => b.col + 1));
		group.forEach((b) => (b.cols = n));
		group = [];
	};
	for (const b of blocks) {
		if (group.length && b.s >= groupEnd) flush();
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
			long: d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }),
			n: d.getDate(),
			holiday: props.cal.isHoliday(key),
			allDay: items.filter(isAllDay),
			blocks: pack(items.filter((i) => !isAllDay(i))),
		});
	}
	return out;
});
const hasAllDay = computed(() => days.value.some((d) => d.allDay.length));
const cols = computed(() => ({ gridTemplateColumns: `2.75rem repeat(${days.value.length}, minmax(0, 1fr))` }));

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
		if (scroller.value) scroller.value.scrollTop = Math.max(0, first - 8);
	},
	{ immediate: true },
);
</script>
