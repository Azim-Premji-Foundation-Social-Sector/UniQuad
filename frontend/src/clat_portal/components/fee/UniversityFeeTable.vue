<template>
	<!-- The University Fee in Finance's layout (2026-12-31): the last column adds up to the fee; the first
	     Amount column shows how a figure was worked out (the Tuition fee less the fees paid to CLAT).
	     The digits of every amount end on the same line: a deduction's closing bracket hangs outside it. -->
	<div class="overflow-hidden rounded-4 border border-outline-gray-1">
		<table class="w-full text-sm sm:table-fixed sm:text-base">
			<colgroup><col /><col class="sm:w-[21%]" /><col class="sm:w-[21%]" /></colgroup>
			<thead class="bg-surface-gray-2 text-left text-xs text-ink-gray-6 sm:text-sm">
				<tr>
					<th scope="col" class="px-2 py-2 font-medium sm:px-3">Particulars</th>
					<th scope="col" class="px-1 py-2 pr-2 text-right font-medium sm:px-4">Amount</th>
					<th scope="col" class="px-1 py-2 pr-2 text-right font-medium sm:px-4">Amount</th>
				</tr>
			</thead>
			<tbody class="divide-y divide-outline-gray-1">
				<tr v-for="r in rows" :key="r.key" class="h-10" :class="r.highlight">
					<td class="py-2 pr-1 sm:pr-2" :class="[r.indent ? 'pl-4 sm:pl-12' : 'pl-2 sm:pl-3', tone(r)]">{{ r.label }}</td>
					<!-- words instead of an amount (no Housing Fee) take both columns and may wrap -->
					<td v-if="r.text" colspan="2" class="px-2 py-2 text-right text-p-sm text-ink-gray-6 sm:px-4">{{ r.text }}</td>
					<template v-else>
						<td v-for="(v, i) in [r.inner, r.value]" :key="i" class="whitespace-nowrap py-2 pl-1 pr-2 text-right tabular-nums sm:px-4" :class="(i && r.valueClass) || tone(r)" :aria-label="v?.endsWith(')') ? v : undefined">
							<template v-if="v?.endsWith(')')">{{ v.slice(0, -1) }}<span class="inline-block w-0">)</span></template>
							<template v-else>{{ v }}</template>
						</td>
					</template>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { money } from "../../../shared/clat/format";

const props = defineProps({
	fee: { type: Object, required: true }, // get_portal_data → fee
});

// a deduction, as Finance writes it: the amount in brackets
const less = (v) => `(${money(v)})`;
// one size smaller on phones, so three columns fit 360px
const BIG = "text-base-semibold sm:text-lg-semibold";
const tone = (r) => (r.strong ? `${BIG} text-ink-gray-9` : r.total ? "text-sm-semibold sm:text-base-semibold text-ink-gray-9" : r.sub ? "text-p-xs sm:text-p-sm text-ink-gray-6" : "text-ink-gray-8");

const paid = computed(() => props.fee.status === "Paid");
// paid: the amount paid; not yet: the bank transfers the office accepted so far (part payments)
const received = computed(() => (paid.value ? props.fee.paid_amount : props.fee.offline?.accepted) || 0);
// whole rupees, so paise rounding never shows a balance of ₹0.00x
const balance = computed(() => Math.max(Math.round((props.fee.net_fee_payable || 0) - received.value), 0));

const rows = computed(() => {
	const f = props.fee;
	const c = f.components || {};
	const aid = f.aid || {};
	const net = f.net_fee_payable || 0;
	const TUITION = "Tuition and Facilities fee - per annum";
	const sub = (key, label, inner) => ({ key, label, inner, indent: true, sub: true });

	// paid to CLAT already: taken off the Tuition fee, with the working under it
	const toClat = [
		["confirmation", "Less: Confirmation Fee paid to CLAT", f.less_confirmation_fee],
		["counselling", "Less: Counselling Registration Fee paid to CLAT", f.less_counselling_fee],
	].filter(([, , v]) => v);
	const clatFees = toClat.reduce((a, [, , v]) => a + v, 0);
	const out = [
		{ key: "admission", label: "Admission Fee - one time", value: money(c.admission_fee) },
		{ key: "tuition", label: TUITION, value: money((c.tuition_fee || 0) - clatFees) },
	];
	if (clatFees) {
		out.push(sub("tuition-full", TUITION, money(c.tuition_fee)), ...toClat.map(([key, label, v]) => sub(key, label, less(v))));
	}
	// a Housing Fee is charged only with accommodation (or when the office set the fee by hand)
	const housing = { key: "housing", label: "Housing fee - per annum" };
	if (f.housing_fee) housing.value = money(f.housing_fee);
	else housing.text = f.accommodation === "No" ? "Not opted (no Housing Fee)" : "Not chosen yet (answer it on the Application Form)";
	out.push(housing, { key: "deposit", label: "Refundable Deposits - one time", value: money(c.refundable_deposit) });

	// University Financial Aid (called University Scholarship before): a waiver on Tuition and Housing
	const waived = f.less_financial_aid || 0;
	out.push(
		{ key: "total", label: "Total Fee payable", value: money(net + waived), indent: true, total: true },
		{ key: "aid", label: "Less: University Financial Aid", value: waived ? less(waived) : "-", indent: true },
	);
	if (waived) {
		if (aid.tuition_fee) out.push(sub("aid-tuition", "on Tuition and Facilities fee", less(aid.tuition_fee)));
		if (aid.housing_fee) out.push(sub("aid-housing", "on Housing fee", less(aid.housing_fee)));
	}

	const open = !(paid.value || received.value > 0);
	out.push({
		key: "net", label: "Net Fee payable", value: money(net), indent: true, total: true,
		...(open ? { highlight: "bg-clat-accent-soft", valueClass: `${BIG} text-clat-accent` } : {}),
	});
	if (open) return out;
	// paid, or part paid by bank transfer: what was received and what is left
	out.push(paid.value
		? { key: "paid", label: "Less: Amount Paid", value: less(received.value), indent: true, strong: true, highlight: "bg-surface-green-1", valueClass: `${BIG} text-ink-green-7` }
		: { key: "received", label: "Less: Received by bank transfer", value: less(received.value), indent: true });
	out.push({
		key: "balance", label: "Balance Payable", value: money(balance.value), indent: true, total: true,
		highlight: balance.value > 0 ? "bg-clat-accent-soft" : "",
		valueClass: `${BIG} ${balance.value > 0 ? "text-clat-accent" : "text-ink-green-7"}`,
	});
	return out;
});
</script>
