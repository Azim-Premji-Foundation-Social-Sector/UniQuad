<template>
	<SectionCard title="Attendance calendar" icon="lucide-calendar-days">
		<template #actions>
			<div class="flex items-center gap-1.5">
				<Button icon="lucide-chevron-left" aria-label="Previous month" @click="cal.prev" />
				<span class="min-w-[130px] text-center text-base-semibold text-ink-gray-9" aria-live="polite">{{ monthLabel }}</span>
				<Button icon="lucide-chevron-right" aria-label="Next month" @click="cal.next" />
			</div>
		</template>

		<div class="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-gray-6">
			<span class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full bg-pp-success" />Present</span>
			<span class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full bg-pp-danger" />Absent</span>
			<span class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full bg-pp-accent" />Scheduled</span>
			<span class="inline-flex items-center gap-1.5"><span class="size-2 rounded-1 border border-pp-accent bg-pp-accent-mid" />Holiday</span>
		</div>

		<LoadError v-if="cal.state.error" compact what="this month" :error="cal.state.error" @retry="cal.retry" />
		<div v-else class="relative">
			<div class="grid grid-cols-7 gap-1 sm:gap-1.5" role="grid" :aria-label="monthLabel" :aria-busy="cal.state.loading">
				<div v-for="d in DAYS" :key="d" class="pb-1 text-center text-2xs font-bold uppercase text-ink-gray-5" role="columnheader">{{ d }}</div>
				<component
					:is="cell.clickable ? 'button' : 'div'"
					v-for="cell in cells"
					:key="cell.key"
					:type="cell.clickable ? 'button' : undefined"
					class="flex min-h-[44px] flex-col items-center justify-start gap-0.5 rounded-4 border p-1 text-center sm:min-h-[64px] sm:p-1.5"
					:class="cellClass(cell)"
					:aria-label="cell.clickable ? cell.aria : undefined"
					role="gridcell"
					@click="cell.clickable && $emit('open-day', cell.date, cell.data)"
				>
					<span class="text-sm" :class="cell.isToday ? 'font-extrabold text-pp-accent' : cell.inMonth ? 'text-ink-gray-8' : 'text-ink-gray-4'">{{ cell.day }}</span>
					<span v-if="cell.data?.is_holiday" class="hidden w-full truncate text-[9.5px] font-semibold text-pp-accent sm:block" :title="cell.data.holiday_name">{{ cell.data.holiday_name || "Holiday" }}</span>
					<span v-if="cell.data" class="flex gap-0.5">
						<span v-if="cell.data.has_present" class="size-1.5 rounded-full bg-pp-success" />
						<span v-if="cell.data.has_absent" class="size-1.5 rounded-full bg-pp-danger" />
						<span v-if="cell.data.has_scheduled" class="size-1.5 rounded-full bg-pp-accent" />
					</span>
				</component>
			</div>
			<div v-if="cal.state.loading" class="absolute inset-0 flex items-center justify-center" style="background: color-mix(in srgb, var(--pp-card) 60%, transparent)">
				<LoadingText text="Loading month…" />
			</div>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { Button, LoadingText } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import LoadError from "../common/LoadError.vue";
import { useAttendanceCalendar } from "../../composables/useAttendanceCalendar";

const props = defineProps({
	// { month: "YYYY-MM", today: "YYYY-MM-DD", days: { "YYYY-MM-DD": {...} } }
	initial: { type: Object, default: null },
});
defineEmits(["open-day"]);

const cal = useAttendanceCalendar(props.initial);

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const pad = (n) => String(n).padStart(2, "0");

const monthLabel = computed(() => {
	const [y, m] = cal.state.month.split("-").map(Number);
	return `${MONTHS[m - 1]} ${y}`;
});

// A full weeks grid: the month's days plus greyed days of the neighbouring months
const cells = computed(() => {
	const [y, m] = cal.state.month.split("-").map(Number);
	const first = new Date(y, m - 1, 1);
	const start = new Date(y, m - 1, 1 - first.getDay());
	const daysInMonth = new Date(y, m, 0).getDate();
	const total = Math.ceil((first.getDay() + daysInMonth) / 7) * 7;
	const out = [];
	for (let i = 0; i < total; i++) {
		const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
		const date = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
		const inMonth = d.getMonth() === m - 1;
		const data = inMonth ? cal.state.days[date] : null;
		const hasData = !!(data && (data.sessions?.length || data.is_holiday));
		out.push({
			key: date,
			date,
			day: d.getDate(),
			inMonth,
			data,
			isToday: date === cal.state.today,
			clickable: inMonth && hasData,
			aria: `${d.getDate()} ${MONTHS[d.getMonth()]}: ${describe(data)}. Show details`,
		});
	}
	return out;
});

function describe(data) {
	if (!data) return "no records";
	const parts = [];
	if (data.is_holiday) parts.push(data.holiday_name || "holiday");
	if (data.has_present) parts.push("present");
	if (data.has_absent) parts.push("absent");
	if (data.has_scheduled) parts.push("scheduled");
	return parts.join(", ") || "no records";
}

function cellClass(cell) {
	if (!cell.inMonth) return "border-transparent opacity-40";
	if (cell.data?.is_holiday) return "border-pp-accent-mid bg-pp-accent-soft hover:border-pp-accent";
	if (cell.isToday) return "border-2 border-pp-accent bg-pp-accent-soft";
	if (cell.clickable) return "border-pp-border bg-surface-gray-1 hover:border-pp-accent-mid";
	return "border-transparent";
}
</script>
