<template>
	<!-- My Calendar (Dashboard, Timetable): Class Sessions, University Events and Office Hours
	     layers, Day / Week / Month (Day on phones). A month day or week header opens that day; an
	     item shows its details (tooltip on hover, dialog on click / tap). -->
	<SectionCard :title="title" icon="lucide-calendar-days" flush :fill="fill">
		<template v-if="$slots.actions" #actions><slot name="actions" /></template>
		<div class="relative" :class="fill ? 'flex min-h-0 flex-1 flex-col' : ''">
			<div v-if="cal.loading.value" class="absolute inset-x-0 top-0 h-0.5 animate-pulse bg-sp-accent" aria-hidden="true" />
			<div class="sp-card-pad space-y-3" :class="fill ? 'flex min-h-0 flex-1 flex-col overflow-y-auto' : ''">
				<!-- Toolbar -->
				<div class="flex flex-wrap items-center justify-between gap-2">
					<div class="flex min-w-0 items-center gap-1">
						<Button icon="lucide-chevron-left" variant="ghost" :aria-label="`Previous ${cal.view.value}`" @click="cal.step(-1)" />
						<Button label="Today" @click="cal.goToday()" />
						<Button icon="lucide-chevron-right" variant="ghost" :aria-label="`Next ${cal.view.value}`" @click="cal.step(1)" />
						<h3 class="ml-1 truncate text-base-semibold text-ink-gray-9" aria-live="polite">{{ cal.label.value }}</h3>
					</div>
					<TabButtons v-model="cal.view.value" :options="VIEW_OPTIONS" />
				</div>
				<!-- Layers -->
				<div class="flex flex-wrap gap-x-4 gap-y-1" role="group" aria-label="Calendar layers">
					<label v-for="l in LAYERS" :key="l.key" class="flex min-h-8 cursor-pointer select-none items-center gap-1.5 text-sm text-ink-gray-7">
						<input v-model="cal.layers[l.key]" type="checkbox" class="size-4 rounded-1" :style="{ accentColor: l.color }" />
						<span class="size-2.5 rounded-1" :style="{ background: l.color }" aria-hidden="true" />{{ l.label }}
					</label>
				</div>

				<p v-if="cal.failed.value" class="flex flex-wrap items-center gap-2 rounded-4 bg-sp-danger-soft px-3 py-2 text-sm text-sp-danger" role="alert">
					<span class="lucide-circle-alert size-4" aria-hidden="true" />Could not load calendar data.
					<button type="button" class="font-semibold underline" @click="cal.load()">Retry</button>
				</p>
				<p v-else-if="cal.errors.value.length" class="flex items-center gap-2 rounded-4 bg-sp-warning-soft px-3 py-2 text-sm text-sp-warning" role="status">
					<span class="lucide-triangle-alert size-4" aria-hidden="true" />Some calendar data could not be loaded.
				</p>

				<CalendarMonth v-if="cal.view.value === 'month'" :cal="cal" @select="open" />
				<CalendarTimeGrid v-else :cal="cal" :tall="tall" :fill="fill" @select="open" />
			</div>
		</div>
		<CalendarItemDialog :item="details" @close="details = null" />
	</SectionCard>
</template>

<script setup>
import { ref } from "vue";
import { Button, TabButtons } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import CalendarMonth from "./CalendarMonth.vue";
import CalendarTimeGrid from "./CalendarTimeGrid.vue";
import CalendarItemDialog from "./CalendarItemDialog.vue";
import { LAYERS, useStudentCalendar } from "../../composables/useStudentCalendar";

const props = defineProps({
	title: { type: String, default: "My Calendar" },
	// localStorage key for the remembered view + layers (one per page, as before)
	prefsKey: { type: String, default: "spd-cal-prefs-fill" },
	defaultView: { type: String, default: "day" },
	// deep links (?view=, ?from_date=)
	initialView: { type: String, default: "" },
	initialDate: { type: String, default: "" },
	// Classes name to limit class / OH sessions to ("" = all)
	course: { type: String, default: "" },
	tall: { type: Boolean, default: false },
	// Wide screens: fill the height the parent gives the card (the hour grid takes the rest)
	fill: { type: Boolean, default: false },
});

const VIEW_OPTIONS = [
	{ label: "Day", value: "day" },
	{ label: "Week", value: "week" },
	{ label: "Month", value: "month" },
];

const cal = useStudentCalendar({
	prefsKey: props.prefsKey,
	defaultView: props.defaultView,
	initialView: props.initialView,
	initialDate: props.initialDate,
	course: () => props.course,
});
const details = ref(null);
const open = (item) => (details.value = item);

defineExpose({ cal });
</script>
