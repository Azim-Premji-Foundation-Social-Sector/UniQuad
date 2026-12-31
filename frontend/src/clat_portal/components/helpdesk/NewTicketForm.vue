<template>
	<!-- Raise a ticket, as Helpdesk's "New Ticket": the candidate's details (read only, the office
	     sees them on the ticket), the topic, a subject, then the question in the message box -->
	<div class="space-y-4">
		<div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
			<FormControl v-for="[label, value] in details" :key="label" :label="label" :model-value="value || '-'" type="text" disabled />
		</div>
		<div class="grid gap-3 sm:grid-cols-3">
			<FormControl v-model="issue" type="select" label="Topic" :options="issueOptions" placeholder="What is your question about?" required />
			<FormControl v-model="subject" class="sm:col-span-2" type="text" label="Subject" :maxlength="140" required placeholder="A short title for your question" />
		</div>
		<div>
			<p class="mb-1.5 text-xs text-ink-gray-5">Your question <span class="text-ink-red-4" aria-hidden="true">*</span></p>
			<MessageBox
				v-model="description"
				v-model:files="files"
				:author="profile.candidate_name"
				label="Your question"
				placeholder="Describe your question. Add your rank or round if it helps."
				submit-label="Submit"
				:busy="busy"
				:max-files="maxFiles"
				:rows="7"
				@submit="submit"
			/>
		</div>
		<ErrorMessage v-if="error" :message="error" />
	</div>
</template>

<script setup>
import { ErrorMessage, FormControl } from "frappe-ui";
import { computed, ref } from "vue";
import { createTicket, portal } from "../../stores/portal";
import { errorMessage } from "../../../shared/clat/notify";
import MessageBox from "./MessageBox.vue";

const props = defineProps({
	issues: { type: Array, required: true },
	maxFiles: { type: Number, default: 3 },
});
const emit = defineEmits(["created"]);
const issue = ref("");
const subject = ref("");
const description = ref("");
const files = ref([]);
const busy = ref(false);
const error = ref("");
const issueOptions = computed(() => props.issues.map((i) => ({ label: i, value: i })));

const profile = computed(() => portal.state?.profile || {});
// what the server puts on the ticket (helpdesk.py create_ticket): name, admit card, mobile, email
const details = computed(() => [
	["Candidate name", profile.value.candidate_name],
	["CLAT admit card", profile.value.admit_card_number],
	["Programme", profile.value.programme_name],
	["CLAT rank", profile.value.clat_rank ? String(profile.value.clat_rank) : ""],
	["Email", profile.value.email],
	["Mobile", portal.state?.candidate?.mobile],
]);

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
