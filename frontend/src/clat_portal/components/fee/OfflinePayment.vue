<template>
	<!-- Finance: candidates who paid by bank transfer enter the payment details and the proof; the
	     Admissions Office checks them against the bank statement (fee_portal.submit_offline_payment). -->
	<div class="space-y-3">
		<h3 class="text-base-semibold text-ink-gray-9">{{ paid ? "Bank transfers" : "Paid by bank transfer (NEFT / RTGS / IMPS)?" }}</h3>
		<div v-if="!paid" class="rounded-4 border border-outline-amber-2 bg-surface-amber-1 p-3 text-p-sm text-ink-gray-8">
			<div class="mb-1 font-semibold">Important Notes:</div>
			<ol class="list-decimal space-y-1 pl-5">
				<li>The fee payment status will continue to be reflected as Unpaid until the payment details for the entire fee amount payable have been submitted and updated in the system.</li>
				<li>The University may require 3-4 working days to verify the transaction and approve the payment.</li>
				<li>The offline payment facility is available exclusively to candidates who have availed an educational loan.</li>
				<li>
					Candidates who are not availing an educational loan but are unable to make the payment online are requested to
					<RouterLink :to="{ name: 'helpdesk' }" class="font-medium text-clat-accent underline">raise a support ticket</RouterLink> for assistance.
				</li>
			</ol>
		</div>
		<div v-for="p in payments" :key="p.name" class="rounded-4 border border-outline-gray-1 p-3 text-p-sm">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<span class="text-ink-gray-8">{{ money(p.amount) }} · UTR {{ p.utr }} · {{ fmtDate(p.payment_date) }} · {{ p.bank_name }}<template v-if="p.receipt_number"> · Receipt No. {{ p.receipt_number }}</template></span>
				<div class="flex items-center gap-3">
					<!-- every approved transfer, part payments included, has its own Electronic Fee Receipt -->
					<a v-if="p.status === 'Accepted' && p.receipt_number && eReceiptUrl" :href="eReceiptUrl(p.name)" class="inline-flex items-center gap-1 font-medium text-clat-accent underline"><span class="lucide-file-down size-4" aria-hidden="true" />E-Receipt</a>
					<a v-if="paid && receiptUrl && p.status === 'Accepted'" :href="receiptUrl" class="inline-flex items-center gap-1 font-medium text-clat-accent underline"><span class="lucide-file-down size-4" aria-hidden="true" />Fee Receipt</a>
					<span v-if="p.status === 'Pending Verification'" class="awaiting rounded-full px-3 py-1 text-base font-bold">Awaiting Approval</span>
					<Badge v-else :theme="tone(p.status)" size="lg" :label="label(p.status)" />
				</div>
			</div>
			<p v-if="p.remarks" class="mt-1 text-ink-red-4">Reason: {{ p.remarks }}</p>
		</div>
		<!-- paying in parts: where the candidate stands -->
		<p v-if="!paid && position && (position.accepted || position.pending)" class="text-p-sm text-ink-gray-8">
			Received {{ money(position.accepted) }}<template v-if="position.pending"> · awaiting approval {{ money(position.pending) }}</template>
			· balance {{ money(position.balance) }}<template v-if="canSubmit"> · you can still send details for {{ money(position.can_send) }}</template>
		</p>
		<template v-if="canSubmit">
			<p class="text-p-sm text-ink-gray-6">
				Transfer the Net Fee Payable to the University's bank account (see the Fee Structure), then send the details below with
				the bank's proof of payment. The Admissions Office checks them and emails you the receipt.
				Paid in parts (e.g. a loan paid out in instalments)? Send the details of each transfer separately.
			</p>
			<Button v-if="!open" icon-left="lucide-landmark" :label="payments.length ? 'Add another bank transfer' : 'Enter bank transfer details'" @click="openForm" />
			<form v-else class="grid gap-3 rounded-4 border border-outline-gray-2 p-3 sm:grid-cols-2" @submit.prevent="send">
				<FormControl v-model="d.payment_date" type="date" label="Date of payment" required :max="today" />
				<FormControl v-model="d.utr" label="Transaction ID / UTR number" required />
				<FormControl v-model="d.amount" type="number" label="Amount paid (₹)" required />
				<FormControl v-model="d.account_holder_name" label="Account holder name (payer)" required />
				<FormControl v-model="d.bank_name" label="Name of the bank" required />
				<FormControl v-model="d.ifsc" label="IFSC code" required placeholder="e.g. SBIN0001234" />
				<div class="sm:col-span-2">
					<label class="mb-1.5 block text-xs text-ink-gray-5">Proof of payment (PDF, JPG or PNG) <span class="text-ink-red-4">*</span></label>
					<input type="file" accept=".pdf,.jpg,.jpeg,.png" required class="text-p-sm" @change="file = $event.target.files?.[0] || null" />
				</div>
				<div class="flex gap-2 sm:col-span-2">
					<Button type="submit" variant="solid" label="Send payment details" :loading="busy" />
					<Button label="Cancel" @click="open = false" />
				</div>
			</form>
		</template>
	</div>
</template>

<script setup>
import { Badge, Button, FormControl } from "frappe-ui";
import { computed, reactive, ref } from "vue";
import { RouterLink } from "vue-router";
import { fmtDate, money } from "../../../shared/clat/format";
import { errorMessage, notify } from "../../../shared/clat/notify";
import { submitOfflinePayment } from "../../stores/portal";

const props = defineProps({
	payments: { type: Array, default: () => [] }, // [{ name, payment_date, utr, amount, bank_name, status, remarks, receipt_number }]
	canSubmit: { type: Boolean, default: false },
	amount: { type: Number, default: 0 }, // what is still to be covered, as the default amount
	position: { type: Object, default: null }, // { accepted, pending, balance, can_send }
	paid: { type: Boolean, default: false }, // fee paid: only the history, no notes or form
	receiptUrl: { type: String, default: "" }, // the Fee Receipt, once the fee is paid
	eReceiptUrl: { type: Function, default: null }, // (payment name) => an approved transfer's Electronic Fee Receipt
});
const today = new Date().toISOString().slice(0, 10);
const open = ref(false);
const busy = ref(false);
const file = ref(null);
const d = reactive({ payment_date: "", utr: "", amount: props.amount ? String(props.amount) : "", account_holder_name: "", bank_name: "", ifsc: "" });
const tone = (s) => ({ Accepted: "green", Rejected: "red" })[s] || "gray";
const label = (s) => ({ Accepted: "Approved" })[s] || s; // "Pending Verification" shows as "Awaiting Approval" above
const payments = computed(() => props.payments);

// a fresh form for each transfer, with what is still to be covered as the amount
function openForm() {
	Object.assign(d, { payment_date: "", utr: "", amount: props.amount ? String(props.amount) : "", account_holder_name: "", bank_name: "", ifsc: "" });
	file.value = null;
	open.value = true;
}

async function send() {
	if (!file.value) return notify.error("Attach the proof of payment.");
	busy.value = true;
	try {
		await submitOfflinePayment({ ...d, ifsc: d.ifsc.toUpperCase().trim() }, file.value);
		notify.success("Sent. The Admissions Office will check the payment and email you the receipt.");
		open.value = false;
	} catch (e) {
		notify.error(errorMessage(e));
	} finally {
		busy.value = false;
	}
}
</script>

<style scoped>
/* Awaiting Approval: orange, bigger and bold so the candidate sees the payment is not approved yet */
.awaiting {
	color: #c2410c;
	background: #ffedd5;
}
</style>
