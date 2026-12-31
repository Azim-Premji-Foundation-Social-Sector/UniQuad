<template>
	<!-- Details of a calendar item (touch screens, and items that don't open a session) -->
	<Dialog :open="!!item" size="sm" @update:open="(v) => !v && $emit('close')">
		<template #title>
			<div v-if="item" class="min-w-0">
				<p class="flex items-center gap-1.5 text-xs text-ink-gray-5">
					<span :class="[LAYER_ICONS[item.layer], 'size-3.5']" aria-hidden="true" />{{ layerLabel }}
				</p>
				<h2 class="text-lg-semibold text-ink-gray-9" :class="item.status === 'Cancelled' ? 'line-through' : ''">{{ item.title }}</h2>
			</div>
		</template>
		<div v-if="item" class="space-y-2 text-sm text-ink-gray-8">
			<div class="flex flex-wrap gap-1.5">
				<StatusBadge v-if="item.is_holiday" status="Holiday" tone="info" :icon="false" />
				<StatusBadge v-if="item.status" :status="item.status" :tone="TONES[item.status] || 'neutral'" :icon="false" />
				<span v-if="item.kind === 'oh'" class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs-semibold text-ink-gray-7">Office Hours session</span>
			</div>
			<p v-if="item.subtitle" class="text-ink-gray-6">{{ item.subtitle }}</p>
			<p class="flex items-center gap-2"><span class="lucide-calendar size-4 text-ink-gray-5" aria-hidden="true" />{{ dateLabel }}</p>
			<p class="flex items-center gap-2"><span class="lucide-clock size-4 text-ink-gray-5" aria-hidden="true" />{{ timeLabel(item) }}</p>
			<p v-if="item.venue" class="flex items-center gap-2"><span class="lucide-map-pin size-4 text-ink-gray-5" aria-hidden="true" />{{ item.venue }}</p>
			<p v-if="item.description" class="whitespace-pre-line rounded-4 bg-surface-gray-1 p-3 text-p-sm text-ink-gray-7">{{ item.description }}</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Close" @click="$emit('close')" />
				<Button v-if="item && opensSession(item)" variant="solid" class="fp-btn-brand" icon-left="lucide-user-check" :label="item.status === 'Marked' ? 'View attendance' : 'Mark attendance'" @click="$emit('open-session', item)" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed } from "vue";
import { Button, Dialog } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import { LAYERS } from "../../composables/useCalendar";
import { opensSession, timeLabel } from "./calendarStyle";

const props = defineProps({
	item: { type: Object, default: null },
});
defineEmits(["close", "open-session"]);

const LAYER_ICONS = { event: "lucide-calendar-heart", institutional: "lucide-landmark", timetable: "lucide-school" };
const TONES = { Active: "success", Pending: "warning", Marked: "success", Upcoming: "info", Cancelled: "neutral" };
const layerLabel = computed(() => LAYERS.find((l) => l.key === props.item?.layer)?.label || "");
const dateLabel = computed(() => {
	const i = props.item;
	if (!i) return "";
	const f = (s) => {
		const [y, m, d] = s.split("-").map(Number);
		return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
	};
	return i.end_date && i.end_date !== i.start_date ? `${f(i.start_date)} – ${f(i.end_date)}` : f(i.start_date);
});
</script>
