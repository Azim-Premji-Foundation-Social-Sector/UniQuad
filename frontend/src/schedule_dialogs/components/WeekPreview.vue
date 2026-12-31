<template>
	<!-- The planned sessions on a Mon–Sat grid (Sun when used), one week at a
	     time, with previous / next through the date range. Read-only. -->
	<div class="flex flex-col gap-3">
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div class="flex items-center gap-1.5">
				<Button icon="lucide-chevron-left" size="sm" variant="outline" label="Previous week" :disabled="index === 0" @click="index--" />
				<Button
					icon="lucide-chevron-right"
					size="sm"
					variant="outline"
					label="Next week"
					:disabled="index >= weeks.length - 1"
					@click="index++"
				/>
				<span class="ml-1.5 text-sm-medium text-ink-gray-9" aria-live="polite">{{ weekLabel }}</span>
				<span class="text-p-sm text-ink-gray-5">Week {{ index + 1 }} of {{ weeks.length }}</span>
			</div>
			<div class="flex flex-wrap items-center gap-3 text-p-sm text-ink-gray-6">
				<span v-for="(meta, key) in STATUS" :key="key" class="flex items-center gap-1.5">
					<span class="size-2.5 rounded-1 border" :class="meta.swatch" aria-hidden="true" />{{ meta.label }}
				</span>
			</div>
		</div>

		<div class="overflow-x-auto rounded-5 border border-outline-gray-2">
			<div class="grid min-w-[40rem]" :style="{ gridTemplateColumns: `3.5rem repeat(${visibleDays.length}, minmax(0, 1fr))` }">
				<div class="border-b border-outline-gray-2" />
				<div
					v-for="date in dates"
					:key="date"
					class="flex items-baseline justify-center gap-1 border-b border-l border-outline-gray-2 py-2 text-sm"
					:class="inRange(date) ? 'text-ink-gray-8' : 'text-ink-gray-4'"
				>
					<span>{{ dayjs(date).format("ddd") }}</span>
					<span class="font-semibold tabular-nums">{{ dayjs(date).format("D") }}</span>
				</div>

				<div class="relative" :style="{ height: `${bodyHeight}px` }">
					<div
						v-for="h in hourList"
						:key="h"
						class="absolute right-2 -translate-y-1/2 text-p-2xs tabular-nums text-ink-gray-5"
						:style="{ top: `${(h - hours[0]) * HOUR_PX}px` }"
					>
						<template v-if="h !== hours[0]">{{ hourLabel(h) }}</template>
					</div>
				</div>
				<div
					v-for="date in dates"
					:key="`col-${date}`"
					class="relative border-l border-outline-gray-2"
					:class="inRange(date) ? '' : 'bg-surface-gray-1'"
					:style="{ height: `${bodyHeight}px`, backgroundImage: gridLines, backgroundSize: `100% ${HOUR_PX}px` }"
				>
					<div
						v-for="(s, i) in byDate[date] || []"
						:key="i"
						class="absolute inset-x-1 overflow-hidden rounded-2 border-l-2 px-1.5 py-1 text-p-2xs"
						:class="STATUS[s.status]?.event"
						:style="eventStyle(s)"
						:title="[`${time12(s.from_time)} – ${time12(s.to_time)}`, s.course, s.venue, s.reason].filter(Boolean).join(' · ')"
					>
						<div class="truncate font-medium tabular-nums">{{ time12(s.from_time) }} – {{ time12(s.to_time) }}</div>
						<div class="truncate">{{ s.venue || "No venue" }}</div>
						<div v-if="s.status !== 'ok'" class="truncate opacity-80">{{ s.reason || STATUS[s.status].label }}</div>
					</div>
				</div>
			</div>
			<div v-if="!weekHasSessions" class="border-t border-outline-gray-2 py-2 text-center text-p-sm text-ink-gray-5">
				No sessions this week
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, dayjs } from "frappe-ui";
import { minutes, time12 } from "../format.js";

