<template>
	<SectionCard title="University Fee" :description="f.stage_open ? '' : 'Your fee as per the University\'s fee structure:'">
		<Alert v-if="notice" class="mb-4" :theme="notice.theme" :title="notice.text" role="alert" />
		<div class="overflow-hidden rounded-4 border border-outline-gray-1">
			<table class="w-full text-base">
				<thead class="bg-surface-gray-2 text-left text-sm text-ink-gray-6">
					<tr>
						<th scope="col" class="px-3 py-2 font-medium">Particulars</th>
						<th scope="col" class="px-3 py-2 text-right font-medium">Amount</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="r in rows" :key="r.key">
						<td class="px-3 py-2" :class="r.sub ? 'pl-7 text-p-sm text-ink-gray-6' : r.total ? 'text-base-semibold text-ink-gray-8' : 'text-ink-gray-7'">{{ r.label }}</td>
						<td class="whitespace-nowrap px-3 py-2 text-right tabular-nums" :class="r.less ? 'text-ink-gray-6' : r.total ? 'text-base-semibold text-ink-gray-8' : 'text-ink-gray-8'">{{ r.value }}</td>
					</tr>
					<!-- paid, or part paid by bank transfer: the fee, what was received and what is left -->
					<template v-if="paid || received > 0">
						<tr>
							<td class="px-3 py-2 text-base-semibold text-ink-gray-8">Net Fee</td>
							<td class="whitespace-nowrap px-3 py-2 text-right text-base-semibold tabular-nums text-ink-gray-8">{{ money(f.net_fee_payable) }}</td>
						</tr>
						<!-- paid: the amount paid stands out (bold, a little larger) -->
						<tr v-if="paid" class="bg-surface-green-1">
							<td class="px-3 py-2.5 text-lg-semibold text-ink-gray-9">Less: Amount Paid</td>
							<td class="whitespace-nowrap px-3 py-2.5 text-right text-lg-semibold tabular-nums text-ink-green-7">{{ less(received) }}</td>
						</tr>
						<tr v-else>
							<td class="px-3 py-2 text-ink-gray-7">Less: Received by bank transfer</td>
							<td class="whitespace-nowrap px-3 py-2 text-right tabular-nums text-ink-gray-6">{{ less(received) }}</td>
						</tr>
						<tr :class="balance > 0 ? 'bg-clat-accent-soft' : ''">
							<td class="px-3 py-2.5 text-base-semibold text-ink-gray-9">Balance Payable</td>
							<td class="whitespace-nowrap px-3 py-2.5 text-right text-lg-semibold tabular-nums" :class="balance > 0 ? 'text-clat-accent' : 'text-ink-green-7'">{{ money(balance) }}</td>
						</tr>
					</template>
					<tr v-else class="bg-clat-accent-soft">
						<td class="px-3 py-2.5 text-base-semibold text-ink-gray-9">Net Fee Payable</td>
						<td class="whitespace-nowrap px-3 py-2.5 text-right text-lg-semibold tabular-nums text-clat-accent">{{ money(f.net_fee_payable) }}</td>
					</tr>
				</tbody>
			</table>
		</div>
		<p v-if="s.round.fee_deadline && !paid" class="mt-2 text-p-sm text-ink-gray-5">Pay by {{ fmtDT(s.round.fee_deadline) }}. Candidates who Freeze must pay by this date.</p>

		<div class="mt-4">
			<template v-if="paid">
				<Alert theme="green" :title="`Paid ${money(f.paid_amount)} on ${fmtDT(f.paid_on)}`"
					:description="`Reference: ${f.reference || '-'}${f.receipt_number ? ' · Receipt No. ' + f.receipt_number : ''}`" />
				<!-- the receipt goes with the payment it is for (also on the payment's row below, and emailed) -->
				<div v-if="f.receipt" class="mt-3">
					<Button variant="solid" icon-left="lucide-file-down" label="Fee Receipt (PDF)" :href="doc('receipt')" />
					<p class="mt-2 text-p-sm text-ink-gray-5">
						This document may be submitted to the bank upon disbursement of the educational loan or retained for future reference.
						It was also emailed to you when the payment was received.
					</p>
				</div>
			</template>
			<div v-else-if="f.can_pay" class="flex flex-wrap gap-2">
				<Button variant="solid" size="md" icon-left="lucide-credit-card" :label="`Pay ${money(f.net_fee_payable)}`" :loading="paying" @click="pay" />
				<Button v-if="pending" size="md" label="Check payment status" icon-left="lucide-refresh-cw" :loading="checking" @click="check" />
			</div>
			<Alert v-else-if="!f.stage_open" theme="blue" :title="`When can I pay? ${f.reason || 'Payment opens later in the process.'}`"
				description="You will pay on this step with the Pay button; the amount above can change until then (for example with your accommodation choice)." />
			<template v-else>
				<!-- the reason can be long (bank transfer balance): as the description, which wraps -->
				<Alert theme="amber" title="Online payment is not open" :description="f.reason || 'Payment is not open.'" />
				<Button v-if="pending" class="mt-2" label="Check payment status" icon-left="lucide-refresh-cw" :loading="checking" @click="check" />
			</template>
		</div>

		<!-- every candidate whose fee is worked out, paid or not (the receipt is with the payment above) -->
		<div v-if="f.certificate" class="mt-5 border-t border-outline-gray-1 pt-4">
			<Button icon-left="lucide-file-down" label="Fee Structure (PDF)" :href="doc('certificate')" />
			<p class="mt-2 text-p-sm text-ink-gray-5">
				Please note that this document may be used for educational loan purposes, as it outlines the fee structure for the entire duration of the programme.
			</p>
		</div>
		<!-- bank transfers stay listed once the fee is paid: they are the candidate's payment history -->
		<OfflinePayment
			v-if="f.can_submit_offline || (f.offline_payments || []).length"
			class="mt-6 border-t border-outline-gray-1 pt-4"
			:payments="f.offline_payments || []"
			:can-submit="!!f.can_submit_offline"
			:amount="f.offline ? f.offline.can_send : f.net_fee_payable || 0"
			:position="f.offline || null"
			:paid="paid"
			:e-receipt-url="transferReceipt"
		/>
		<FeeAttempts v-if="attempts.length" class="mt-6" :attempts="attempts" :receipt-url="f.receipt ? doc('receipt') : ''" :e-receipt-url="f.e_receipt ? doc('e_receipt') : ''" />
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Alert, Button } from "frappe-ui";
import { computed, onMounted, ref } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import FeeAttempts from "../components/fee/FeeAttempts.vue";
import OfflinePayment from "../components/fee/OfflinePayment.vue";
import { fileLinks } from "../services/clat";
import { boot, checkFeePayment, createFeeOrder, load, portal, verifyFeePayment } from "../stores/portal";
import { fmtDT, money } from "../../shared/clat/format";
import { errorMessage, notify } from "../../shared/clat/notify";
import { loadRazorpay } from "../utils/razorpay";

