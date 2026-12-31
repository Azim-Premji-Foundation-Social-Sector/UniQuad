<template>
	<!-- A PDF (invoice / receipt) opened in a new tab, as before. Turned off in an admin preview
	     (the parent download methods need a real parent session). -->
	<a
		v-if="href && !session.isPreview"
		:href="href"
		target="_blank"
		rel="noopener noreferrer"
		class="inline-flex items-center gap-1 whitespace-nowrap rounded-4 px-2 py-1 text-sm font-medium text-pp-accent hover:bg-pp-accent-soft"
		:aria-label="ariaLabel || label"
		:title="iconOnly ? label : undefined"
	>
		<span :class="[icon, 'size-4']" aria-hidden="true" /><span v-if="!iconOnly">{{ label }}</span>
	</a>
	<button
		v-else-if="href"
		type="button"
		class="inline-flex items-center gap-1 whitespace-nowrap rounded-4 px-2 py-1 text-sm font-medium text-ink-gray-5"
		:aria-label="ariaLabel || label"
		@click="notify.info('Downloads are turned off in preview mode.')"
	>
		<span :class="[icon, 'size-4']" aria-hidden="true" /><span v-if="!iconOnly">{{ label }}</span>
	</button>
</template>

<script setup>
import { computed } from "vue";
import { downloadUrl } from "../../services/parentPortal";
import { session } from "../../stores/session";
import { notify } from "../../utils/notify";

const props = defineProps({
	// fee_invoice | demand_invoice | fee_receipt | re_exam_receipt | transcript_receipt | improvement_receipt
	kind: { type: String, required: true },
	doc: { type: String, default: "" },
	student: { type: String, required: true },
	label: { type: String, default: "Receipt" },
	icon: { type: String, default: "lucide-download" },
	iconOnly: { type: Boolean, default: false },
	ariaLabel: { type: String, default: "" },
});

const href = computed(() => downloadUrl(props.kind, props.doc, props.student));
</script>
