<template>
	<div :class="['grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-3 gap-y-2 px-4 py-3 sm:px-5', cols]">
		<!-- Component -->
		<div class="col-span-2 min-w-0 lg:col-span-1">
			<div class="flex items-center gap-2">
				<span class="min-w-0 break-words text-base-semibold text-ink-gray-9">{{ row.component }}</span>
				<button
					v-if="row.details.length"
					type="button"
					class="inline-flex min-h-[32px] shrink-0 items-center gap-0.5 rounded-full border border-sp-border px-2 text-xs text-ink-gray-6"
					:aria-expanded="open"
					:aria-controls="`${row._key}-d`"
					title="Payments, refunds and scholarships for this fee"
					@click="$emit('toggle')"
				>
					<span :class="['lucide-chevron-down size-3.5 transition-transform', open ? 'rotate-180' : '']" aria-hidden="true" />{{ row.details.length }}
				</button>
			</div>
			<div class="break-words text-xs text-ink-gray-5">{{ row.sub }}</div>
		</div>
		<template v-if="row.group !== 'Other'">
			<!-- Figures: labelled on phones, columns on desktop -->
			<div class="col-span-2 grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm sm:grid-cols-3 lg:contents">
				<Figure label="Due date" :value="row.due_date_fmt || '—'" :hint="row.status_key === 'overdue' && row.days_overdue ? `${row.days_overdue}d overdue` : ''" />
				<Figure label="Amount" :value="row.gross_fmt" num />
				<Figure label="Scholarship" :value="row.waiver > 0 ? `−${row.waiver_fmt}` : '—'" num :muted="!(row.waiver > 0)" />
				<Figure label="Outstanding" :value="row.outstanding_fmt" num :danger="row.outstanding > 0" />
				<div class="hidden text-center lg:block">
					<FeeDocLink v-if="invoice" :kind="invoice.kind" :doc="invoice.doc" icon="lucide-file-text" label="Download invoice" icon-only :aria-label="`Download invoice for ${row.component}`" />
					<span v-else class="text-ink-gray-4">—</span>
				</div>
				<Figure label="Paid" :value="row.paid > 0 ? row.paid_fmt : '—'" num :muted="!(row.paid > 0)" />
			</div>
			<div class="flex flex-wrap items-center gap-2">
				<StatusBadge v-if="row.status" :status="row.status" />
			</div>
			<!-- Documents and Pay -->
			<div class="flex flex-wrap items-center justify-end gap-1">
				<Button
					v-if="row.can_pay_invoice && paymentEnabled"
					variant="solid"
					class="sp-btn-brand lg:!hidden"
					size="lg"
					icon-left="lucide-lock"
					:label="`Pay ${row.outstanding_fmt}`"
					:loading="busy === row.invoice"
					:disabled="!!busy && busy !== row.invoice"
					@click="$emit('pay-invoice', row.invoice)"
				/>
				<Button
					v-if="row.can_pay_invoice && paymentEnabled"
					variant="solid"
					class="sp-btn-brand !hidden lg:!inline-flex"
					size="lg"
					icon-left="lucide-lock"
					label="Pay"
					:aria-label="`Pay ${row.outstanding_fmt} for invoice ${row.invoice}`"
					:loading="busy === row.invoice"
					:disabled="!!busy && busy !== row.invoice"
					@click="$emit('pay-invoice', row.invoice)"
				/>
				<FeeDocLink v-if="invoice" class="lg:hidden" :kind="invoice.kind" :doc="invoice.doc" icon="lucide-file-text" label="Invoice" :aria-label="`Download invoice for ${row.component}`" />
				<FeeDocLink v-if="receipt" :kind="receipt.kind" :doc="receipt.doc" :aria-label="receiptLabel" />
				<span v-else-if="row.kind === 'fine' && !row.is_paid" class="text-xs text-ink-gray-5" title="Hostel fines are paid at the Hostel Office or Bursar's Office.">Pay at office</span>
				<span v-else-if="!(row.can_pay_invoice && paymentEnabled)" class="hidden text-ink-gray-4 lg:inline">—</span>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, h } from "vue";
import { Button } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import FeeDocLink from "./FeeDocLink.vue";
import { invoiceOf, receiptOf } from "../../utils/fees";

const props = defineProps({
	// one charge row from get_fees (+ _key)
	row: { type: Object, required: true },
	// grid columns class shared with the table header
	cols: { type: String, default: "" },
	open: { type: Boolean, default: false },
	paymentEnabled: { type: Boolean, default: false },
	// key of the charge being paid, "" when idle
	busy: { type: String, default: "" },
});
defineEmits(["toggle", "pay-invoice"]);

const invoice = computed(() => invoiceOf(props.row));
const receipt = computed(() => receiptOf(props.row));
const receiptLabel = computed(() =>
	props.row.receipt_items > 1
		? `Download receipt ${receipt.value.doc}, a combined receipt for ${props.row.receipt_items} fees paid together`
		: `Download receipt for ${props.row.component}`,
);

// One figure: label above the value on phones, a plain column cell on desktop
const Figure = (p) =>
	h("div", { class: ["min-w-0", p.num ? "lg:text-right" : ""] }, [
		h("div", { class: "text-2xs uppercase tracking-[0.04em] text-ink-gray-5 lg:hidden" }, p.label),
		h("div", { class: ["break-words tabular-nums", p.danger ? "font-semibold text-sp-danger" : p.muted ? "text-ink-gray-4" : "text-ink-gray-8"] }, p.value),
		p.hint ? h("div", { class: "text-xs text-sp-danger" }, p.hint) : null,
	]);
Figure.props = { label: String, value: String, hint: String, num: Boolean, danger: Boolean, muted: Boolean };
</script>
