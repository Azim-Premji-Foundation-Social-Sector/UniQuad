<template>
	<!-- Delete the selected records, or set one field on all of them; shows what failed and why -->
	<div class="flex flex-wrap items-center gap-2">
		<Button v-if="meta.can.bulk_edit && editable.length" icon-left="lucide-pencil-line" label="Edit field" @click="editOpen = true" />
		<Button v-if="meta.can.delete" theme="red" variant="subtle" icon-left="lucide-trash-2" label="Delete" @click="askDelete" />

		<Dialog v-model:open="editOpen" :title="`Edit ${names.length} selected`" size="lg">
			<div class="space-y-4">
				<FormControl v-model="fieldname" type="select" label="Field to change" :options="[{ label: 'Choose a field', value: '' }, ...editable.map((f) => ({ label: f.label, value: f.fieldname }))]" />
				<FieldInput v-if="field" :key="field.fieldname" v-model="value" :field="{ ...field, description: '' }" />
				<p class="text-p-sm text-ink-gray-5">Each record is saved on its own with its usual checks; any that can't be changed are listed afterwards.</p>
				<ErrorMessage v-if="error" :message="error" />
			</div>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="editOpen = false" />
					<Button variant="solid" :label="`Update ${names.length}`" :loading="busy" :disabled="!field" @click="applyEdit" />
				</div>
			</template>
		</Dialog>

		<Dialog v-model:open="resultOpen" :title="result.title" size="lg">
			<p class="text-p-base text-ink-gray-8">{{ result.done }} done<template v-if="result.failed.length">, {{ result.failed.length }} not done:</template></p>
			<ul v-if="result.failed.length" class="mt-3 max-h-72 space-y-1.5 overflow-y-auto">
				<li v-for="f in result.failed" :key="f.name" class="rounded-4 bg-surface-red-1 px-3 py-2 text-p-sm text-ink-red-4"><b>{{ f.name }}</b>: {{ f.error }}</li>
			</ul>
			<template #actions><div class="flex justify-end"><Button variant="solid" label="Close" @click="resultOpen = false" /></div></template>
		</Dialog>
	</div>
</template>

<script setup>
import { Button, Dialog, dialog, ErrorMessage, FormControl, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { recordsApi } from "../../services/records";
import FieldInput from "./FieldInput.vue";

const props = defineProps({
	recordKey: { type: String, default: "" }, // an office.RECORDS key; not needed with `api`
	api: { type: Object, default: null }, // { update(names, fieldname, value), remove(names) } for other lists
	meta: { type: Object, required: true },
	names: { type: Array, required: true }, // selected record names
});
const emit = defineEmits(["done"]);

const update = (...args) => (props.api ? props.api.update(...args) : recordsApi.bulkUpdate(props.recordKey, ...args));
const remove = (names) => (props.api ? props.api.remove(names) : recordsApi.bulkDelete(props.recordKey, names));

const NOT_BULK = new Set(["Section Break", "Column Break", "Tab Break", "HTML", "Button", "Table", "Table MultiSelect", "Attach", "Attach Image", "Code", "Text Editor"]);
const editable = computed(() => props.meta.fields.filter((f) => f.fieldname && !f.read_only && !f.hidden && !NOT_BULK.has(f.fieldtype)));

const editOpen = ref(false);
const fieldname = ref("");
const value = ref(null);
const busy = ref(false);
const error = ref("");
const field = computed(() => editable.value.find((f) => f.fieldname === fieldname.value));
watch(fieldname, () => (value.value = field.value?.fieldtype === "Check" ? 0 : null));
watch(editOpen, (o) => o && ((fieldname.value = ""), (error.value = "")));

const resultOpen = ref(false);
const result = ref({ title: "", done: 0, failed: [] });

// The parent clears its selection on "done", which unmounts this bar, so with failures
// "done" waits until the result dialog is closed.
function finish(title, res) {
	if (!res.failed.length) {
		toast.success(`${title}: ${res.done.length}`);
		return emit("done");
	}
	result.value = { title, done: res.done.length, failed: res.failed };
	resultOpen.value = true;
}
watch(resultOpen, (o) => !o && result.value.title && emit("done"));

async function applyEdit() {
	busy.value = true;
	error.value = "";
	try {
		const res = await update(props.names, fieldname.value, value.value);
		editOpen.value = false;
		finish(`Updated ${field.value.label}`, res);
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}

function askDelete() {
	dialog.danger({
		title: `Delete ${props.names.length} selected?`,
		message: "The selected records will be deleted. This can't be undone. Records that can't be deleted (for example ones other records depend on) are listed afterwards.",
		confirmLabel: `Delete ${props.names.length}`,
		onConfirm: async () => finish("Deleted", await remove(props.names)),
	});
}
</script>
