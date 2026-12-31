<template>
	<!-- Month: 6 weeks, Sunday first; up to 3 items a day, then "+N more"; a day opens the Day view -->
	<div class="overflow-hidden rounded-5 border border-sp-border">
		<div class="grid grid-cols-7 bg-surface-gray-1 text-center text-[11px] font-bold uppercase tracking-wide text-ink-gray-5">
			<div v-for="w in WEEKDAYS" :key="w" class="py-2"><span class="max-sm:hidden">{{ w }}</span><span class="sm:hidden">{{ w[0] }}</span></div>
		</div>
		<div class="grid grid-cols-7">
			<div
				v-for="day in days"
				:key="day.iso"
				role="button"
				tabindex="0"
				class="flex min-h-14 min-w-0 cursor-pointer flex-col gap-0.5 border-t border-sp-border p-1 outline-none focus-visible:ring-2 focus-visible:ring-[var(--sp-accent)] sm:min-h-24 [&:not(:nth-child(7n+1))]:border-l"
				:class="[day.inMonth ? '' : 'opacity-40', day.holiday ? 'bg-sp-danger-soft' : '']"
				:aria-label="day.aria"
				@click="cal.openDay(day.iso)"
				@keydown.enter.prevent="cal.openDay(day.iso)"
			>
				<span
					class="mb-0.5 flex size-6 items-center justify-center self-end rounded-full text-xs-semibold tabular-nums"
					:class="day.iso === cal.today.value ? 'bg-sp-accent text-sp-on-accent' : 'text-ink-gray-7'"
					>{{ day.n }}</span
				>
				<!-- Phones: coloured dots; wider screens: chips -->
				<div class="flex flex-wrap gap-0.5 sm:hidden">
					<span v-for="it in day.items.slice(0, 4)" :key="it.id" class="size-1.5 rounded-full" :style="{ background: itemColor(it) }" />
				</div>
				<div class="hidden min-w-0 flex-col gap-0.5 sm:flex">
					<CalendarChip v-for="it in day.items.slice(0, 3)" :key="it.id" :item="it" @select="(i) => $emit('select', i)" />
					<span v-if="day.items.length > 3" class="px-1 text-[11px] font-semibold text-ink-gray-6">+{{ day.items.length - 3 }} more</span>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import CalendarChip from "./CalendarChip.vue";
import { itemColor } from "./calendarStyle";
import { addDays, iso } from "../../composables/useStudentCalendar";

const props = defineProps({
	// the useStudentCalendar() state
	cal: { type: Object, required: true },
});
defineEmits(["select"]);

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

const days = computed(() => {
	const { start } = props.cal.range.value;
	const month = props.cal.cursor.value.getMonth();
	return Array.from({ length: 42 }, (_, i) => {
		const d = addDays(start, i);
		const key = iso(d);
		const items = props.cal.itemsOn(key);
		return {
			iso: key,
			n: d.getDate(),
			inMonth: d.getMonth() === month,
			holiday: props.cal.isHoliday(key),
			items,
			aria: `${d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })}: ${items.length} item${items.length === 1 ? "" : "s"}. Open day`,
		};
	});
});
</script>
