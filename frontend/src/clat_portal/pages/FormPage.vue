<template>
	<SectionCard title="Application form">
		<p v-if="corrections" class="mb-4 text-p-sm text-ink-gray-6">
			Your details are already submitted and cannot be changed now. Only the documents sent back are open in the Documents step.
		</p>
		<div class="space-y-6">
			<template v-for="section in sections" :key="section.title">
				<div v-if="editable" class="border-t border-outline-gray-1 pt-4 first:border-t-0 first:pt-0">
					<h3 class="text-lg-semibold text-ink-gray-9">{{ section.title }}</h3>
					<p v-if="section.note" class="mt-1 text-p-sm text-ink-gray-5">{{ section.note }}</p>
					<p v-if="section.title === 'Personal details' && locked.size" class="mt-1 text-p-sm text-ink-gray-5">
						Greyed-out details come from your CLAT record and cannot be changed here. If any of them is wrong, write to the admissions office.
					</p>
					<div class="mt-3 grid gap-4 sm:grid-cols-2">
						<FormField
							v-for="field in visible(section.fields)"
							:key="field[0]"
							:field="field"
							:locked="locked.has(field[0])"
							@changed="onChanged"
						/>
					</div>
					<p v-if="section.disclaimer" class="mt-3 text-p-sm text-purple-700">{{ section.disclaimer }}</p>
				</div>
				<ReadOnlySection
					v-else
					:title="section.title"
					:fields="shownReadOnly(section.fields)"
					:values="s.candidate"
					:disclaimer="section.disclaimer"
				/>
			</template>
			<KarnatakaSchooling v-if="s.profile.is_karnataka_student" :editable="editable" />
		</div>
		<template v-if="editable" #actions>
			<Button label="Save draft" icon-left="lucide-save" :loading="saving" @click="saveDraft" />
			<span class="text-p-sm text-ink-gray-5">Next: upload your documents, then submit.</span>
		</template>
	</SectionCard>
	<StepFooter :next="editable ? 'documents' : ''" next-label="Next: Documents" />
</template>

<script setup>
import { Button } from "frappe-ui";
import { computed, nextTick, onMounted, ref } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import FormField from "../components/form/FormField.vue";
import KarnatakaSchooling from "../components/form/KarnatakaSchooling.vue";
import ReadOnlySection from "../components/form/ReadOnlySection.vue";
import { DOC_DRIVERS, formSchema } from "../config/schema";
import { lockedFields, portal, saveForm } from "../stores/portal";
import { guardianShown } from "../utils/formRules";
import { notify } from "../../shared/clat/notify";

const s = computed(() => portal.state);
// correction mode: the details are locked, only the documents sent back can change
const editable = computed(() => s.value.editable && !s.value.corrections_only);
const corrections = computed(() => s.value.editable && s.value.corrections_only);
const sections = computed(() => formSchema(s.value.profile));
const locked = computed(() => lockedFields());
const saving = ref(false);

const isGuardian = (f) => f[4] === "guardian";
const visible = (fields) => fields.filter((f) => !isGuardian(f) || guardianShown(portal.draft));
const shownReadOnly = (fields) => fields.filter((f) => !isGuardian(f) || s.value.candidate.parents_unavailable === "Yes" || s.value.candidate[f[0]]);

// sent here by Submit with problems: bring the first one into view
onMounted(async () => {
	await nextTick();
	document.querySelector("[data-error]")?.scrollIntoView({ behavior: "smooth", block: "center" });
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

// Class XII status / the LL.B. certificate decide the required documents: save at once so the
// Documents list follows (Appearing -> Declaration and Signed Undertaking instead of the marksheet)
async function onChanged(field) {
	if (!DOC_DRIVERS.includes(field)) return;
	try {
		await saveForm(false);
		notify.success("Saved. The Documents list now matches your answer.");
	} catch (err) {
		notify.error(err);
	}
}
</script>
