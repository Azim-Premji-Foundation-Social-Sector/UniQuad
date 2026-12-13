<template>
	<SectionCard v-if="s.corrections_only" title="Submit Corrected Documents">
		<Progress :value="pct" size="md" :label="`${fixed} of ${sentBack.length} documents corrected`" />
		<Alert v-if="left.length" class="mt-4" theme="amber" title="Still to re-upload" :description="left.join(', ')" />
		<template #actions>
			<Button variant="solid" label="Submit Corrected Documents" icon-left="lucide-send" :disabled="left.length > 0" :loading="busy" @click="submit" />
		</template>
	</SectionCard>

	<SectionCard v-else title="Declarations and submission">
		<template v-if="s.editable">
			<Progress :value="pct" size="md" :label="`${done} of ${required.length} required documents uploaded`" />
			<Alert v-if="missing.length" class="mt-4" theme="amber" title="Still to upload" :description="missing.join(', ')" />
		</template>
		<div class="mt-4 space-y-3">
			<div v-for="[f, text] in DECLARATIONS" :key="f" class="rounded-4 p-2" :class="portal.errors[f] ? 'bg-surface-red-1' : ''">
				<FormControl v-model="portal.draft[f]" type="checkbox" :label="text" :disabled="!s.editable" @update:model-value="delete portal.errors[f]" />
				<ErrorMessage v-if="portal.errors[f]" class="ml-6 mt-1" :message="portal.errors[f]" />
			</div>
		</div>
		<p v-if="!s.editable" class="mt-4 text-p-sm text-ink-gray-5">
			{{ s.profile.form_submitted_on ? `Submitted on ${fmtDT(s.profile.form_submitted_on)}.` : "The form is closed for changes." }}
		</p>
		<template v-if="s.editable" #actions>
			<Button label="Save draft" icon-left="lucide-save" :loading="saving" @click="saveDraft" />
			<Button
				variant="solid"
				icon-left="lucide-send"
				:label="s.profile.status === 'Returned for Correction' ? 'Submit Corrected Documents' : 'Submit form'"
				:disabled="missing.length > 0"
				:tooltip="missing.length ? 'Upload all required documents first' : undefined"
				:loading="busy"
				@click="submit"
			/>
		</template>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Alert, Button, dialog, ErrorMessage, FormControl, Progress } from "frappe-ui";
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import { defaultTab } from "../composables/useTabs";
import { DECLARATIONS, formSchema } from "../config/schema";
import { lockedFields, portal, saveForm } from "../stores/portal";
import { fmtDT } from "../../shared/clat/format";
import { validateSubmission } from "../utils/formRules";
import { notify } from "../../shared/clat/notify";

const router = useRouter();
const s = computed(() => portal.state);
const busy = ref(false);
const saving = ref(false);

const required = computed(() => s.value.documents.filter((d) => d.is_mandatory));
const done = computed(() => required.value.filter((d) => d.uploaded).length);
const missing = computed(() => required.value.filter((d) => !d.uploaded).map((d) => d.document_type));
const sentBack = computed(() => s.value.documents.filter((d) => d.sent_back));
const isFixed = (d) => d.uploaded && d.verification_status !== "Returned for Correction";
const fixed = computed(() => sentBack.value.filter(isFixed).length);
const left = computed(() => sentBack.value.filter((d) => !isFixed(d)).map((d) => d.document_type));
const pct = computed(() => {
	const [n, of] = s.value.corrections_only ? [fixed.value, sentBack.value.length] : [done.value, required.value.length];
	return of ? Math.round((100 * n) / of) : 100;
});

async function saveDraft() {
	saving.value = true;
	try {
		await saveForm(false);
		notify.success("Saved.");
	} catch (err) {
		notify.error(err);
	} finally {
		saving.value = false;
	}
}

function submit() {
	// correction mode has no fields to fill: every document sent back must be re-uploaded
	if (!s.value.corrections_only) {
		const { errors, count } = validateSubmission(s.value, portal.draft, lockedFields());
		if (count) {
			portal.errors = errors;
			notify.error(`Please complete the ${count} highlighted field${count > 1 ? "s" : ""}.`);
			// the first problem may sit on the form: open it there
			const formFields = new Set(formSchema(s.value.profile).flatMap((x) => x.fields.map((f) => f[0])).concat("schooling"));
			if (Object.keys(errors).some((f) => formFields.has(f))) router.push({ name: "form" });
			return;
		}
	}
	dialog.confirm({
		title: s.value.corrections_only ? "Submit the corrected documents?" : "Submit the form?",
		message: "Please check that all documents are uploaded. You cannot change the form after submitting.",
		confirmLabel: "Submit",
		onConfirm: async () => {
			busy.value = true;
			try {
				await saveForm(true);
				notify.success("Submitted. Thank you!");
				router.push({ name: defaultTab(portal.state) });
			} finally {
				busy.value = false;
			}
		},
	});
}
</script>
