<template>
	<Dialog v-model:open="open" :title="title" size="2xl">
		<div class="grid gap-4 sm:grid-cols-2">
			<div v-for="f in shown" :key="f.fieldname" :class="wide(f) ? 'sm:col-span-2' : ''">
				<FieldInput
					v-model="draft[f.fieldname]"
					:field="f"
					:doc="draft"
					:read-only="isReadOnly(f, draft, parent, readOnly)"
					:required="isRequired(f, draft, parent)"
				/>
			</div>
		</div>
		<ErrorMessage v-if="error" class="mt-3" :message="error" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button :label="readOnly ? 'Close' : 'Cancel'" @click="open = false" />
				<Button v-if="!readOnly" variant="solid" label="Done" @click="done" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog, ErrorMessage } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { isReadOnly, isRequired, isVisible } from "../../utils/fields";
import FieldInput from "./FieldInput.vue";

const props = defineProps({
	title: { type: String, default: "Row" },
	fields: { type: Array, default: () => [] },
	row: { type: Object, required: true },
	parent: { type: Object, default: () => ({}) },
	readOnly: { type: Boolean, default: false },
});
const emit = defineEmits(["save"]);
const open = defineModel("open", { type: Boolean, default: false });
const draft = ref({});
const error = ref("");

watch(() => props.row, (r) => { draft.value = { ...r }; error.value = ""; }, { immediate: true });

const LAYOUT = ["Section Break", "Column Break", "Tab Break", "HTML", "Button"];
const shown = computed(() => props.fields.filter((f) => f.fieldname && !LAYOUT.includes(f.fieldtype) && isVisible(f, draft.value, props.parent)));
const wide = (f) => ["Small Text", "Text", "Long Text", "Text Editor", "Code"].includes(f.fieldtype);

function done() {
	const missing = shown.value.filter((f) => f.fieldtype !== "Check" && isRequired(f, draft.value, props.parent) && (draft.value[f.fieldname] ?? "") === "");
	if (missing.length) {
		error.value = `Fill in: ${missing.map((f) => f.label).join(", ")}`;
		return;
	}
	emit("save", { ...draft.value });
	open.value = false;
}
</script>
