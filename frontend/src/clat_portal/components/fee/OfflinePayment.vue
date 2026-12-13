<template>
	<!-- Finance: candidates who paid by bank transfer enter the payment details and the proof; the
	     Admissions Office checks them against the bank statement (fee_portal.submit_offline_payment). -->
	<div class="space-y-3">
		<h3 class="text-base-semibold text-ink-gray-9">Paid by bank transfer (NEFT / RTGS / IMPS)?</h3>
		<div v-for="p in payments" :key="p.name" class="rounded-4 border border-outline-gray-1 p-3 text-p-sm">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<span class="text-ink-gray-8">{{ money(p.amount) }} · UTR {{ p.utr }} · {{ fmtDate(p.payment_date) }} · {{ p.bank_name }}</span>
				<Badge :theme="tone(p.status)" :label="label(p.status)" />
			</div>
			<p v-if="p.remarks" class="mt-1 text-ink-red-4">Reason: {{ p.remarks }}</p>
		</div>
		<template v-if="canSubmit">
			<p class="text-p-sm text-ink-gray-6">
				Transfer the Net Fee Payable to the University's bank account (see the Fee Certificate), then send the details below with
				the bank's proof of payment. The Admissions Office checks them and emails you the receipt.
			</p>
			<Button v-if="!open" icon-left="lucide-landmark" label="Enter bank transfer details" @click="open = true" />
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
import { fmtDate, money } from "../../../shared/clat/format";
import { errorMessage, notify } from "../../../shared/clat/notify";
import { submitOfflinePayment } from "../../stores/portal";

const props = defineProps({
	payments: { type: Array, default: () => [] }, // [{ name, payment_date, utr, amount, bank_name, status, remarks }]
	canSubmit: { type: Boolean, default: false },
	amount: { type: Number, default: 0 }, // the Net Fee Payable, as the default amount
});
const today = new Date().toISOString().slice(0, 10);
const open = ref(false);
const busy = ref(false);
const file = ref(null);
const d = reactive({ payment_date: "", utr: "", amount: props.amount ? String(props.amount) : "", account_holder_name: "", bank_name: "", ifsc: "" });
const tone = (s) => ({ Accepted: "green", Rejected: "red" })[s] || "orange";
const label = (s) => ({ "Pending Verification": "Being checked" })[s] || s;
const payments = computed(() => props.payments);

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
