<template>
	<!-- Programme fees still due: Pay Outstanding (online), Pay at Counter, or where to pay -->
	<div class="flex flex-wrap items-center justify-between gap-2 rounded-5 border border-sp-border bg-surface-gray-1 px-3.5 py-2.5">
		<span class="text-sm text-ink-gray-8"><strong>{{ due.amount_fmt }}</strong> programme fees due</span>
		<template v-if="paymentEnabled">
			<Button
				v-if="due.mode === 'single'"
				variant="solid"
				class="sp-btn-brand"
			size="lg"
				icon-left="lucide-lock"
				:label="`Pay Outstanding · ${due.amount_fmt}`"
				:loading="paying"
				:disabled="busy"
				@click="$emit('pay')"
			/>
			<span v-else-if="due.mode === 'per_invoice'" class="flex items-center gap-1.5 text-xs text-ink-gray-6">
				<span class="lucide-info size-3.5 shrink-0" aria-hidden="true" />Pay each invoice from its row below.
			</span>
			<span v-else class="flex items-start gap-1.5 text-xs text-ink-gray-6">
				<span class="lucide-info mt-0.5 size-3.5 shrink-0" aria-hidden="true" />Your scholarship is still to be applied to these invoices. Please contact the Finance Office before paying.
			</span>
		</template>
		<Button v-else-if="counter" size="lg" icon-left="lucide-store" label="Pay at Counter" @click="$emit('counter')" />
		<span v-else class="flex items-center gap-1.5 text-xs text-ink-gray-6">
			<span class="lucide-info size-3.5 shrink-0" aria-hidden="true" />Visit the Bursar's Office to pay {{ due.amount_fmt }}
		</span>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";

defineProps({
	// { amount_fmt, mode: single | per_invoice | finance }
	due: { type: Object, required: true },
	paymentEnabled: { type: Boolean, default: false },
	// Student Portal Settings > enable_counter_payment_fees
	counter: { type: Boolean, default: false },
	paying: { type: Boolean, default: false },
	busy: { type: Boolean, default: false },
});
defineEmits(["pay", "counter"]);
</script>
