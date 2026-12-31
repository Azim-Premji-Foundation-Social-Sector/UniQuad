<template>
	<!-- A PDF (invoice / receipt) opened in a new tab, as before -->
	<a
		v-if="href"
		:href="href"
		target="_blank"
		rel="noopener noreferrer"
		class="inline-flex min-h-[40px] items-center gap-1 whitespace-nowrap rounded-4 px-2 text-sm font-medium text-sp-accent hover:bg-sp-accent-soft"
		:aria-label="ariaLabel || label"
		:title="iconOnly ? label : undefined"
	>
		<span :class="[icon, 'size-4']" aria-hidden="true" /><span v-if="!iconOnly">{{ label }}</span>
	</a>
</template>

<script setup>
import { computed } from "vue";
import { feeDocumentUrl } from "../../services/fees";

const props = defineProps({
	// fee_invoice | demand_invoice | fee_receipt | re_exam_receipt | transcript_receipt | improvement_receipt
	kind: { type: String, required: true },
	doc: { type: String, default: "" },
	label: { type: String, default: "Receipt" },
	icon: { type: String, default: "lucide-download" },
	iconOnly: { type: Boolean, default: false },
	ariaLabel: { type: String, default: "" },
});

const href = computed(() => feeDocumentUrl(props.kind, props.doc));
</script>
