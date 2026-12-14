<template>
	<!-- Raise a ticket: what it is about, a subject, the question and optional files -->
	<form class="space-y-3" @submit.prevent="submit">
		<FormControl v-model="issue" type="select" label="What is your question about?" :options="issueOptions" placeholder="Select..." required />
		<FormControl v-model="subject" type="text" label="Subject" :maxlength="140" required placeholder="A short title for your question" />
		<FormControl v-model="description" type="textarea" label="Your question" :rows="6" :maxlength="5000" required placeholder="Describe your question. Add your rank or round if it helps." />
		<FilePicker v-model="files" :max="maxFiles" :disabled="busy" />
		<ErrorMessage v-if="error" :message="error" />
		<div class="flex flex-wrap gap-2">
			<Button type="submit" variant="solid" icon-left="lucide-send" label="Raise ticket" :loading="busy" />
			<Button label="Cancel" :disabled="busy" @click="emit('cancel')" />
		</div>
	</form>
</template>

<script setup>
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { computed, ref } from "vue";
import { createTicket } from "../../stores/portal";
import { errorMessage } from "../../../shared/clat/notify";
import FilePicker from "./FilePicker.vue";

const props = defineProps({
	issues: { type: Array, required: true },
	maxFiles: { type: Number, default: 3 },
});
const emit = defineEmits(["created", "cancel"]);
const issue = ref("");
const subject = ref("");
const description = ref("");
const files = ref([]);
const busy = ref(false);
const error = ref("");
const issueOptions = computed(() => props.issues.map((i) => ({ label: i, value: i })));

async function submit() {
	error.value = "";
	if (!issue.value || !subject.value.trim() || !description.value.trim()) {
		error.value = "Please choose a topic and fill in the subject and your question.";
		return;
	}
	busy.value = true;
	try {
		const res = await createTicket({ issue: issue.value, subject: subject.value.trim(), description: description.value.trim() }, files.value);
		emit("created", res.ticket);
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}
</script>
