<template>
	<SectionCard title="Documents" :description="`Clear scans or photos, ${types}, up to ${s.upload.max_mb} MB each.`">
		<template #header-right>
			<span v-if="required.length" class="text-sm text-ink-gray-6 tabular-nums">{{ uploaded }} of {{ required.length }} required uploaded</span>
		</template>
		<ul v-if="s.documents.length" class="divide-y divide-outline-gray-1">
			<DocumentRow v-for="doc in s.documents" :key="doc.document_type" :doc="doc" />
		</ul>
		<p v-else class="px-3 py-10 text-center text-p-sm text-ink-gray-4">No documents are asked for yet.</p>
	</SectionCard>
	<StepFooter :next="s.editable ? 'submit' : ''" :next-label="s.corrections_only ? 'Next: Submit Corrected Documents' : 'Next: Submit'" />
</template>

<script setup>
import { computed } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import DocumentRow from "../components/documents/DocumentRow.vue";
import { portal } from "../stores/portal";

const s = computed(() => portal.state);
const types = computed(() => s.value.upload.types.join(", ").toUpperCase());
const required = computed(() => s.value.documents.filter((d) => d.is_mandatory));
const uploaded = computed(() => required.value.filter((d) => d.uploaded).length);
</script>