const props = defineProps({
	sessions: { type: Array, required: true }, // planned sessions: { date, weekday, from_time, to_time, status, venue, reason }
	startDate: { type: String, required: true },
	endDate: { type: String, default: "" },
});

const HOUR_PX = 48;
const DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const STATUS = {
	ok: { label: "To create", swatch: "bg-surface-blue-2 border-outline-blue-2", event: "bg-surface-blue-2 border-outline-blue-3 text-ink-blue-7" },
	warning: { label: "Warning", swatch: "bg-surface-amber-2 border-outline-amber-2", event: "bg-surface-amber-2 border-outline-amber-3 text-ink-amber-7" },
	skipped: { label: "Skipped", swatch: "bg-surface-gray-2 border-outline-gray-3", event: "bg-surface-gray-2 border-outline-gray-3 text-ink-gray-5" },
};
const gridLines = "linear-gradient(to bottom, var(--outline-gray-1) 1px, transparent 1px)";

const monday = (d) => dayjs(d).subtract((dayjs(d).day() + 6) % 7, "day");

const weeks = computed(() => {
	const out = [];
	const last = dayjs(props.endDate || props.startDate);
	for (let w = monday(props.startDate); !w.isAfter(last, "day"); w = w.add(1, "week")) out.push(w.format("YYYY-MM-DD"));
	return out.length ? out : [monday(props.startDate).format("YYYY-MM-DD")];
});

// Open on the first week with a session to create, not an empty one
const first = props.sessions.find((s) => s.status !== "skipped") || props.sessions[0];
const index = ref(first ? Math.max(weeks.value.indexOf(monday(first.date).format("YYYY-MM-DD")), 0) : 0);

const visibleDays = computed(() => (props.sessions.some((s) => s.weekday === "Sunday") ? DAY_NAMES : DAY_NAMES.slice(0, 6)));
const dates = computed(() => visibleDays.value.map((_, i) => dayjs(weeks.value[index.value]).add(i, "day").format("YYYY-MM-DD")));

const byDate = computed(() => {
	const out = {};
	for (const s of props.sessions) (out[s.date] ||= []).push(s);
	return out;
});
const weekHasSessions = computed(() => dates.value.some((d) => byDate.value[d]?.length));

const hours = computed(() => {
	if (!props.sessions.length) return [8, 17];
	const from = Math.min(...props.sessions.map((s) => minutes(s.from_time)));
	const to = Math.max(...props.sessions.map((s) => minutes(s.to_time)));
	// One spare hour on each side, so a lone slot isn't pressed to the edges
	return [Math.max(Math.floor(from / 60) - 1, 0), Math.min(Math.ceil(to / 60) + 1, 24)];
});
const hourList = computed(() => Array.from({ length: hours.value[1] - hours.value[0] }, (_, i) => hours.value[0] + i));
const bodyHeight = computed(() => (hours.value[1] - hours.value[0]) * HOUR_PX);

const weekLabel = computed(() => {
	const a = dayjs(dates.value[0]);
	const b = dayjs(dates.value[dates.value.length - 1]);
	return a.isSame(b, "month") ? `${a.format("D")} – ${b.format("D MMM YYYY")}` : `${a.format("D MMM")} – ${b.format("D MMM YYYY")}`;
});

const inRange = (date) => (!props.startDate || date >= props.startDate) && (!props.endDate || date <= props.endDate);
const hourLabel = (h) => dayjs().hour(h).minute(0).format("h A");

function eventStyle(s) {
	const start = minutes(s.from_time) - hours.value[0] * 60;
	const length = minutes(s.to_time) - minutes(s.from_time);
	return {
		top: `${(start / 60) * HOUR_PX + 1}px`,
		height: `${Math.max((length / 60) * HOUR_PX - 2, 22)}px`,
	};
}
</script>
