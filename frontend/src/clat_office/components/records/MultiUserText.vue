<template>
	<!-- Several users kept in one text field, comma-separated (e.g. an interview slot's verifiers; a child
	     table row cannot hold a Table MultiSelect). The first one is the lead. -->
	<div class="min-w-0">
		<FieldLabel :field="field" :required="required" />
		<div class="flex flex-wrap gap-1.5">
			<span v-for="(u, i) in users" :key="u" class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 py-0.5 pl-2.5 pr-1 text-sm text-ink-gray-8">
				{{ u }}<span v-if="i === 0 && users.length > 1" class="text-xs text-ink-gray-5">(lead)</span>
				<button v-if="!readOnly" type="button" class="rounded-full p-0.5 hover:bg-surface-gray-4" :aria-label="`Remove ${u}`" @click="remove(u)">
					<span class="lucide-x size-3.5" aria-hidden="true" />
				</button>
			</span>
			<span v-if="!users.length" class="text-sm text-ink-gray-4">None</span>
		</div>
		<div v-if="!readOnly" class="mt-2 max-w-sm">
			<LinkInput :model-value="null" doctype="User" :placeholder="`Add ${field.label || ''}`" @update:model-value="add" />
		</div>
		<p v-if="field.description" class="mt-1 text-xs text-ink-gray-5">{{ field.description }}</p>
	</div>
</template>

<script setup>
import { computed } from "vue";
import FieldLabel from "./FieldLabel.vue";
import LinkInput from "./LinkInput.vue";

defineProps({
	field: { type: Object, required: true },
	readOnly: { type: Boolean, default: false },
	required: { type: Boolean, default: false },
});
const model = defineModel({ type: String, default: "" });
const users = computed(() => String(model.value || "").split(",").map((u) => u.trim()).filter(Boolean));
const write = (list) => (model.value = list.join(", "));
function add(u) {
	if (u && !users.value.includes(u)) write([...users.value, u]);
}
const remove = (u) => write(users.value.filter((x) => x !== u));
</script>
