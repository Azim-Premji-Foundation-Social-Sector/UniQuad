<template>
	<!-- One field of a record, chosen by its Frappe fieldtype. Values are never rendered as HTML. -->
	<div v-if="readOnly && !isList" class="min-w-0">
		<div class="mb-1 text-xs text-ink-gray-5">{{ field.label }}</div>
		<div class="whitespace-pre-wrap break-words text-p-sm text-ink-gray-8">
			<template v-if="isFile && fileHref"><a :href="fileHref" target="_blank" rel="noopener noreferrer" class="text-ink-blue-3 hover:underline">{{ fileName }}</a></template>
			<template v-else>{{ shown }}</template>
		</div>
	</div>

	<ChildTable v-else-if="field.fieldtype === 'Table'" v-model="model" :field="field" :fields="childFields" :parent="doc" :read-only="readOnly" />
	<MultiLink v-else-if="field.fieldtype === 'Table MultiSelect'" v-model="model" :field="field" :fields="childFields" :read-only="readOnly" />

	<MultiUserText v-else-if="isMultiUser" v-model="model" :field="field" :required="required" />

	<div v-else-if="field.fieldtype === 'Link'">
		<FieldLabel :field="field" :required="required" />
		<LinkInput v-model="model" :doctype="field.options" :placeholder="`Select ${field.label || ''}`" />
		<p v-if="field.description" class="mt-1 text-xs text-ink-gray-5">{{ field.description }}</p>
	</div>

	<div v-else-if="isFile">
		<FieldLabel :field="field" :required="required" />
		<div class="flex flex-wrap items-center gap-2">
			<a v-if="fileHref" :href="fileHref" target="_blank" rel="noopener noreferrer" class="max-w-full truncate text-sm text-ink-blue-3 hover:underline">{{ fileName }}</a>
			<span v-else class="text-sm text-ink-gray-4">No file</span>
			<Button size="sm" icon-left="lucide-upload" :label="model ? 'Replace' : 'Upload'" :loading="uploading" @click="pick?.click()" />
			<Button v-if="model" size="sm" variant="ghost" icon="lucide-x" aria-label="Remove file" @click="model = ''" />
			<input ref="pick" type="file" class="hidden" @change="upload" />
		</div>
		<ErrorMessage v-if="uploadError" class="mt-1" :message="uploadError" />
	</div>

	<FormControl
		v-else-if="field.fieldtype === 'Check'"
		type="checkbox"
		:label="field.label"
		:description="field.description"
		:model-value="!!model"
		@update:model-value="(v) => (model = v ? 1 : 0)"
	/>

	<FormControl
		v-else-if="field.fieldtype === 'Datetime'"
		type="datetime-local"
		:label="field.label"
		:required="required"
		:description="field.description"
		:model-value="model ? String(model).replace(' ', 'T').slice(0, 16) : ''"
		@update:model-value="(v) => (model = v ? `${v.replace('T', ' ')}:00`.slice(0, 19) : null)"
	/>

	<FormControl
		v-else
		:type="inputType"
		:label="field.label"
		:required="required"
		:description="field.description"
		:options="selectOptions"
		:rows="isCode ? 10 : 3"
		:class="isCode ? 'clat-code' : ''"
		:model-value="model ?? ''"
		@update:model-value="set"
	/>
</template>

<script setup>
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { computed, ref } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { recordsApi } from "../../services/records";
import { display } from "../../utils/fields";
import ChildTable from "./ChildTable.vue";
import FieldLabel from "./FieldLabel.vue";
import LinkInput from "./LinkInput.vue";
import MultiLink from "./MultiLink.vue";
import MultiUserText from "./MultiUserText.vue";

const props = defineProps({
	field: { type: Object, required: true }, // trimmed Frappe docfield (office.get_record_meta)
	doc: { type: Object, default: () => ({}) }, // the record, for child-table depends_on
	childFields: { type: Array, default: () => [] },
	readOnly: { type: Boolean, default: false },
	required: { type: Boolean, default: false },
});
const model = defineModel({ default: null });

const NUMBER = ["Int", "Float", "Currency", "Percent"];
const TEXT = ["Small Text", "Text", "Long Text"];
const CODE = ["Code", "Text Editor", "HTML Editor", "Markdown Editor", "JSON"];
const isList = computed(() => ["Table", "Table MultiSelect"].includes(props.field.fieldtype));
// a text field listing users (options "User"), e.g. an interview slot's verifiers
const isMultiUser = computed(() => props.field.fieldtype === "Small Text" && props.field.options === "User");
const isFile = computed(() => ["Attach", "Attach Image"].includes(props.field.fieldtype));
const isCode = computed(() => CODE.includes(props.field.fieldtype));
const inputType = computed(() => {
	const t = props.field.fieldtype;
	if (t === "Select") return "select";
	if (t === "Date") return "date";
	if (t === "Time") return "time";
	if (NUMBER.includes(t)) return "number";
	if (TEXT.includes(t) || CODE.includes(t)) return "textarea";
	return "text";
});
const selectOptions = computed(() =>
	props.field.fieldtype === "Select" ? String(props.field.options || "").split("\n").map((o) => ({ label: o || "—", value: o })) : undefined,
);
const shown = computed(() => display(props.field, model.value));
const fileHref = computed(() => (typeof model.value === "string" && model.value.startsWith("/") && !model.value.startsWith("//") ? model.value : ""));
const fileName = computed(() => decodeURIComponent(String(model.value || "").split("/").pop()));

function set(v) {
	if (NUMBER.includes(props.field.fieldtype)) model.value = v === "" || v === null ? null : Number(v);
	else model.value = v;
}

const pick = ref(null);
const uploading = ref(false);
const uploadError = ref("");
async function upload(e) {
	const file = e.target.files?.[0];
	e.target.value = "";
	if (!file) return;
	uploading.value = true;
	uploadError.value = "";
	try {
		model.value = await recordsApi.uploadFile(file);
	} catch (err) {
		uploadError.value = errorMessage(err);
	} finally {
		uploading.value = false;
	}
}
</script>
