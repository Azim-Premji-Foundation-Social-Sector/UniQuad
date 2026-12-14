<template>
	<Badge :label="ticket.label" :theme="theme" variant="subtle" size="md" />
</template>

<script setup>
import { Badge } from "frappe-ui";
import { computed } from "vue";

const props = defineProps({ ticket: { type: Object, required: true } }); // { label, category }
// Paused = the office asked something and waits for the candidate
const theme = computed(() => ({ Paused: "orange", Resolved: "green", Closed: "gray" })[props.ticket.category] || "blue");
</script>