const s = computed(() => portal.state);
const f = computed(() => portal.state.fee);
const attempts = computed(() => f.value.attempts || []);
const paid = computed(() => f.value.status === "Paid");
// paid: the amount paid; not yet: the bank transfers the office accepted so far (part payments)
const received = computed(() => (paid.value ? f.value.paid_amount : f.value.offline?.accepted) || 0);
// whole rupees, so paise rounding never shows a balance of ₹0.00x
const balance = computed(() => Math.max(Math.round((f.value.net_fee_payable || 0) - received.value), 0));
const pending = computed(() => attempts.value.find((a) => a.status === "Pending"));
const notice = computed(() => (portal.payNotice && f.value.status !== "Paid" ? portal.payNotice : null));
const paying = ref(false);
const checking = ref(false);
const doc = (kind) => fileLinks.receipt(portal.token, kind);
const transferReceipt = (payment) => fileLinks.receipt(portal.token, "e_receipt", payment);

// a deduction, as Finance writes it: the amount in brackets
const less = (v) => `(${money(v)})`;
const WAIVER = "less University Financial Aid Fee Waiver";

const rows = computed(() => {
	const c = f.value.components || {};
	const aid = f.value.aid || {};
	const waived = (aid.tuition_fee || 0) + (aid.housing_fee || 0);
	// a Housing Fee is charged only with accommodation (or when the office set the fee by hand)
	const housing = f.value.housing_fee ? money(f.value.housing_fee)
		: f.value.accommodation === "No" ? "Not opted (no Housing Fee)" : "Not chosen yet (answer it on the Application Form)";
	// University Financial Aid: a fee waiver shown against the component it reduces
	const waiver = (key, v) => (v ? [{ key, label: WAIVER, value: less(v), sub: true, less: true }] : []);
	return [
		{ key: "admission", label: "Admission Fee (one time)", value: money(c.admission_fee) },
		{ key: "tuition", label: "Tuition and Facilities Fee", value: money(c.tuition_fee) },
		...waiver("tuition-aid", aid.tuition_fee),
		{ key: "housing", label: "Housing Fee", value: housing },
		...waiver("housing-aid", aid.housing_fee),
		{ key: "deposit", label: "Refundable Deposit (one time)", value: money(c.refundable_deposit) },
		{ key: "total", label: waived ? "Total Fee (after fee waiver)" : "Total Fee", value: money((f.value.total_fee || 0) - waived), total: true },
		{ key: "counselling", label: "Less: Counselling Registration Fee paid to CLAT", value: less(f.value.less_counselling_fee), less: true },
		{ key: "confirmation", label: "Less: Confirmation Fee paid to CLAT", value: less(f.value.less_confirmation_fee), less: true },
	];
});

