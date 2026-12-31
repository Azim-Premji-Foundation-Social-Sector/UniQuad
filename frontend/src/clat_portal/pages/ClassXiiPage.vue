<template>
	<SectionCard title="Class XII marksheet">
		<p class="text-p-base text-ink-gray-8">
			You were admitted on the Annexure-I declaration. Upload your Class XII marksheet and certificate by {{ fmtDate(s.round.class_xii_deadline) }}.
		</p>
		<Alert v-if="s.xii_uploaded" class="mt-4" theme="green" title="Uploaded. The Admissions Office will verify it." />
		<template #actions>
			<template v-if="s.xii_uploaded">
				<Button icon-left="lucide-eye" label="View" :href="url(false)" />
				<Button icon-left="lucide-download" label="Download" :href="url(true)" />
			</template>
			<UploadButton :label="s.xii_uploaded ? 'Replace marksheet' : 'Upload marksheet'" :variant="s.xii_uploaded ? 'subtle' : 'solid'" :loading="busy" @file="upload" />
		</template>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Alert, Button } from "frappe-ui";
import { computed, ref } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import UploadButton from "../components/documents/UploadButton.vue";
import { fileLinks } from "../services/clat";
import { portal, uploadDocument } from "../stores/portal";
import { fmtDate } from "../../shared/clat/format";
import { notify } from "../../shared/clat/notify";

const XII = "__class_xii_final__"; // the portal's name for the final marksheet upload
const s = computed(() => portal.state);
const busy = ref(false);
const url = (download) => fileLinks.document(portal.token, XII, download);

async function upload(file) {
	busy.value = true;
	try {
		await uploadDocument(XII, file);
		notify.success("Uploaded.");
	} catch (err) {
		notify.error(err);
	} finally {
		busy.value = false;
	}
}
</script>
