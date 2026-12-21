<template>
	<!-- Pick a file, check type and size here (the server checks again), then hand it on -->
	<span>
		<input ref="input" type="file" class="hidden" :accept="accept" @change="picked" />
		<Button :label="label" :variant="variant" icon-left="lucide-upload" :loading="loading" @click="input.click()" />
	</span>
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed, ref } from "vue";
import { portal } from "../../stores/portal";
import { fileProblem } from "../../../shared/clat/format";
import { notify } from "../../../shared/clat/notify";

const props = defineProps({
	label: { type: String, default: "Upload" },
	variant: { type: String, default: "subtle" },
	loading: { type: Boolean, default: false },
	pdfOnly: { type: Boolean, default: false }, // a document combined into one PDF
});
const emit = defineEmits(["file"]);
const input = ref(null);
const upload = computed(() => (props.pdfOnly ? { ...portal.state.upload, types: ["pdf"] } : portal.state.upload));
const accept = computed(() => upload.value.types.map((t) => "." + t).join(","));

function picked(event) {
	const file = event.target.files[0];
	event.target.value = ""; // the same file can be picked again after a refusal
	if (!file) return;
	const problem = fileProblem(file, upload.value);
	if (problem) return notify.error(problem);
	emit("file", file);
}
</script>
