<template>
	<!-- "Secure Payment" before Pay Outstanding / an invoice: the amount, then the gateway -->
	<Dialog :open="open" title="Secure Payment" message="Your transaction is protected" icon="lucide-lock" size="sm" @update:open="(v) => !v && $emit('close')">
		<div class="rounded-5 bg-surface-gray-1 px-4 py-3 text-center">
			<div class="text-2xs font-bold uppercase tracking-[0.07em] text-ink-gray-5">Amount to Pay</div>
			<div class="mt-1 text-3xl-bold text-ink-gray-9">{{ amount }}</div>
		</div>
		<ul class="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
			<li v-for="b in BADGES" :key="b.title" class="rounded-4 border border-sp-border px-1 py-2">
				<span :class="[b.icon, 'mx-auto block size-5 text-sp-accent']" aria-hidden="true" />
				<span class="mt-1 block font-semibold text-ink-gray-8">{{ b.title }}</span>
				<span class="block text-ink-gray-5">{{ b.sub }}</span>
			</li>
		</ul>
		<p class="mt-3 text-p-sm text-ink-gray-6">You will be taken to the payment gateway's secure checkout. Your card or UPI details are never stored on our servers.</p>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="$emit('close')" />
				<Button variant="solid" class="sp-btn-brand" icon-left="lucide-wallet" label="Proceed to Pay" @click="$emit('confirm')" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog } from "frappe-ui";

defineProps({
	open: { type: Boolean, default: false },
	// "₹12,000"
	amount: { type: String, default: "" },
});
defineEmits(["close", "confirm"]);

const BADGES = [
	{ icon: "lucide-lock", title: "256-bit SSL", sub: "Encrypted" },
	{ icon: "lucide-shield", title: "Gateway", sub: "Secured" },
	{ icon: "lucide-shield-check", title: "PCI DSS", sub: "Compliant" },
];
</script>
