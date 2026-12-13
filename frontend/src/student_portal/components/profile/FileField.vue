<template>
	<!-- A labelled file picker (one file) with its hint and the chosen file's name -->
	<div class="min-w-0">
		<span class="mb-1.5 block text-xs text-ink-gray-5">{{ label }}</span>
		<div class="flex flex-wrap items-center gap-2">
			<input ref="input" type="file" :accept="accept" class="hidden" @change="pick" />
			<Button size="sm" icon-left="lucide-paperclip" :label="modelValue ? 'Change file' : 'Choose file'" @click="input.click()" />
			<span v-if="modelValue" class="flex min-w-0 items-center gap-1 text-sm text-ink-gray-8">
				<span class="truncate">{{ modelValue.name }}</span>
				<button type="button" class="flex size-8 shrink-0 items-center justify-center rounded-full text-ink-gray-5 hover:bg-surface-gray-2" aria-label="Remove file" @click="clear">
					<span class="lucide-x size-4" aria-hidden="true" />
				</button>
			</span>
		</div>
		<p v-if="hint" class="mt-1 text-p-xs text-ink-gray-5">{{ hint }}</p>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { Button } from "frappe-ui";

defineProps({
	label: { type: String, required: true },
	hint: { type: String, default: "" },
	accept: { type: String, default: ".pdf,.jpg,.jpeg,.png" },
});
const modelValue = defineModel({ type: Object, default: null });
const input = ref(null);

function pick(e) {
	modelValue.value = e.target.files?.[0] || null;
}
function clear() {
	modelValue.value = null;
	if (input.value) input.value.value = "";
}
</script>
