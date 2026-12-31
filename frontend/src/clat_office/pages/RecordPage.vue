<template>
	<!-- One record of any office type (new or existing): the full form with Save / Delete -->
	<div>
		<PageHeader :title="name === 'new' ? `New ${section.singular}` : name" :crumbs="[{ label: section.label, to: back }, { label: name === 'new' ? 'New' : name }]" />
		<MailTemplateEditor v-if="recordKey === 'mail-templates' && name !== 'new'" :name="name" />
		<RecordEditor
			v-else
			:record-key="recordKey"
			:name="name"
			:name-prefix="section.namePrefix || ''"
			:prefill="name === 'new' && section.namePrefix ? { name: section.namePrefix } : {}"
			:key="refreshKey"
			@saved="onSaved"
			@deleted="onDeleted"
		>
			<template v-if="recordKey === 'offline-payments'" #actions="{ doc, dirty }">
				<OfflinePaymentActions v-if="doc" :doc="doc" :dirty="dirty" :can-write="can('write')" @changed="refreshKey++" />
			</template>
			<!-- Programmes: the Fee Structure log opens from the save bar -->
			<template v-else-if="recordKey === 'programmes' && name !== 'new'" #actions>
				<FeeStructureLog :programme="name" />
			</template>
			<!-- Offline payments: tick what the transfer pays for, with the amounts filled in -->
			<template v-if="recordKey === 'offline-payments'" #field-fee_components="{ doc, editable }">
				<FeeComponentsTable :doc="doc" :can-edit="editable" />
			</template>
		</RecordEditor>
	</div>
</template>

<script setup>
import PageHeader from "../components/layout/PageHeader.vue";
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import RecordEditor from "../components/records/RecordEditor.vue";
import { sectionFor } from "../config/sections";
import FeeComponentsTable from "../components/candidate/FeeComponentsTable.vue";
import OfflinePaymentActions from "../components/candidate/OfflinePaymentActions.vue";
import MailTemplateEditor from "../components/mail/MailTemplateEditor.vue";
import FeeStructureLog from "../components/programme/FeeStructureLog.vue";
import { can, loadBoot } from "../stores/session";

const props = defineProps({
	recordKey: { type: String, required: true },
	name: { type: String, required: true },
});
const router = useRouter();
const refreshKey = ref(0);
const section = computed(() => sectionFor(props.recordKey));
const back = computed(() => section.value.route || { name: "records", params: { recordKey: props.recordKey } });

function onDeleted() {
	if (["rounds", "programmes"].includes(props.recordKey)) loadBoot();
	router.push(back.value);
}
function onSaved(saved) {
	if (["rounds", "programmes"].includes(props.recordKey)) loadBoot(); // round / programme pickers list the new one
	if (props.name !== "new" || !saved) return;
	const detail = section.value.detail;
	router.replace(detail ? { name: detail, params: { name: saved } } : { name: "record", params: { recordKey: props.recordKey, name: saved } });
}
</script>