// Easebuzz: a full-page hosted checkout. Only Easebuzz's own payment pages are followed.
const EASEBUZZ_PAGE = /^https:\/\/(test)?pay\.easebuzz\.in\//;

async function pay() {
	paying.value = true;
	try {
		const order = await createFeeOrder();
		if (order.already_paid) return await load();
		if (order.gateway === "Easebuzz") {
			if (!EASEBUZZ_PAGE.test(order.checkout_url || "")) throw new Error("Could not start the payment. Please try again.");
			window.location.assign(order.checkout_url); // back on this page with ?payment_ref=…
			return;
		}
		const Razorpay = await loadRazorpay();
		const checkout = new Razorpay({
			key: order.key_id, order_id: order.order_id, amount: order.amount, currency: order.currency,
			name: boot.short_name || "NLSIU", description: order.description,
			prefill: { name: order.name, email: order.email, contact: order.contact },
			theme: { color: "#920C24" },
			handler: async (resp) => {
				try {
					notify.info("Confirming payment...");
					const r = await verifyFeePayment(resp);
					portal.payNotice = r.status === "success" ? null
						: { theme: "amber", text: r.message || "Your payment is being confirmed. Use 'Check payment status' in a minute." };
				} catch (err) {
					portal.payNotice = { theme: "red", text: errorMessage(err) };
				}
				await load();
			},
			modal: {
				// closed without finishing: the attempt may still complete at the bank
				ondismiss: async () => {
					portal.payNotice = { theme: "amber", text: "The payment window was closed. If money was taken from your account, use 'Check payment status'; otherwise try again." };
					await load();
				},
			},
		});
		checkout.on("payment.failed", (r) => {
			portal.payNotice = { theme: "red", text: `Payment failed: ${r.error?.description || "please try again."} No money is taken for a failed payment; you can try again.` };
		});
		checkout.open();
	} catch (err) {
		notify.error(err);
	} finally {
		paying.value = false;
	}
}

// back from Easebuzz's page (the store read ?payment_ref before clearing the address): the payment is
// usually recorded already by the return; ask the gateway once in case it is not
onMounted(async () => {
	if (!portal.paymentReturn) return;
	portal.paymentReturn = false;
	await check();
});

async function check() {
	checking.value = true;
	try {
		await checkFeePayment();
		portal.payNotice = portal.state.fee?.status === "Paid" ? null
			: { theme: "amber", text: "No completed payment yet. If money was taken from your account, it is usually confirmed within 15 minutes; it will then show here and you will get an email." };
	} catch (err) {
		notify.error(err);
	} finally {
		checking.value = false;
	}
}
</script>
