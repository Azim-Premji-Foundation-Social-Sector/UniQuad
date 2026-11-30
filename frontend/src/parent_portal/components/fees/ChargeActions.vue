<template>
	<!-- What a fee row offers: Pay (an unpaid programme invoice), its invoice PDF, its receipt -->
	<div class="flex flex-wrap items-center gap-1" :class="align === 'end' ? 'justify-end' : ''">
		<Button
			v-if="row.can_pay_invoice && paymentEnabled"
			variant="solid"
			size="sm"
			class="pp-btn-brand"
			icon-left="lucide-lock"
			:label="`Pay ${row.outstanding_fmt}`"
			:loading="busy === row.invoice"
			:disabled="!!busy && busy !== row.invoice"
			@click="$emit('pay-invoice', row.invoice)"
		/>
		<DocLink v-if="invoice" :kind="invoice.kind" :doc="invoice.doc" :student="student" icon="lucide-file-text" label="Invoice" :aria-label="`Download invoice for ${row.component}`" />
		<DocLink
			v-if="receipt"
			:kind="receipt.kind"
			:doc="receipt.doc"
			:student="student"
			:aria-label="row.receipt_items > 1 ? `Download receipt ${receipt.doc}, one receipt for ${row.receipt_items} fees paid together` : `Download receipt for ${row.component}`"
		/>
		<span v-else-if="row.kind === 'fine' && !row.is_paid" class="text-xs text-ink-gray-5" title="Hostel fines are paid at the Hostel Office or the Bursar's Office.">Pay at office</span>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import DocLink from "./DocLink.vue";
import { invoiceOf, receiptOf } from "./receipts";

const props = defineProps({
	row: { type: Object, required: true },
	student: { type: String, required: true },
	paymentEnabled: { type: Boolean, default: false },
	// invoice being paid / "demands" / ""
	busy: { type: String, default: "" },
	align: { type: String, default: "start" },
});
defineEmits(["pay-invoice"]);

const invoice = computed(() => invoiceOf(props.row));
const receipt = computed(() => receiptOf(props.row));
</script>
