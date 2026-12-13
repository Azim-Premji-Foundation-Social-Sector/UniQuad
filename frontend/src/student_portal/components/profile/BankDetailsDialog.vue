<template>
	<!-- One-time bank details: form → "Confirm Bank Details" → private passbook uploads → submit -->
	<Dialog v-model:open="open" size="2xl" :title="confirming ? 'Confirm Bank Details' : 'Bank Details'" :icon="confirming ? 'lucide-circle-help' : 'lucide-landmark'">
		<div v-if="confirming" class="space-y-3 text-p-sm text-ink-gray-8">
			<p>Please check your bank details carefully before saving.</p>
			<p class="flex items-start gap-2 rounded-4 bg-sp-warning-soft px-3 py-2 text-sp-warning">
				<span class="lucide-lock mt-0.5 size-4 shrink-0" aria-hidden="true" />
				<span>Once saved, you <strong>cannot edit</strong> these details again. If you need to make changes later, please approach the <strong>Administrator</strong>.</span>
			</p>
		</div>
		<form v-else id="sp-bank-form" class="space-y-4" novalidate @submit.prevent="review">
			<p class="flex items-start gap-2 rounded-4 bg-sp-warning-soft px-3 py-2 text-p-sm text-sp-warning">
				<span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" aria-hidden="true" />
				<span>These details can be submitted <strong>only once</strong> and cannot be edited afterwards.</span>
			</p>
			<fieldset class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<legend class="mb-2 text-sm-semibold text-ink-gray-8">Savings Bank Account (mandatory)</legend>
				<FormControl v-model="f.savings_account_number" label="Savings Bank Account Number" required maxlength="20" inputmode="numeric" autocomplete="off" />
				<FormControl v-model="f.savings_account_holder_name" label="Name of the Account Holder" required maxlength="100" />
				<FormControl v-model="f.savings_bank_name" label="Name of the Bank" required maxlength="100" />
				<FormControl v-model="f.savings_branch_name" label="Name of the Branch" required maxlength="100" />
				<FormControl v-model="f.savings_ifsc_code" label="IFSC Code" required maxlength="11" autocapitalize="characters" autocomplete="off" description="11 alphanumeric characters" />
				<FileField v-model="files.savings" label="Passbook (optional)" hint="Front page of the passbook or a cancelled cheque · PDF, JPG or PNG, up to 5 MB" />
			</fieldset>
			<fieldset class="grid grid-cols-1 gap-3 border-t border-sp-border pt-4 sm:grid-cols-2">
				<legend class="mb-2 pt-4 text-sm-semibold text-ink-gray-8">Education Loan</legend>
				<FormControl v-model="f.availed_education_loan" type="select" label="Availed Education Loan?" required :options="YES_NO" />
				<template v-if="loan">
					<FormControl v-model="f.education_loan_scheme" type="select" label="Loan Scheme" required :options="SCHEMES" />
					<FormControl v-if="f.education_loan_scheme === 'Others'" v-model="f.other_loan_scheme" label="Specify Other Scheme" required maxlength="140" placeholder="Name of the loan scheme" />
					<FormControl v-model="f.loan_account_number" label="Education Loan Account Number" required maxlength="30" autocomplete="off" />
					<FormControl v-model="f.loan_account_holder_name" label="Name of the Account Holder" required maxlength="100" />
					<FormControl v-model="f.loan_bank_name" label="Name of the Bank" required maxlength="100" />
					<FormControl v-model="f.loan_branch_name" label="Name of the Branch" required maxlength="100" />
					<FormControl v-model="f.loan_ifsc_code" label="IFSC Code" required maxlength="11" autocapitalize="characters" autocomplete="off" description="11 alphanumeric characters" />
					<FileField v-model="files.loan" label="Loan Passbook / Statement (optional)" hint="Passbook, statement or sanction letter · PDF, JPG or PNG, up to 5 MB" />
				</template>
			</fieldset>
		</form>
		<ErrorMessage class="mt-3" :message="error" />
		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<template v-if="confirming">
					<Button label="Go Back" :disabled="busy" @click="confirming = false" />
					<Button variant="solid" class="sp-btn-brand" label="Yes, Save" :loading="busy" @click="save" />
				</template>
				<template v-else>
					<Button label="Cancel" @click="open = false" />
					<Button type="submit" form="sp-bank-form" variant="solid" class="sp-btn-brand" label="Submit Bank Details" />
				</template>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import FileField from "./FileField.vue";
