<template>
	<!-- The University Fee table (rows: feeRows.js). The digits of every amount end on the same line: a
	     deduction's closing bracket hangs outside it. One size smaller on phones, so it fits 360px. While
	     amounts are typed (slot "input") it scrolls sideways on a phone instead. -->
	<div class="overflow-x-auto rounded-4 border border-outline-gray-1">
		<table class="w-full text-sm sm:table-fixed sm:text-base" :class="editing && 'min-w-[34rem]'">
			<caption class="sr-only">University Fee</caption>
			<colgroup><col /><col :class="amountWidth" /><col :class="amountWidth" /></colgroup>
			<thead class="bg-surface-gray-2 text-left text-xs text-ink-gray-6 sm:text-sm">
				<tr>
					<th scope="col" class="px-2 py-2 font-medium sm:px-3">Particulars</th>
					<th scope="col" class="px-1 py-2 pr-2 text-right font-medium sm:px-4">Amount</th>
					<th scope="col" class="px-1 py-2 pr-2 text-right font-medium sm:px-4">Amount</th>
				</tr>
			</thead>
			<tbody class="divide-y divide-outline-gray-1">
				<tr v-for="r in rows" :key="r.key" class="h-10" :class="r.highlight">
					<th scope="row" class="py-2 pr-1 text-left sm:pr-2" :class="[r.total || r.strong ? '' : 'font-normal', r.indent ? 'pl-4 sm:pl-12' : 'pl-2 sm:pl-3', rowTone(r)]">{{ r.label }}</th>
					<!-- words instead of an amount (no Housing Fee) take both columns and may wrap -->
					<td v-if="r.text" colspan="2" class="px-2 py-2 text-right text-p-sm text-ink-gray-6 sm:px-4">{{ r.text }}</td>
					<template v-else>
						<td
							v-for="c in cells(r)"
							:key="c.key"
							class="whitespace-nowrap pl-1 pr-2 text-right tabular-nums sm:px-4"
							:class="[c.input ? 'py-1' : 'py-2', (c.key === 'value' && r.valueClass) || rowTone(r)]"
							:aria-label="c.bracket ? c.value : undefined"
						>
							<slot v-if="c.input" name="input" :fieldname="c.input" :label="r.label" />
							<template v-else-if="c.bracket">{{ c.value.slice(0, -1) }}<span class="inline-block w-0">)</span></template>
							<template v-else>{{ c.value }}</template>
						</td>
					</template>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { rowTone } from "./feeRows";

const props = defineProps({
	rows: { type: Array, required: true }, // feeRows(...)
	amountWidth: { type: String, default: "sm:w-[21%]" }, // class of the two Amount columns
});
const editing = computed(() => props.rows.some((r) => r.input || r.innerInput));
const cell = (key, value, input) => ({ key, value, input, bracket: !input && !!value?.endsWith(")") });
const cells = (r) => [cell("inner", r.inner, r.innerInput), cell("value", r.value, r.input)];
</script>
