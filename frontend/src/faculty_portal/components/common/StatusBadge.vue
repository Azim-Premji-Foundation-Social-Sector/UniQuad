<template>
	<!-- Team StatusBadge contract (status, label, size), in the Faculty Portal Settings status
	     colours. Tones come from config/statuses.js: add new status words there. -->
	<span
		v-if="status"
		class="inline-flex items-center gap-1 whitespace-nowrap rounded-full font-semibold"
		:class="[TONE_CLASS[tone], size === 'md' ? 'px-2.5 py-1 text-sm' : 'px-2 py-0.5 text-xs']"
	>
		<span v-if="icon && TONE_ICONS[tone]" :class="[TONE_ICONS[tone], 'size-3.5']" aria-hidden="true" />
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
	// Force a tone: success | warning | danger | info | neutral
	tone: { type: String, default: "" },
	// sm | md
	size: { type: String, default: "sm" },
	icon: { type: Boolean, default: true },
});

const TONE_CLASS = {
	success: "bg-fp-success-soft text-fp-success",
	warning: "bg-fp-warning-soft text-fp-warning",
	danger: "bg-fp-danger-soft text-fp-danger",
	info: "bg-fp-info-soft text-fp-info",
	neutral: "bg-surface-gray-2 text-ink-gray-6",
};

const tone = computed(() => props.tone || statusTone(props.status));
</script>
