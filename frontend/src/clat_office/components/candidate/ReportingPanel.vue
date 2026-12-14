<template>
	<!-- Reporting Day (status Fee Paid): tick each original seen, record who came, confirm admission -->
	<SectionCard title="Reporting Day" icon="lucide-clipboard-check" description="Tick the original of every document you have seen. Admission is confirmed when you save.">
		<div class="space-y-1">
			<FormControl v-for="d in uploaded" :key="d.name" v-model="seen[d.name]" type="checkbox" :label="`${d.document_type}${d.is_mandatory ? ' *' : ''}`" />
		</div>
		<div class="mt-4 grid gap-3 sm:grid-cols-3">
			<FormControl v-model="form.parent_accompanied" type="checkbox" label="Came with a parent / guardian" />
			<FormControl v-model="form.parent_name" label="Parent / guardian name" />
			<FormControl v-model="form.parent_relation" type="select" label="Relation" :options="['Father', 'Mother', 'Guardian']" />
		</div>
		<FormControl v-model="form.remarks" class="mt-3" type="textarea" label="Remarks" />
		<ErrorMessage v-if="error" class="mt-3" :message="error" />
		<template #actions>
			<Button variant="solid" icon-left="lucide-badge-check" label="Confirm admission" :loading="record.busy === 'action_mark_reported'" @click="save" />
		</template>
	</SectionCard>
</template>

<script setup>
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { computed, reactive, ref } from "vue";
import SectionCard from "../common/SectionCard.vue";
import { errorMessage } from "../../../shared/clat/notify";

const props = defineProps({ record: { type: Object, required: true } }); // useCandidate()
const uploaded = computed(() => props.record.doc.documents.filter((d) => d.file));
const seen = reactive({});
const form = reactive({ parent_accompanied: false, parent_name: "", parent_relation: "", remarks: "" });
const error = ref("");

async function save() {
	error.value = "";
	try {
		await props.record.run("action_mark_reported", {
			originals_verified: 1,
			documents: uploaded.value.filter((d) => seen[d.name]).map((d) => d.name),
			parent_accompanied: form.parent_accompanied ? 1 : 0,
			parent_name: form.parent_name,
			parent_relation: form.parent_relation,
			remarks: form.remarks,
		}, "Reported: admission confirmed.");
	} catch (err) {
		error.value = errorMessage(err);
	}
}
</script>
