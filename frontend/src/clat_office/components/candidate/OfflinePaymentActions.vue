<template>
	<!-- Office check of a candidate's offline payment details: Accept books the University Fee (receipt
	     and fee received mail), Reject tells the candidate why (CLATOfflinePayment.accept / reject) -->
	<div class="flex flex-wrap items-center gap-2">
		<Button v-if="proof" :href="proof" target="_blank" icon-left="lucide-file-search" label="View proof" />
		<Button v-if="doc.status === 'Accepted' && doc.receipt_number" :href="officeLinks.paymentReceipt(doc.name)" target="_blank" icon-left="lucide-file-down" :label="`E-Receipt ${doc.receipt_number}`" />
		<Button v-if="doc.candidate" icon-left="lucide-user" label="Candidate" :route="{ name: 'candidate', params: { name: doc.candidate }, query: { tab: 'fees' } }" />
		<template v-if="doc.status === 'Pending Verification' && canWrite">
			<!-- Accept / Reject act on the saved details: save a correction first -->
			<span v-if="dirty" class="text-xs text-ink-gray-5">Save the changes to accept or reject</span>
			<Button variant="solid" theme="green" icon-left="lucide-check" label="Accept" :disabled="dirty" @click="openAccept" />
			<Button variant="subtle" theme="red" icon-left="lucide-x" label="Reject" :disabled="dirty" @click="rejectOpen = true" />
		</template>
		<FormDialog
			v-model:open="acceptOpen"
			title="Accept this payment?"
			:message="acceptMessage"
			:fields="acceptFields"
			confirm-label="Accept payment"
			theme="green"
			:submit="(v) => run('accept', { send_mail: v.send_mail ? 1 : 0 }, 'Payment accepted.')"
		/>
		<FormDialog
			v-model:open="rejectOpen"
			title="Reject these payment details?"
			message="The candidate is told why and can send the details again or pay online."
			:fields="[
				{ name: 'remarks', label: 'Reason (the candidate sees this)', type: 'textarea', required: true },
				{ name: 'send_mail', label: 'Email the candidate', type: 'checkbox', default: true },
			]"
			confirm-label="Reject"
			theme="red"
			:submit="(v) => run('reject', { remarks: v.remarks, send_mail: v.send_mail ? 1 : 0 }, 'Rejected. The candidate is told.')"
		/>
	</div>
</template>

<script setup>
import { Button, toast } from "frappe-ui";
import { computed, ref } from "vue";
import { money } from "../../../shared/clat/format";
import { officeLinks } from "../../services/office";
import { recordsApi } from "../../services/records";
import FormDialog from "../common/FormDialog.vue";

const props = defineProps({
	doc: { type: Object, required: true }, // a CLAT Offline Payment
	canWrite: { type: Boolean, default: false },
	dirty: { type: Boolean, default: false }, // unsaved edits on the form
});
const emit = defineEmits(["changed"]);
const acceptOpen = ref(false);
const rejectOpen = ref(false);
const proof = computed(() => officeLinks.file(props.doc.proof));

// what accepting does: books the fee as paid, or is a part payment (several transfers for one fee)
const position = ref(null);
async function openAccept() {
	position.value = null;
	try {
		position.value = (await recordsApi.offlineFeePosition(props.doc.name)).result;
	} catch {
		position.value = null; // the server still decides on Accept
	}
	acceptOpen.value = true;
}
const acceptMessage = computed(() => {
	const head = `Only if ${money(props.doc.amount)} (UTR ${props.doc.utr}) is in the University's bank statement.`;
	const p = position.value;
	if (!p) return `${head} Accepted transfers count towards the fee; it is booked as paid when they reach the Net Fee Payable.`;
	if (p.already_paid) return `${head} This candidate's University Fee is already paid: Accept is refused; reject these details instead.`;
	const so_far = p.accepted ? ` With the ${money(p.accepted)} already accepted, that makes ${money(p.after)} of ${money(p.net_fee_payable)}.` : "";
	return p.completes
		? `${head}${so_far} This completes the fee: it is booked as paid and the candidate gets the receipt.`
		: `${head}${so_far} This is a part payment: it gets its own receipt, ${money(p.balance_after)} stays due and the candidate can send the next transfer.`;
});

// every accepted transfer is mailed with its Electronic Fee Receipt: the fee received mail when it
// completes the fee, the part payment received mail otherwise
const acceptFields = computed(() => [
	{
		name: "send_mail",
		label: position.value && !position.value.completes ? "Send the part payment received mail with the e-receipt" : "Send the fee received mail with the receipt",
		type: "checkbox",
		default: true,
	},
]);

async function run(method, params, done) {
	const { result } = await recordsApi.offlinePaymentAction(props.doc.name, method, params); // a refusal stays in the dialog
	toast.success(result?.message || done);
	emit("changed");
}
</script>
