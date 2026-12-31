<template>
	<!-- Notices above the Summary (same conditions and wording as the old page) -->
	<div v-if="notices.sm_fallback" class="sp-card flex items-start gap-2.5 border-sp-warning px-4 py-3 text-sm text-ink-gray-8">
		<span class="lucide-clock mt-0.5 size-4 shrink-0 text-sp-warning" aria-hidden="true" />
		<div>
			<strong>Invoices pending.</strong> The figures below are from your student fee record. Your fee invoices are being prepared, so amounts may change. Contact the
			Bursar's Office to confirm your payment schedule.
		</div>
	</div>
	<div v-if="notices.scholarship_pending" class="sp-card flex items-start gap-2.5 border-sp-success px-4 py-3 text-sm text-ink-gray-8">
		<span class="lucide-award mt-0.5 size-4 shrink-0 text-sp-success" aria-hidden="true" />
		<div>
			<strong>Scholarship of {{ notices.scholarship_diff }} applied to your fee.</strong>
			Your outstanding balance is <strong>{{ notices.effective_outstanding }}</strong> after this deduction ({{ notices.invoice_outstanding }} invoice balance). Finance will
			update your invoice shortly; until then, use <strong>Pay Outstanding</strong> to pay the adjusted amount.
		</div>
	</div>
	<div v-if="notices.overpaid" class="sp-card flex items-start gap-2.5 border-sp-info px-4 py-3 text-sm text-ink-gray-8">
		<span class="lucide-info mt-0.5 size-4 shrink-0 text-sp-info" aria-hidden="true" />
		<div>
			<strong>Payment record note:</strong> our system shows a payment larger than the fee on record, so your balance is shown as ₹0. Please contact the Bursar's Office if
			you need a reconciliation statement or refund.
		</div>
	</div>
</template>

<script setup>
defineProps({
	// { sm_fallback, scholarship_pending, scholarship_diff, effective_outstanding, invoice_outstanding, overpaid }
	notices: { type: Object, required: true },
});
</script>
