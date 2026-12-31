<template>
	<SectionCard title="Bank Details" icon="lucide-landmark">
		<template v-if="!bank.submitted" #actions>
			<Button size="sm" icon-left="lucide-pencil" :label="`${bank.savings_account_number ? 'Update' : 'Add'} Bank Details`" @click="editing = true" />
		</template>
		<div class="space-y-4">
			<p class="flex items-start gap-2 rounded-4 px-3 py-2 text-p-sm" :class="bank.submitted ? 'bg-surface-gray-1 text-ink-gray-7' : 'bg-sp-info-soft text-sp-info'">
				<span :class="[bank.submitted ? 'lucide-lock' : 'lucide-info', 'mt-0.5 size-4 shrink-0']" aria-hidden="true" />
				<span v-if="bank.submitted">Submitted{{ bank.submitted_on ? ` on ${bank.submitted_on}` : "" }}. To make changes, please contact the administration office.</span>
				<span v-else>Savings bank account details are mandatory. You can submit them <strong>only once</strong>; please verify before saving.</span>
			</p>

			<div>
				<h3 class="mb-2 text-sm-semibold text-ink-gray-8">Savings Bank Account</h3>
				<InfoList :fields="savings" />
				<PassbookRow class="mt-3" label="Passbook" kind="savings" :url="bank.savings_passbook_url" :on-file="bank.has_savings_passbook" :can-upload="bank.submitted" @uploaded="$emit('changed')" />
			</div>

			<div class="border-t border-sp-border pt-4">
				<h3 class="mb-2 text-sm-semibold text-ink-gray-8">Education Loan</h3>
				<InfoList :fields="loan" />
				<PassbookRow
					v-if="bank.availed_education_loan === 'Yes'"
					class="mt-3"
					label="Loan Passbook / Statement"
					kind="loan"
					:url="bank.loan_passbook_url"
					:on-file="bank.has_loan_passbook"
					:can-upload="bank.submitted"
					@uploaded="$emit('changed')"
				/>
			</div>
		</div>
		<BankDetailsDialog v-if="!bank.submitted" v-model:open="editing" :prefill="bank.prefill" @submitted="$emit('changed')" />
	</SectionCard>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import InfoList from "./InfoList.vue";
import PassbookRow from "./PassbookRow.vue";
import BankDetailsDialog from "./BankDetailsDialog.vue";

const props = defineProps({
	// get_profile bank: masked values, submitted flags, passbook links, prefill (while editable)
	bank: { type: Object, required: true },
});
defineEmits(["changed"]);

const editing = ref(false);
const b = computed(() => props.bank);
const savings = computed(() => [
	{ label: "Account Number", value: b.value.savings_account_number },
	{ label: "Account Holder", value: b.value.savings_account_holder_name },
	{ label: "Bank", value: b.value.savings_bank_name },
	{ label: "Branch", value: b.value.savings_branch_name },
	{ label: "IFSC Code", value: b.value.savings_ifsc_code },
]);
const loan = computed(() => {
	const out = [{ label: "Availed Education Loan?", value: b.value.availed_education_loan }];
	if (b.value.availed_education_loan !== "Yes") return out;
	out.push({ label: "Loan Scheme", value: b.value.education_loan_scheme });
	if (b.value.education_loan_scheme === "Others") out.push({ label: "Other Scheme", value: b.value.other_loan_scheme });
	out.push(
		{ label: "Education Loan Account Number", value: b.value.loan_account_number },
		{ label: "Account Holder", value: b.value.loan_account_holder_name },
		{ label: "Bank", value: b.value.loan_bank_name },
		{ label: "Branch", value: b.value.loan_branch_name },
		{ label: "IFSC Code", value: b.value.loan_ifsc_code },
	);
	return out;
});
</script>
