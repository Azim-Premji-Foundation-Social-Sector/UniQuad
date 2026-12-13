<template>
	<!-- A passbook on file (view link), or after submission an upload for a missing one -->
	<div class="flex flex-wrap items-center justify-between gap-2">
		<span class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">{{ label }}</span>
		<a v-if="url" :href="url" target="_blank" rel="noopener noreferrer" class="inline-flex min-h-10 items-center gap-1.5 text-sm-semibold text-sp-accent">
			<span class="lucide-file-text size-4" aria-hidden="true" />View {{ kind === "loan" ? "document" : "passbook" }}
		</a>
		<span v-else-if="onFile" class="inline-flex items-center gap-1.5 text-sm text-ink-gray-7"><span class="lucide-file-check size-4" aria-hidden="true" />On file</span>
		<template v-else-if="canUpload">
			<input ref="input" type="file" accept=".pdf,.jpg,.jpeg,.png" class="hidden" @change="upload" />
			<Button size="sm" icon-left="lucide-upload" :label="`Upload ${kind === 'loan' ? 'document' : 'passbook'}`" :loading="busy" @click="input.click()" />
		</template>
		<span v-else class="text-sm text-ink-gray-5">—</span>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { Button } from "frappe-ui";
import { homeApi } from "../../services/home";
import { notify } from "../../utils/notify";
import { passbookError } from "../../utils/home";

const props = defineProps({
	label: { type: String, required: true },
	// savings | loan
	kind: { type: String, required: true },
	url: { type: String, default: "" },
	onFile: { type: Boolean, default: false },
	canUpload: { type: Boolean, default: false },
});
const emit = defineEmits(["uploaded"]);

const input = ref(null);
const busy = ref(false);

async function upload(e) {
	const file = e.target.files?.[0];
	e.target.value = "";
	if (!file) return;
	const err = passbookError(file);
	if (err) return notify.error(err);
	busy.value = true;
	try {
		const fileUrl = await homeApi.uploadPrivateFile(file);
		await homeApi.uploadPassbook(props.kind, fileUrl);
		notify.success("Passbook uploaded successfully");
		emit("uploaded");
	} catch (error) {
		notify.error(error, "Failed to upload passbook");
	} finally {
		busy.value = false;
	}
}
</script>
