<template>
	<!-- Details of a calendar item (click / tap) -->
	<Dialog :open="!!item" size="sm" @update:open="(v) => !v && $emit('close')">
		<template #title>
			<div v-if="item" class="min-w-0">
				<p class="flex items-center gap-1.5 text-xs text-ink-gray-5">
					<span :class="[layerOf(item).icon, 'size-3.5']" aria-hidden="true" />{{ item.subtitle || layerOf(item).item }}
				</p>
				<h2 class="text-lg-semibold text-ink-gray-9">{{ item.title }}</h2>
			</div>
		</template>
		<div v-if="item" class="space-y-2 text-sm text-ink-gray-8">
			<StatusBadge v-if="item.is_holiday" status="Holiday" tone="info" :icon="false" />
			<p class="flex items-center gap-2"><span class="lucide-calendar size-4 text-ink-gray-5" aria-hidden="true" />{{ dateLabel(item) }}</p>
			<p class="flex items-center gap-2"><span class="lucide-clock size-4 text-ink-gray-5" aria-hidden="true" />{{ timeLabel(item) }}</p>
			<p v-if="item.venue" class="flex items-center gap-2"><span class="lucide-map-pin size-4 text-ink-gray-5" aria-hidden="true" />{{ item.venue }}</p>
			<p v-if="item.faculty" class="flex items-center gap-2"><span class="lucide-user size-4 text-ink-gray-5" aria-hidden="true" />{{ item.faculty }}</p>
			<p v-if="item.description" class="whitespace-pre-line rounded-4 bg-surface-gray-1 p-3 text-p-sm text-ink-gray-7">{{ item.description }}</p>
		</div>
		<template #actions>
			<div class="flex justify-end">
				<Button label="Close" @click="$emit('close')" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import { dateLabel, layerOf, timeLabel } from "./calendarStyle";

defineProps({
	item: { type: Object, default: null },
});
defineEmits(["close"]);
</script>
