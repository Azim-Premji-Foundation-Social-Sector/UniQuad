<template>
	<!-- Hostel allocation, inside the dashboard's student banner -->
	<div class="flex min-w-0 flex-[1_1_360px] flex-col justify-center gap-3 self-stretch rounded-5 border border-l-4 border-pp-border !border-l-pp-accent px-4 py-3.5" aria-label="Hostel details">
		<div class="flex min-w-0 items-center gap-3.5">
			<span class="flex size-12 shrink-0 items-center justify-center rounded-5 bg-pp-accent text-pp-on-accent">
				<span class="lucide-building-2 size-6" aria-hidden="true" />
			</span>
			<div class="min-w-0">
				<div class="text-xs font-bold uppercase tracking-[0.06em] text-pp-accent">Hostel</div>
				<div class="truncate text-xl-bold text-ink-gray-9">
					{{ hostel.hostel_name || "Hostel" }}<template v-if="hostel.hostel_block"> · {{ hostel.hostel_block }}</template>
				</div>
			</div>
		</div>
		<div v-if="items.length" class="grid grid-cols-2 gap-2.5 sm:flex sm:flex-wrap">
			<div v-for="it in items" :key="it.label" class="min-w-0 flex-[1_1_110px] rounded-5 border border-pp-border px-3 py-2 text-center">
				<span class="flex items-center justify-center gap-1 text-xs font-semibold uppercase tracking-[0.05em] text-ink-gray-6">
					<span :class="[it.icon, 'size-4 text-pp-accent']" aria-hidden="true" />{{ it.label }}
				</span>
				<span class="mt-1 block truncate text-lg-bold text-ink-gray-9">{{ it.value }}</span>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
	// { hostel_name, hostel_block, room_number, bed_no, key_number, meal_plan, allocation_date }
	hostel: { type: Object, required: true },
});

const items = computed(() =>
	[
		{ label: "Room", icon: "lucide-door-open", value: props.hostel.room_number },
		{ label: "Bed", icon: "lucide-bed-double", value: props.hostel.bed_no },
		{ label: "Key", icon: "lucide-key-round", value: props.hostel.key_number },
		{ label: "Meal plan", icon: "lucide-utensils", value: props.hostel.meal_plan },
		{ label: "Allotted on", icon: "lucide-calendar", value: props.hostel.allocation_date },
	].filter((i) => i.value),
);
</script>
