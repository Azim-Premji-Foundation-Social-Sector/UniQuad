<template>
	<!-- Helpdesk's message box: who is writing, the text, then attach + send in one bordered box.
	     Plain text only: the server escapes it (helpdesk.py _as_html). -->
	<form class="rounded-6 border border-outline-gray-2 bg-surface-base focus-within:border-outline-gray-4" @submit.prevent="submit">
		<div class="flex items-center gap-2 px-3 pt-3">
			<Avatar :label="author || '?'" size="sm" />
			<span class="truncate text-base font-medium text-ink-gray-8">{{ author }}</span>
		</div>
		<label :for="id" class="sr-only">{{ label }}</label>
		<textarea
			:id="id"
			v-model="text"
			:rows="rows"
			:maxlength="maxLength"
			:placeholder="placeholder"
			:disabled="busy"
			class="block w-full resize-y border-0 bg-transparent px-3 py-2 text-p-base text-ink-gray-9 placeholder:text-ink-gray-4 focus:ring-0"
		/>
		<div class="flex flex-wrap items-end justify-between gap-2 px-2 pb-2">
			<FilePicker v-model="files" class="min-w-0 flex-1" :max="maxFiles" :disabled="busy" compact />
			<div class="flex items-center gap-2">
				<span v-if="text.length > maxLength * 0.9" class="text-xs text-ink-gray-5">{{ text.length }}/{{ maxLength }}</span>
				<Button type="submit" variant="solid" :label="submitLabel" :loading="busy" :disabled="!text.trim()" />
			</div>
		</div>
	</form>
</template>

<script setup>
import { Avatar, Button } from "frappe-ui";
import FilePicker from "./FilePicker.vue";

defineProps({
	author: { type: String, default: "" },
	label: { type: String, default: "Message" },
	placeholder: { type: String, default: "" },
	submitLabel: { type: String, default: "Submit" },
	busy: { type: Boolean, default: false },
	maxFiles: { type: Number, default: 3 },
	maxLength: { type: Number, default: 5000 },
	rows: { type: Number, default: 5 },
});
const emit = defineEmits(["submit"]);
const text = defineModel({ type: String, default: "" });
const files = defineModel("files", { type: Array, default: () => [] });
const id = `hd-msg-${Math.random().toString(36).slice(2, 8)}`;

function submit() {
	if (text.value.trim()) emit("submit");
}
</script>
