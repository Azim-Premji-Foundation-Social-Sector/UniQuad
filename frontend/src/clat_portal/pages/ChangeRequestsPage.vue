<template>
	<!-- /clat-admission/change-requests: ask to change a field given by the Consortium (greyed out on
	     the form). The Admissions Office approves (the field opens) or rejects (with a reason). -->
	<SectionCard title="Change requests" description="Some details come from your CLAT record and are greyed out on the form. Ask here to change one.">
		<template v-if="fc">
			<!-- a new request -->
			<div v-if="askable.length && fc.can_request" class="rounded-7 border border-outline-gray-2 bg-surface-gray-1 p-4">
				<h3 class="mb-3 text-base-semibold text-ink-gray-9">Ask to change a field</h3>
				<div class="clat-form grid gap-x-10 gap-y-5 sm:grid-cols-2">
					<FormControl v-model="field" type="select" label="Field" :options="askable.map((f) => ({ label: f.label, value: f.field }))" placeholder="Select..." required />
					<FormControl :model-value="current" label="Value now" disabled />
					<FormControl
						v-model="reason"
						class="sm:col-span-2"
						type="textarea"
						:rows="3"
						label="Why does it need to change?"
						placeholder="For example: my mobile number has changed to …, or the gender in the CLAT record is wrong."
						:maxlength="1000"
						required
					/>
				</div>
				<ErrorMessage v-if="error" class="mt-3" :message="error" />
				<div class="mt-3 flex justify-end">
					<Button variant="solid" icon-left="lucide-send" label="Send request" :loading="sending" :disabled="!field || reason.trim().length < 10" @click="send" />
				</div>
				<p class="mt-2 text-p-sm text-ink-gray-5">If the Admissions Office approves, the field opens on your Application Form so you can change it.</p>
			</div>
			<Alert v-else-if="!fc.can_request && fc.fields.length" theme="amber" title="The form is closed, so a field can't be changed now. Please write to the Admissions Office (Helpdesk)." />

			<!-- the candidate's requests -->
			<h3 class="mb-2 mt-6 text-base-semibold text-ink-gray-9">Your requests</h3>
			<ul v-if="fc.requests.length" class="divide-y divide-outline-gray-1 rounded-7 border border-outline-gray-2">
				<li v-for="r in fc.requests" :key="r.name" class="space-y-1 px-3 py-3">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<p class="text-base-medium text-ink-gray-9">{{ r.label }}<span v-if="r.current_value" class="text-ink-gray-5"> · was {{ r.current_value }}</span></p>
						<Badge :theme="THEMES[r.status]" :label="r.status === 'Pending' ? 'Waiting for decision' : r.status" />
					</div>
					<p class="text-p-sm text-ink-gray-6">{{ r.reason }}</p>
					<p class="text-sm text-ink-gray-5">Asked {{ fmtDT(r.requested_on) }}<template v-if="r.decided_on"> · decided {{ fmtDT(r.decided_on) }}</template></p>
					<p v-if="r.status === 'Approved'" class="text-p-sm text-ink-green-4">
						Approved{{ r.decision_note ? `: ${r.decision_note}` : "" }}. Change it on your
						<RouterLink :to="{ name: 'form' }" class="font-medium underline">Application Form</RouterLink> and save.
					</p>
					<p v-else-if="r.status === 'Rejected'" class="text-p-sm text-ink-red-4">Not approved: {{ r.decision_note }}</p>
				</li>
			</ul>
			<p v-else class="rounded-7 border border-dashed border-outline-gray-2 px-3 py-6 text-center text-p-sm text-ink-gray-5">You have not asked for any changes.</p>
		</template>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Alert, Badge, Button, ErrorMessage, FormControl, toast } from "frappe-ui";
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import { portal, requestFieldChange } from "../stores/portal";
import { fmtDT } from "../../shared/clat/format";
import { errorMessage } from "../../shared/clat/notify";

const THEMES = { Pending: "orange", Approved: "green", Rejected: "red" };

const route = useRoute();
const fc = computed(() => portal.state?.field_changes);
// locked fields without a request waiting
const askable = computed(() => (fc.value?.fields || []).filter((f) => !f.pending));
const field = ref(askable.value.some((f) => f.field === route.query.field) ? route.query.field : "");
const current = computed(() => (field.value ? String(portal.state?.candidate?.[field.value] ?? "") : ""));
const reason = ref("");
const sending = ref(false);
const error = ref("");

async function send() {
	error.value = "";
	sending.value = true;
	try {
		await requestFieldChange(field.value, reason.value.trim());
		toast.success("Request sent to the Admissions Office");
		field.value = "";
		reason.value = "";
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		sending.value = false;
	}
}
</script>
