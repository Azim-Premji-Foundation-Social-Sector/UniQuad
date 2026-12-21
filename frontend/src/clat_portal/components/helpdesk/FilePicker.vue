<template>
	<!-- Files to send with a Helpdesk message: checked here (type, size, count), again on the server -->
	<div>
		<input ref="input" type="file" multiple class="hidden" :accept="accept" @change="picked" />
		<div class="flex flex-wrap items-center gap-2">
			<!-- compact: Helpdesk's paperclip in the message box -->
			<Button v-if="compact" variant="ghost" icon="lucide-paperclip" aria-label="Attach files" :title="hint" :disabled="disabled || files.length >= max" @click="input.click()" />
			<Button v-else size="sm" icon-left="lucide-paperclip" label="Attach files" :disabled="disabled || files.length >= max" @click="input.click()" />
			<span class="text-xs text-ink-gray-5" :class="{ 'hidden sm:inline': compact }">{{ hint }}</span>
		</div>
		<ul v-if="files.length" class="mt-2 space-y-1">
			<li v-for="(f, i) in files" :key="`${f.name}-${i}`" class="flex items-center gap-2 rounded-4 bg-surface-gray-1 px-2 py-1 text-sm">
				<span class="lucide-file size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate">{{ f.name }}</span>
				<Button size="sm" variant="ghost" icon="lucide-x" :aria-label="`Remove ${f.name}`" :disabled="disabled" @click="files = files.filter((_, j) => j !== i)" />
			</li>
		</ul>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed, ref } from "vue";
import { portal } from "../../stores/portal";
import { fileProblem } from "../../../shared/clat/format";
import { notify } from "../../../shared/clat/notify";

const props = defineProps({
	max: { type: Number, default: 3 },
	disabled: { type: Boolean, default: false },
	compact: { type: Boolean, default: false },
});
const files = defineModel({ type: Array, default: () => [] });
const input = ref(null);
const upload = computed(() => portal.state.upload);
const accept = computed(() => upload.value.types.map((t) => "." + t).join(","));
const types = computed(() => upload.value.types.join(", ").toUpperCase());
const hint = computed(() => `Up to ${props.max} files: ${types.value}, ${upload.value.max_mb} MB each`);

function picked(event) {
	const chosen = [...event.target.files];
	event.target.value = ""; // the same file can be picked again after a refusal
	if (files.value.length + chosen.length > props.max) return notify.error(`You can attach up to ${props.max} files.`);
	for (const f of chosen) {
		const problem = fileProblem(f, upload.value);
		if (problem) return notify.error(`${f.name}: ${problem}`);
	}
	files.value = [...files.value, ...chosen];
}
</script>
