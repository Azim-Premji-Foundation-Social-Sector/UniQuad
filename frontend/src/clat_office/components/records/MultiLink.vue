<template>
	<!-- Table MultiSelect: a child table whose rows each hold one Link value (e.g. verifiers) -->
	<div class="min-w-0">
		<div class="mb-1.5 text-xs text-ink-gray-5">{{ field.label }}</div>
		<div class="flex flex-wrap gap-1.5">
			<span v-for="(row, i) in rows" :key="row[linkField] + i" class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 py-0.5 pl-2.5 pr-1 text-sm text-ink-gray-8">
				{{ row[linkField] }}
				<button v-if="!readOnly" type="button" class="rounded-full p-0.5 hover:bg-surface-gray-4" :aria-label="`Remove ${row[linkField]}`" @click="remove(i)">
					<span class="lucide-x size-3.5" aria-hidden="true" />
				</button>
			</span>
			<span v-if="!rows.length" class="text-sm text-ink-gray-4">None</span>
		</div>
		<div v-if="!readOnly && linkDoctype" class="mt-2 max-w-sm">
			<LinkInput :model-value="null" :doctype="linkDoctype" :placeholder="`Add ${field.label || ''}`" @update:model-value="addValue" />
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import LinkInput from "./LinkInput.vue";

const props = defineProps({
	field: { type: Object, required: true },
	fields: { type: Array, default: () => [] }, // the child DocType's fields
	readOnly: { type: Boolean, default: false },
});
const model = defineModel({ type: Array, default: () => [] });
const rows = computed(() => model.value || []);
const link = computed(() => props.fields.find((f) => f.fieldtype === "Link"));
const linkField = computed(() => link.value?.fieldname || "value");
const linkDoctype = computed(() => link.value?.options || "");

function addValue(v) {
	if (!v || rows.value.some((r) => r[linkField.value] === v)) return;
	model.value = [...rows.value, { [linkField.value]: v }];
}
const remove = (i) => (model.value = rows.value.filter((_, j) => j !== i));
</script>
