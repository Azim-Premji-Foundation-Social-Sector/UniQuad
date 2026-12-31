<template>
	<!-- Order summary before paying a transcript fee, and the outcome afterwards -->
	<Dialog :open="!!state" :title="TITLES[state] || ''" :icon="ICONS[state]" size="sm" @update:open="(v) => !v && $emit('close')">
		<template v-if="state === 'summary'">
			<div class="rounded-5 bg-surface-gray-1 px-4 py-3 text-center">
				<div class="text-2xs font-bold uppercase tracking-[0.07em] text-ink-gray-5">Amount to Pay</div>
				<div class="mt-1 text-3xl-bold text-ink-gray-9">{{ inr(req.fee_amount) }}</div>
				<div class="text-sm text-ink-gray-6">{{ req.type_label }}</div>
			</div>
			<dl class="mt-3 divide-y divide-sp-border rounded-5 border border-sp-border text-sm">
				<div class="flex justify-between gap-3 px-3 py-2"><dt class="text-ink-gray-6">Transcript Type</dt><dd class="text-right font-semibold text-ink-gray-9">{{ req.type_label }}</dd></div>
				<div class="flex justify-between gap-3 px-3 py-2"><dt class="text-ink-gray-6">Request ID</dt><dd class="font-mono text-ink-gray-9">{{ req.name }}</dd></div>
			</dl>
			<p class="mt-3 text-center text-xs text-ink-gray-5">You'll be taken to the payment gateway's secure checkout to complete payment.</p>
		</template>
		<div v-else-if="state === 'success'" class="text-center">
			<p class="mt-2 text-p-sm text-ink-gray-7">
				Your payment has been confirmed. Your request is now <strong>{{ result.status }}</strong>.
			</p>
			<p class="mt-2 text-p-sm text-ink-gray-7">
				{{ result.status === "Generated" ? "Your transcript is ready — download it from your requests below." : "The academic office will process your request within the stated timeframe." }}
			</p>
			<p v-if="result.paymentId" class="mt-3 text-xs text-ink-gray-6">Payment ID: <strong class="break-all font-mono">{{ result.paymentId }}</strong></p>
		</div>
		<p v-else-if="state === 'failed'" class="text-p-sm text-ink-gray-7">{{ result.message }}</p>
		<template #actions>
			<div class="flex justify-end gap-2">
				<template v-if="state === 'summary'">
					<Button label="Cancel" @click="$emit('close')" />
					<Button variant="solid" class="sp-btn-brand" icon-left="lucide-lock" label="Proceed to Pay" @click="$emit('proceed')" />
				</template>
				<template v-else-if="state === 'failed'">
					<Button label="Close" @click="$emit('close')" />
					<Button variant="solid" class="sp-btn-brand" icon-left="lucide-refresh-cw" label="Try Again" @click="$emit('retry')" />
				</template>
				<Button v-else variant="solid" class="sp-btn-brand" icon-left="lucide-check" label="Done" @click="$emit('close')" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog } from "frappe-ui";
import { inr } from "../../utils/fees";

defineProps({
	// "" (closed) | summary | success | failed
	state: { type: String, default: "" },
	// the request being paid { name, type_label, fee_amount }
	req: { type: Object, default: () => ({}) },
	// { status, paymentId } after success, { message } after a failure
	result: { type: Object, default: () => ({}) },
});
defineEmits(["close", "proceed", "retry"]);

const TITLES = { summary: "Order Summary", success: "Payment Successful!", failed: "Payment Failed" };
const ICONS = { summary: "lucide-receipt", success: "lucide-circle-check", failed: "lucide-circle-alert" };
</script>
