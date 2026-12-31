<template>
	<!-- Team StatusBadge contract (status, label, size), in the Student Portal Settings status
	     colours. Tones come from config/statuses.js: add new status words there. -->
	<span
		v-if="status"
		class="inline-flex items-center gap-1 whitespace-nowrap rounded-full font-semibold"
		:class="[TONE_CLASS[tone], size === 'md' ? 'px-2.5 py-1 text-sm' : 'px-2 py-0.5 text-xs']"
	>
		<span v-if="icon && (TONE_ICONS[tone] || tone === 'green')" :class="[TONE_ICONS[tone] || TONE_ICONS.success, 'size-3.5']" aria-hidden="true" />
		{{ label || status }}
	</span>
</template>

<script setup>
import { computed } from "vue";
import { TONE_ICONS, statusTone } from "../../config/statuses";

const props = defineProps({
	status: { type: String, default: "" },
	// Display text when it differs from the stored status
	label: { type: String, default: "" },
	// Force a tone: success | warning | danger | info | neutral, or green (fixed, not the settings colour)
	tone: { type: String, default: "" },
	// sm | md
	size: { type: String, default: "sm" },
	icon: { type: Boolean, default: true },
});

const TONE_CLASS = {
	success: "bg-sp-success-soft text-sp-success",
	warning: "bg-sp-warning-soft text-sp-warning",
	danger: "bg-sp-danger-soft text-sp-danger",
	info: "bg-sp-info-soft text-sp-info",
	neutral: "bg-surface-gray-2 text-ink-gray-6",
	green: "bg-sp-green-soft text-sp-green",
};

const tone = computed(() => props.tone || statusTone(props.status));
</script>
