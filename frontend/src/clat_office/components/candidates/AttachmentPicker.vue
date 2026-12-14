<template>
	<!-- Files from the office's computer: each is uploaded (private) as soon as it is picked; the
	     parent gets the list of { file_url, name, size }. The server checks the limits again. -->
	<div>
		<div class="mb-1 flex flex-wrap items-center justify-between gap-2">
			<div class="text-xs text-ink-gray-5">Attachments <span class="text-ink-gray-4">(up to {{ maxFiles }} files, {{ maxMb }} MB in all)</span></div>
			<input ref="input" type="file" multiple class="hidden" @change="picked" />
			<Button size="sm" icon-left="lucide-paperclip" label="Attach files" :loading="uploading" :disabled="disabled || files.length >= maxFiles" @click="input.click()" />
		</div>
		<ul v-if="files.length" class="divide-y divide-outline-gray-1 rounded-4 border border-outline-gray-2">
			<li v-for="(f, i) in files" :key="f.file_url" class="flex items-center gap-2 px-3 py-1.5 text-sm">
				<span class="lucide-file size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate text-ink-gray-8" :title="f.name">{{ f.name }}</span>
				<span class="shrink-0 tabular-nums text-ink-gray-5">{{ size(f.size) }}</span>
				<Button size="sm" variant="ghost" icon="lucide-x" :aria-label="`Remove ${f.name}`" :disabled="disabled" @click="remove(i)" />
			</li>
		</ul>
		<p v-else class="text-p-sm text-ink-gray-4">No files attached.</p>
		<ErrorMessage v-if="error" class="mt-1" :message="error" />
	</div>
</template>

<script setup>
import { Button, ErrorMessage } from "frappe-ui";
import { computed, ref } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { officeApi } from "../../services/office";

const props = defineProps({
	maxFiles: { type: Number, default: 5 },
	maxMb: { type: Number, default: 10 },
	disabled: { type: Boolean, default: false },
});
const files = defineModel({ type: Array, default: () => [] });
const input = ref(null);
const uploading = ref(false);
const error = ref("");
const total = computed(() => files.value.reduce((s, f) => s + f.size, 0));

const size = (b) => (b >= 1024 * 1024 ? `${(b / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

async function picked(event) {
	const chosen = [...event.target.files];
	event.target.value = ""; // the same file can be picked again after removing it
	error.value = "";
	if (!chosen.length) return;
	if (files.value.length + chosen.length > props.maxFiles) {
		error.value = `Attach at most ${props.maxFiles} files.`;
		return;
	}
	const adding = chosen.reduce((s, f) => s + f.size, 0);
	if (total.value + adding > props.maxMb * 1024 * 1024) {
		error.value = `The attachments together must be smaller than ${props.maxMb} MB.`;
		return;
	}
	uploading.value = true;
	try {
		// one by one: the files uploaded before a failure stay in the list
		for (const file of chosen) {
			if (!file.size) throw new Error(`${file.name} is empty.`);
			const url = await officeApi.uploadAttachment(file);
			if (!files.value.some((f) => f.file_url === url)) files.value = [...files.value, { file_url: url, name: file.name, size: file.size }];
		}
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		uploading.value = false;
	}
}
function remove(i) {
	files.value = files.value.filter((_, j) => j !== i);
}
</script>
