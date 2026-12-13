<template>
	<!-- Marks-entry window of an assessment: open / not open yet / closed / not scheduled -->
	<span class="inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold" :class="p.cls">
		<span :class="[p.icon, 'size-3.5']" aria-hidden="true" />{{ p.label }}
	</span>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
	window: { type: String, default: "" },
	// The course is locked: always Closed
	locked: { type: Boolean, default: false },
});
const PILLS = {
	open: { label: "Open", icon: "lucide-lock-open", cls: "bg-fp-success-soft text-fp-success" },
	not_open: { label: "Not open yet", icon: "lucide-clock", cls: "bg-fp-warning-soft text-fp-warning" },
	closed: { label: "Closed", icon: "lucide-lock", cls: "bg-surface-gray-2 text-ink-gray-6" },
	unscheduled: { label: "Not scheduled", icon: "lucide-calendar-x", cls: "bg-surface-gray-2 text-ink-gray-6" },
};
const p = computed(() => PILLS[props.locked ? "closed" : props.window] || PILLS.unscheduled);
</script>
