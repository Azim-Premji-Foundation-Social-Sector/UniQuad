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

defineProps({
	label: { type: String, default: "Upload" },
	variant: { type: String, default: "subtle" },
	loading: { type: Boolean, default: false },
});
const emit = defineEmits(["file"]);
const input = ref(null);
const accept = computed(() => portal.state.upload.types.map((t) => "." + t).join(","));

function picked(event) {
	const file = event.target.files[0];
	event.target.value = ""; // the same file can be picked again after a refusal
	if (!file) return;
	const problem = fileProblem(file, portal.state.upload);
	if (problem) return notify.error(problem);
	emit("file", file);
}
</script>