import { homeApi } from "../../services/home";
import { errorMessage, notify } from "../../utils/notify";
import { IFSC_RE, passbookError } from "../../utils/home";

const props = defineProps({
	// unmasked current values (only while the details are still editable)
	prefill: { type: Object, default: () => ({}) },
});
const emit = defineEmits(["submitted"]);
const open = defineModel("open", { type: Boolean, default: false });

const FIELDS = [
	"savings_account_number", "savings_account_holder_name", "savings_bank_name", "savings_branch_name", "savings_ifsc_code",
	"availed_education_loan", "education_loan_scheme", "other_loan_scheme", "loan_account_number",
	"loan_account_holder_name", "loan_bank_name", "loan_branch_name", "loan_ifsc_code",
];
const LOAN_FIELDS = FIELDS.slice(6);
const SAVINGS_REQUIRED = FIELDS.slice(0, 6);
const YES_NO = [{ label: "Select", value: "" }, { label: "Yes", value: "Yes" }, { label: "No", value: "No" }];
const SCHEMES = [{ label: "Select", value: "" }, { label: "PM Vidyalaxmi", value: "PM Vidyalaxmi" }, { label: "Others", value: "Others" }];

const f = reactive(Object.fromEntries(FIELDS.map((k) => [k, ""])));
const files = reactive({ savings: null, loan: null });
const error = ref("");
const busy = ref(false);
const confirming = ref(false);
const loan = computed(() => f.availed_education_loan === "Yes");
let pending = null;

watch(open, (v) => {
	if (!v) return;
	FIELDS.forEach((k) => (f[k] = props.prefill?.[k] || ""));
	files.savings = files.loan = null;
	error.value = "";
	confirming.value = false;
});

function review() {
	error.value = "";
	const data = Object.fromEntries(FIELDS.map((k) => [k, String(f[k] || "").trim()]));
	data.savings_ifsc_code = data.savings_ifsc_code.toUpperCase();
	data.loan_ifsc_code = data.loan_ifsc_code.toUpperCase();
	let required = [...SAVINGS_REQUIRED];
	if (loan.value) {
		required.push("education_loan_scheme", "loan_account_number", "loan_account_holder_name", "loan_bank_name", "loan_branch_name", "loan_ifsc_code");
		if (data.education_loan_scheme === "Others") required.push("other_loan_scheme");
		else data.other_loan_scheme = "";
	} else {
		LOAN_FIELDS.forEach((k) => (data[k] = ""));
	}
	if (required.some((k) => !data[k])) return (error.value = "Please fill all mandatory (*) fields");
	if (!IFSC_RE.test(data.savings_ifsc_code)) return (error.value = "Savings IFSC Code must be exactly 11 alphanumeric characters");
	if (loan.value && !IFSC_RE.test(data.loan_ifsc_code)) return (error.value = "Loan IFSC Code must be exactly 11 alphanumeric characters");
	const fileErr = passbookError(files.savings) || (loan.value ? passbookError(files.loan) : "");
	if (fileErr) return (error.value = fileErr);
	pending = data;
	confirming.value = true;
}

async function save() {
	if (!pending) return;
	busy.value = true;
	error.value = "";
	try {
		const [savingsUrl, loanUrl] = await Promise.all([
			files.savings ? homeApi.uploadPrivateFile(files.savings) : "",
			loan.value && files.loan ? homeApi.uploadPrivateFile(files.loan) : "",
		]);
		await homeApi.submitBankDetails({ ...pending, savings_passbook: savingsUrl, loan_passbook: loanUrl });
		pending = null;
		open.value = false;
		notify.success("Bank details submitted successfully");
		emit("submitted");
	} catch (err) {
		confirming.value = false;
		error.value = errorMessage(err, "Failed to submit bank details");
	} finally {
		busy.value = false;
	}
}
</script>
