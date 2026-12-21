<template>
	<li class="flex flex-col gap-3 py-4 sm:flex-row sm:items-start sm:justify-between">
		<div class="min-w-0 flex-1">
			<div class="flex flex-wrap items-center gap-2">
				<span class="text-base-medium text-ink-gray-9">{{ doc.document_type }}</span>
				<span v-if="doc.is_mandatory" class="text-ink-red-5" aria-label="required">*</span>
				<Badge :label="chip.label" :theme="chip.theme" />
			</div>
			<p v-if="doc.remarks" class="mt-1.5 rounded-3 bg-surface-red-1 px-2 py-1 text-p-sm text-ink-red-7">To fix: {{ doc.remarks }}</p>
			<p v-if="doc.guidance" class="mt-1 text-p-sm text-ink-gray-5">{{ doc.guidance }}</p>
			<p v-if="admitNote" class="mt-2 rounded-3 bg-surface-amber-1 px-2 py-1.5 text-p-sm text-ink-amber-8">
				If your CLAT Admit Card is not signed by the invigilator, kindly download
				<a class="underline" :href="fileLinks.admitCardUndertaking(portal.token)">this undertaking</a>, sign it and upload it<template v-if="hasUndertakingRow"> (under “Undertaking” in this list)</template>.
			</p>
		</div>
		<div class="flex shrink-0 flex-wrap gap-2">
			<!-- the blank Annexure-I, filled with the candidate's name and admit card number, to sign and upload -->
			<Button v-if="annexure" size="sm" icon-left="lucide-file-down" label="Download Annexure-I" :href="fileLinks.annexure(portal.token)" />
			<!-- the undertaking for an admit card not signed by the invigilator, filled the same way -->
			<Button v-if="admitUndertaking" size="sm" icon-left="lucide-file-down" label="Download undertaking" :href="fileLinks.admitCardUndertaking(portal.token)" />
			<Button v-if="doc.uploaded" size="sm" icon-left="lucide-eye" label="View" :href="viewUrl(false)" />
			<UploadButton v-if="canUpload" :pdf-only="doc.pdf_only" :label="uploadLabel" :variant="doc.uploaded ? 'subtle' : 'solid'" :loading="busy" @file="upload" />
		</div>
	</li>
</template>

<script setup>
import { Badge, Button } from "frappe-ui";
import { computed, ref } from "vue";
import { fileLinks } from "../../services/clat";
import { portal, uploadDocument } from "../../stores/portal";
import { notify } from "../../../shared/clat/notify";
import UploadButton from "./UploadButton.vue";

const props = defineProps({
	// { document_type, is_mandatory, uploaded, verification_status, remarks, guidance, can_upload, sent_back }
	doc: { type: Object, required: true },
});
const busy = ref(false);
const s = computed(() => portal.state);

const chip = computed(() => {
	const d = props.doc;
	if (d.verification_status === "Verified") return { label: "Verified", theme: "green" };
	if (d.verification_status === "Returned for Correction") return { label: "Returned for correction", theme: "red" };
	if (d.uploaded) return { label: "Uploaded", theme: "blue" };
	return d.is_mandatory ? { label: "Required", theme: "amber" } : { label: "Optional", theme: "gray" };
});
const canUpload = computed(() => s.value.editable && props.doc.can_upload);
const uploadLabel = computed(() => (s.value.corrections_only ? "Upload corrected copy" : props.doc.uploaded ? "Replace" : "Upload"));
const admitNote = computed(() => canUpload.value && /^CLAT Admit Card/.test(props.doc.document_type));
const hasUndertakingRow = computed(() => s.value.documents.some((d) => /^Undertaking: CLAT Admit Card/.test(d.document_type)));
const annexure = computed(() => /Annexure-I/.test(props.doc.document_type));
const admitUndertaking = computed(() => /^Undertaking: CLAT Admit Card/.test(props.doc.document_type));
const viewUrl = (download) => fileLinks.document(portal.token, props.doc.document_type, download);

async function upload(file) {
	busy.value = true;
	try {
		await uploadDocument(props.doc.document_type, file);
		notify.success("Uploaded.");
	} catch (err) {
		notify.error(err);
	} finally {
		busy.value = false;
	}
}
</script>
