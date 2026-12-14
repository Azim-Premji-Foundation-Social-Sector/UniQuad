<template>
	<!-- Edit one record: Save / Discard / Delete above its form. Used by every record page. -->
	<div class="space-y-4">
		<ErrorMessage v-if="state.error" :message="errorText" />
		<!-- loading: the save bar and the form's sections in grey -->
		<div v-if="state.loading" class="space-y-4">
			<div class="flex items-center justify-between gap-2 rounded-xl border border-outline-gray-2 bg-surface-base px-3 py-2 shadow-sm" aria-hidden="true">
				<Skeleton class="h-5 w-40" />
				<Skeleton class="h-7 w-20" />
			</div>
			<FormSkeleton carded :tabs="skeletonTabs" :sections="2" :fields="6" :notes="false" />
		</div>
		<template v-else-if="state.meta && state.doc">
			<div class="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-outline-gray-2 bg-surface-base/95 px-3 py-2 shadow-sm backdrop-blur">
				<div class="flex items-center gap-2 text-sm">
					<Badge v-if="readOnly" theme="gray" label="View only" />
					<Badge v-else-if="isNew" theme="blue" label="New" />
					<Badge v-else-if="dirty" theme="orange" label="Not saved" />
					<Badge v-else theme="green" label="Saved" />
					<span v-if="!isNew && state.doc.modified" class="hidden text-xs text-ink-gray-5 sm:inline">Last changed {{ fmtDT(state.doc.modified) }}</span>
				</div>
				<div class="flex flex-wrap gap-2">
					<slot name="actions" :doc="state.doc" :set="setValues" :dirty="dirty" />
					<Button v-if="canDelete" theme="red" variant="subtle" icon-left="lucide-trash-2" label="Delete" @click="askDelete" />
					<Button v-if="!readOnly && dirty && !isNew" label="Discard" @click="discard" />
					<Button v-if="!readOnly" variant="solid" icon-left="lucide-save" :label="isNew ? 'Create' : 'Save'" :loading="state.saving" :disabled="!dirty" @click="onSave" />
				</div>
			</div>
			<ErrorMessage v-if="saveError" :message="saveError" />
			<FormControl
				v-if="isNew && state.meta.autoname_prompt"
				v-model="state.doc.name"
				class="max-w-md"
				label="Name"
				required
				:description="namePrefix ? `Start the name with “${namePrefix}” so it shows in this list.` : ''"
			/>
			<RecordForm v-model="state.doc" v-model:tab="tab" :meta="state.meta" :read-only="readOnly" :is-new="isNew">
				<template v-for="(_, slot) in fieldSlots" :key="slot" #[slot]="p"><slot :name="slot" v-bind="p" /></template>
			</RecordForm>
		</template>
	</div>
</template>

<script setup>
import { Badge, Button, dialog, ErrorMessage, FormControl, Skeleton, toast } from "frappe-ui";
import { computed, ref, useSlots, watch } from "vue";
import { fmtDT } from "../../../shared/clat/format";
import { errorMessage } from "../../../shared/clat/notify";
import { useRecord } from "../../composables/useRecord";
import FormSkeleton from "../../../shared/clat/FormSkeleton.vue";
import RecordForm from "./RecordForm.vue";

const props = defineProps({
	recordKey: { type: String, required: true }, // office.RECORDS key
	name: { type: String, required: true }, // "new" for a new record
	prefill: { type: Object, default: () => ({}) },
	namePrefix: { type: String, default: "" },
	// Bump when the record changed elsewhere on the page (e.g. a document verified): the form
	// refreshes in place, unless it has unsaved edits.
	version: { type: [String, Number], default: "" },
	skeletonTabs: { type: Number, default: 0 }, // tab labels drawn while loading (the record's tab count)
});
const emit = defineEmits(["saved", "deleted"]);
const tab = defineModel("tab", { type: String, default: "" }); // the form tab (Tab Break fieldname)
const { state, isNew, dirty, load, save, remove, discard } = useRecord(props.recordKey, props.name, { prefill: props.prefill });
const slots = useSlots();
const fieldSlots = computed(() => Object.fromEntries(Object.keys(slots).filter((n) => n.startsWith("field-") || n.startsWith("section-")).map((n) => [n, true])));
watch(() => props.version, (v, old) => v && old && v !== old && !dirty.value && load({ quiet: true }));
defineExpose({ state, dirty });

const readOnly = computed(() => !state.meta?.can?.write || (isNew.value && !state.meta?.can?.create));
const canDelete = computed(() => !isNew.value && !!state.meta?.can?.delete);
const errorText = computed(() => errorMessage(state.error));
const saveError = ref("");

const setValues = (values) => Object.assign(state.doc, values);

async function onSave() {
	saveError.value = "";
	try {
		const name = await save();
		toast.success(isNew.value ? "Created" : "Saved");
		emit("saved", name);
	} catch (err) {
		saveError.value = errorMessage(err);
	}
}

function askDelete() {
	dialog.danger({
		title: "Delete this record?",
		message: `“${state.doc.name}” will be deleted. This can't be undone.`,
		confirmLabel: "Delete",
		onConfirm: async () => {
			await remove();
			toast.success("Deleted");
			emit("deleted");
		},
	});
}
</script>
