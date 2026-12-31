<template>
	<div>
		<h3 class="text-lg-semibold text-ink-gray-9">Online payments</h3>
		<div class="mt-2 overflow-x-auto rounded-4 border border-outline-gray-1">
			<table class="w-full min-w-[520px] text-left text-base">
				<thead class="bg-surface-gray-1 text-sm text-ink-gray-5">
					<tr>
						<th class="px-3 py-2 font-normal">Date</th>
						<th class="px-3 py-2 text-right font-normal">Amount</th>
						<th class="px-3 py-2 font-normal">Status</th>
						<th class="px-3 py-2 font-normal">Payment ID</th>
						<th v-if="receiptUrl" class="px-3 py-2 font-normal">Receipt</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="(a, i) in attempts" :key="i">
						<td class="px-3 py-2 text-ink-gray-7">{{ fmtDT(a.on) }}</td>
						<td class="px-3 py-2 text-right tabular-nums text-ink-gray-8">{{ money(a.amount) }}</td>
						<td class="px-3 py-2">
							<Badge :theme="THEME[a.status] || 'gray'" :label="a.status === 'Pending' ? 'Not completed' : a.status" />
							<div v-if="a.message" class="mt-1 text-p-xs text-ink-gray-5">{{ a.message }}</div>
						</td>
						<td class="px-3 py-2 tabular-nums text-ink-gray-6">{{ a.payment_id || "-" }}</td>
						<td v-if="receiptUrl" class="px-3 py-2">
							<span v-if="a.status === 'Paid'" class="flex flex-wrap gap-x-3 gap-y-1">
								<a v-if="eReceiptUrl" :href="eReceiptUrl" class="inline-flex items-center gap-1 font-medium text-clat-accent underline"><span class="lucide-file-down size-4" aria-hidden="true" />E-Receipt</a>
								<a :href="receiptUrl" class="inline-flex items-center gap-1 font-medium text-clat-accent underline"><span class="lucide-file-down size-4" aria-hidden="true" />Fee Receipt</a>
							</span>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<p class="mt-2 text-p-sm text-ink-gray-5">Only a Paid attempt is charged. Money taken for an attempt that is not completed is confirmed or returned by the bank.</p>
	</div>
</template>

<script setup>
import { Badge } from "frappe-ui";
import { fmtDT, money } from "../../../shared/clat/format";

defineProps({
	attempts: { type: Array, required: true }, // [{ on, amount, status, message, payment_id }]
	receiptUrl: { type: String, default: "" }, // the Fee Receipt, once the fee is paid
	eReceiptUrl: { type: String, default: "" }, // the Electronic Fee Receipt of the online payment
});
const THEME = { Paid: "green", Failed: "red", Pending: "amber", Cancelled: "gray" };
</script>
