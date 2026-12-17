<template>
	<!-- My Calendar: Event Calendar, Institution Calendar and Time Table layers, month / week /
	     day. A class opens the attendance tool for its session; anything else shows its details
	     (a month day opens the Day view). -->
	<SectionCard title="My Calendar" icon="lucide-calendar-range" flush>
		<template #actions>
			<Button size="sm" icon-left="lucide-refresh-cw" label="Sync to Google Calendar" @click="$emit('sync')" />
		</template>
		<div class="relative">
			<div v-if="cal.loading.value" class="absolute inset-x-0 top-0 h-0.5 animate-pulse bg-fp-accent" aria-hidden="true" />
			<div class="fp-card-pad space-y-3">
				<!-- Layers + legend -->
				<div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
					<div class="flex flex-wrap gap-x-4 gap-y-1.5" role="group" aria-label="Calendars shown">
						<label v-for="l in LAYERS" :key="l.key" class="flex cursor-pointer items-center gap-1.5 text-sm text-ink-gray-7">
							<input v-model="cal.layers[l.key]" type="checkbox" class="size-4 rounded-1" :style="{ accentColor: l.color }" />
							<span class="size-2.5 rounded-sm" :style="{ background: l.color }" aria-hidden="true" />{{ l.label }}
						</label>
					</div>
					<ul class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-gray-6" aria-label="Legend">
						<li v-for="s in STATUS" :key="s.key" class="flex items-center gap-1"><span class="size-2 rounded-full" :style="{ background: s.color }" />{{ s.label }}</li>
						<li class="flex items-center gap-1"><span class="rounded-1 bg-surface-gray-2 px-1 text-[9px] font-bold">Office Hours</span>Office Hours session</li>
						<li class="flex items-center gap-1"><span class="size-2.5 rounded-sm bg-[color-mix(in_srgb,#ec4899_25%,transparent)]" />Holiday</li>
					</ul>
				</div>

				<!-- Toolbar -->
				<div class="flex flex-wrap items-center justify-between gap-2">
					<div class="flex items-center gap-1">
						<Button icon="lucide-chevron-left" variant="ghost" :aria-label="`Previous ${cal.view.value}`" @click="cal.step(-1)" />
						<Button label="Today" @click="cal.goToday()" />
						<Button icon="lucide-chevron-right" variant="ghost" :aria-label="`Next ${cal.view.value}`" @click="cal.step(1)" />
						<h3 class="ml-2 text-base-semibold text-ink-gray-9" aria-live="polite">{{ cal.label.value }}</h3>
					</div>
					<TabButtons v-model="cal.view.value" :options="VIEWS" />
				</div>

				<p v-if="cal.failed.value" class="flex items-center gap-2 rounded-4 bg-fp-danger-soft px-3 py-2 text-sm text-fp-danger" role="alert">
					<span class="lucide-circle-alert size-4" aria-hidden="true" />Could not load calendar data.
					<button type="button" class="font-semibold underline" @click="cal.load()">Retry</button>
				</p>
				<p v-else-if="cal.errors.value.length" class="flex items-center gap-2 rounded-4 bg-fp-warning-soft px-3 py-2 text-sm text-fp-warning" role="status">
					<span class="lucide-triangle-alert size-4" aria-hidden="true" />Some calendar data could not be loaded ({{ errorNames }}).
				</p>

				<CalendarMonth v-if="cal.view.value === 'month'" :cal="cal" @select="onSelect" />
				<CalendarTimeGrid v-else :cal="cal" @select="onSelect" />
			</div>
		</div>
		<CalendarItemDialog :item="details" @close="details = null" @open-session="openSession" />
	</SectionCard>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Button, TabButtons } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import CalendarMonth from "./CalendarMonth.vue";
import CalendarTimeGrid from "./CalendarTimeGrid.vue";
import CalendarItemDialog from "./CalendarItemDialog.vue";
import { LAYERS, useCalendar } from "../../composables/useCalendar";
import { STATUS, opensSession } from "./calendarStyle";

defineEmits(["sync"]);

const router = useRouter();
const cal = useCalendar();
const details = ref(null);

const VIEWS = [
	{ label: "Month", value: "month" },
	{ label: "Week", value: "week" },
	{ label: "Day", value: "day" },
];
const ERROR_NAMES = { timetable: "Time Table", institutional: "Institution Calendar", event: "Event Calendar" };
const errorNames = computed(() => cal.errors.value.map((e) => ERROR_NAMES[e] || e).join(", "));

function openSession(item) {
	details.value = null;
	cal.rememberReturn();
	router.push({ name: "attendance", query: { mark: item.session, from: "dashboard" } });
}

function onSelect(item, day) {
	// A class opens its session straight away (as on the old calendar)
	if (opensSession(item)) return openSession(item);
	// Month: open the day; Week/Day: the item's details
	if (cal.view.value === "month") return cal.openDay(day);
	details.value = item;
}

defineExpose({ cal });
</script>
