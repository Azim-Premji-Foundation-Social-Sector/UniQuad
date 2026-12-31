<template>
	<!-- One undertaking (Residence Life, Anti-Ragging ...): download the form, sign, upload; or agree online -->
	<div class="rounded-5 border border-outline-gray-1 p-4">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<h3 class="text-lg-semibold text-ink-gray-9">{{ u.title }}<span v-if="!u.mandatory" class="text-ink-gray-5"> (optional)</span></h3>
			<Badge :theme="chip.theme" :label="chip.label" />
		</div>
		<Alert v-if="u.remarks" class="mt-3" theme="red" :title="`Returned: ${u.remarks}`" />
		<p v-if="u.text" class="mt-3 whitespace-pre-wrap text-p-base text-ink-gray-8">{{ u.text }}</p>
		<Button v-if="u.has_template" class="mt-3" size="sm" icon-left="lucide-download" label="Download the form" :href="templateUrl" />
		<p v-if="u.submitted_on" class="mt-2 text-p-sm text-ink-gray-5">Last submitted {{ fmtDT(u.submitted_on) }}</p>
		<template v-if="!done">
			<FormControl v-if="u.accept" v-model="agree" class="mt-3" type="checkbox" label="I have read and agree to this undertaking." />
			<div v-if="u.upload" class="mt-3 flex flex-wrap items-center gap-2">
				<UploadButton :label="file ? 'Choose another file' : u.file_name ? 'Replace signed copy' : 'Choose signed copy'" @file="file = $event" />
				<span class="text-p-sm text-ink-gray-6">{{ file ? file.name : u.file_name ? `Uploaded: ${u.file_name}` : "Upload the signed copy." }}</span>
			</div>
			<Button class="mt-3" variant="solid" :label="u.status === 'Pending' ? 'Submit' : 'Submit again'" :loading="busy" @click="submit" />
		</template>
	</div>
</template>

<script setup>
import { Alert, Badge, Button, FormControl } from "frappe-ui";
import { computed, ref } from "vue";
import { fileLinks } from "../../services/clat";
import { portal, submitUndertaking } from "../../stores/portal";
import { fmtDT } from "../../../shared/clat/format";
import { notify } from "../../../shared/clat/notify";
import UploadButton from "./UploadButton.vue";

const props = defineProps({
	// { name, title, mandatory, status, remarks, text, has_template, accept, accepted, upload, file_name, submitted_on }
	u: { type: Object, required: true },
});
const agree = ref(!!props.u.accepted);
const file = ref(null);
const busy = ref(false);
const done = computed(() => props.u.status === "Accepted");
const chip = computed(() => ({
	Pending: { theme: "amber", label: "Pending" },
	Submitted: { theme: "blue", label: "Submitted, to be checked" },
	Accepted: { theme: "green", label: "Accepted" },
	Returned: { theme: "red", label: "Returned" },
})[props.u.status] || { theme: "gray", label: props.u.status });
const templateUrl = computed(() => fileLinks.undertakingForm(portal.token, props.u.name));

async function submit() {
	if (props.u.accept && !agree.value) return notify.error("Tick the box to agree to the undertaking.");
	if (props.u.upload && !file.value) return notify.error("Choose the signed copy to upload.");
	busy.value = true;
	try {
		await submitUndertaking(props.u.name, agree.value, props.u.upload ? file.value : null);
		file.value = null;
		notify.success("Submitted.");
	} catch (err) {
		notify.error(err);
	} finally {
		busy.value = false;
	}
}
</script>
