<template>
	<section class="rounded-6 border border-outline-gray-1 bg-surface-base p-4 shadow-sm">
		<div class="flex items-center gap-3">
			<Avatar :label="profile.candidate_name || '?'" size="2xl" />
			<div class="min-w-0">
				<div class="clat-serif truncate text-lg-semibold text-ink-gray-9">{{ profile.candidate_name }}</div>
				<div class="truncate text-sm text-ink-gray-5">{{ profile.programme_name }}</div>
			</div>
		</div>
		<dl class="mt-4 grid grid-cols-3 gap-2 border-t border-outline-gray-1 pt-3 lg:grid-cols-1">
			<div v-for="[label, value] in rows" :key="label" class="min-w-0 lg:flex lg:justify-between lg:gap-2">
				<dt class="text-xs text-ink-gray-5">{{ label }}</dt>
				<dd class="break-words text-sm-medium text-ink-gray-8 tabular-nums lg:truncate">{{ value }}</dd>
			</div>
		</dl>
	</section>
</template>

<script setup>
import { Avatar } from "frappe-ui";
import { computed } from "vue";

const props = defineProps({
	// { candidate_name, programme_name, admit_card_number, clat_rank, seat_reservation, allotted_category }
	profile: { type: Object, required: true },
});
const rows = computed(() => [
	["CLAT Admit Card", props.profile.admit_card_number],
	["CLAT Rank", props.profile.clat_rank || "-"],
	["Allotted Seat", props.profile.seat_reservation || props.profile.allotted_category || "-"],
]);
</script>
