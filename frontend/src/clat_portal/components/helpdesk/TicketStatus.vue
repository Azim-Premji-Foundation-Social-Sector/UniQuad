<template>
	<!-- dot: Helpdesk's list style (a coloured dot and the status); otherwise a pill -->
	<span v-if="dot" class="inline-flex items-center gap-2 text-ink-gray-8">
		<span class="size-2 shrink-0 rounded-full" :class="DOTS[theme]" aria-hidden="true" />{{ ticket.label }}
	</span>
	<Badge v-else :label="ticket.label" :theme="theme" variant="subtle" size="md" />
</template>

<script setup>
import { Badge } from "frappe-ui";
import { computed } from "vue";

const props = defineProps({
	ticket: { type: Object, required: true }, // { label, category }
	dot: { type: Boolean, default: false },
});
// Paused = the office asked something and waits for the candidate
const theme = computed(() => ({ Paused: "amber", Resolved: "green", Closed: "gray" })[props.ticket.category] || "blue");
const DOTS = { blue: "bg-surface-blue-5", amber: "bg-surface-amber-5", green: "bg-surface-green-5", gray: "bg-surface-gray-5" };
</script>
