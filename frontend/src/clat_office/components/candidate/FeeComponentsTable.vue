<template>
	<!-- Which fees a bank transfer covers: a plain table, filled in by the server's rule
	     (slcm/admission/clat/fee_components.py). "Change" shows a tick and an amount for each fee; edits
	     go to `doc.fee_components` and are checked and stored by the page's Save. -->
	<div class="min-w-0">
		<ErrorMessage v-if="error" :message="error" />
		<Skeleton v-else-if="!lines" class="h-40 w-full" />
		<p v-else-if="!lines.length" class="text-p-sm text-ink-gray-5">The candidate's fee is not worked out yet.</p>
		<template v-else>
			<!-- same look as the candidate's University Fee table; the columns keep their width in both modes -->
			<div class="overflow-x-auto rounded-lg border border-outline-gray-2">
				<table class="w-full min-w-[620px] table-fixed text-base">
					<caption class="sr-only">Fees covered by this payment</caption>
					<colgroup><col class="w-[31%]" /><col class="w-[23%]" /><col class="w-[23%]" /><col class="w-[23%]" /></colgroup>
					<thead class="bg-surface-gray-2 text-left text-xs text-ink-gray-5">
						<tr>
							<th scope="col" class="px-4 py-2.5 font-medium">Fee</th>
							<th scope="col" class="px-4 py-2.5 text-right font-medium">Fee amount</th>
							<th scope="col" class="px-4 py-2.5 text-right font-medium">Paid in other payments</th>
							<th scope="col" class="px-4 py-2.5 text-right font-medium">Paid in this payment</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-outline-gray-1">
						<tr v-for="l in lines" :key="l.component" class="h-11">
							<th scope="row" class="px-4 text-left font-normal text-ink-gray-8">
								<div v-if="editing" class="flex items-center">
									<FormControl
										type="checkbox"
										:label="l.component"
										:model-value="l.component in split"
										@update:model-value="(on) => toggle(l, on)"
									/>
								</div>
								<template v-else>{{ l.component }}</template>
							</th>
							<td class="px-4 text-right tabular-nums" :class="tone(l.net)">{{ amount(l.net) }}</td>
							<td class="px-4 text-right tabular-nums" :class="tone(l.others)">{{ amount(l.others) }}</td>
							<td class="px-4 text-right tabular-nums" :class="split[l.component] ? 'font-semibold text-ink-gray-9' : 'text-ink-gray-4'">
								<FormControl
									v-if="editing && l.component in split"
									class="-mr-2 ml-auto w-36 [&_input]:text-right [&_input]:tabular-nums [&_input]:[appearance:textfield] [&_input::-webkit-inner-spin-button]:appearance-none"
									type="number"
									variant="outline"
									size="sm"
									min="0"
									step="any"
									:aria-label="`${l.component}: amount`"
									:model-value="split[l.component]"
									@update:model-value="(v) => put({ ...split, [l.component]: Math.max(Number(v) || 0, 0) })"
								>
									<template #prefix><span class="text-ink-gray-5" aria-hidden="true">₹</span></template>
								</FormControl>
								<template v-else>{{ amount(split[l.component]) }}</template>
							</td>
						</tr>
					</tbody>
					<tfoot>
						<tr class="h-11 border-t border-outline-gray-2 bg-clat-accent-soft font-semibold text-ink-gray-9">
							<th scope="row" class="px-4 text-left font-semibold">Total</th>
							<td class="px-4 text-right tabular-nums">{{ amount(sum("net")) }}</td>
							<td class="px-4 text-right tabular-nums">{{ amount(sum("others")) }}</td>
							<td class="px-4 text-right tabular-nums text-clat-accent">{{ amount(total) }}</td>
						</tr>
					</tfoot>
				</table>
			</div>
			<div v-if="canEdit" class="mt-3 flex flex-wrap items-center justify-end gap-2">
				<p v-if="left" class="mr-auto text-p-sm text-ink-red-4" role="alert">
					{{ left > 0 ? `${money(left)} more to add: the total must be ${money(doc.amount)}.` : `${money(-left)} too much: the total must be ${money(doc.amount)}.` }}
				</p>
				<p v-else-if="editing && moves" class="mr-auto text-p-sm text-ink-gray-6">The candidate's other payments will be adjusted to match when you save.</p>
				<p v-else-if="editing" class="mr-auto text-p-sm text-ink-gray-5">Tick the fees this payment covers, then Save.</p>
				<Button v-if="editing" size="sm" icon-left="lucide-rotate-ccw" label="Reset to automatic" @click="fill" />
				<Button v-else size="sm" icon-left="lucide-pencil" label="Change" @click="editing = true" />
			</div>
		</template>
	</div>
</template>

<script setup>
import { Button, ErrorMessage, FormControl, Skeleton } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { money } from "../../../shared/clat/format";
import { errorMessage } from "../../../shared/clat/notify";
import { recordsApi } from "../../services/records";

const props = defineProps({
	doc: { type: Object, required: true }, // a CLAT Offline Payment (the form's record)
	canEdit: { type: Boolean, default: false },
});

const EXCESS = "Excess Amount"; // fee_components.py EXCESS
const round = (v) => Math.round((Number(v) || 0) * 100) / 100;

const components = ref(null); // CLATOfflinePayment.fee_position: [{ component, net, others, due, available }]
const error = ref("");
const editing = ref(false); // after "Change", until the record is saved or discarded
const touched = ref(false); // the office changed the split since the record was loaded

const split = computed(() => Object.fromEntries((props.doc.fee_components || []).map((r) => [r.component, r.amount])));
const total = computed(() => round(Object.values(split.value).reduce((a, v) => a + (Number(v) || 0), 0)));
const amount = (v) => (v ? money(v) : "—");
const tone = (v) => (v ? "text-ink-gray-7" : "text-ink-gray-4");
const sum = (key) => round((components.value || []).reduce((a, c) => a + c[key], 0));
const left = computed(() => round(props.doc.amount - total.value));
const lines = computed(() => {
	if (!components.value) return null;
	const listed = new Set(components.value.map((c) => c.component));
	const due = components.value.reduce((a, c) => a + c.available, 0);
	// kept on the transfer though no longer charged, or more was sent than the fee
	const extra = Object.keys(split.value).filter((c) => !listed.has(c));
	if (components.value.length && round(props.doc.amount - due) > 0.5 && !extra.includes(EXCESS)) extra.push(EXCESS);
	return [...components.value, ...extra.map((component) => ({ component, net: null, others: 0, available: Infinity }))];
});
// more than the component's fee together with the other transfers: their filled-in part moves on Save
const moves = computed(() => (components.value || []).some((c) => round((split.value[c.component] || 0) + c.others - c.net) > 0.5));

function put(next) {
	touched.value = true;
	write(next);
}
function write(next) {
	const rows = Object.fromEntries((props.doc.fee_components || []).map((r) => [r.component, r]));
	const order = [...(components.value || []).map((c) => c.component), ...Object.keys(next)];
	props.doc.fee_components = [...new Set(order)]
		.filter((c) => c in next)
		.map((component, i) => ({ ...(rows[component] || { component }), amount: next[component], idx: i + 1 }));
}
// a newly ticked component takes what is not assigned yet, up to what can be paid on it
function toggle(line, on) {
	const next = { ...split.value };
	if (on) next[line.component] = round(Math.min(Math.max(left.value, 0), line.available));
	else delete next[line.component];
	put(next);
}
// as fee_components.allocate: in order, up to what is due; the rest is the Excess Amount
function fill() {
	let rest = round(props.doc.amount);
	const next = {};
	for (const c of components.value) {
		const part = Math.min(rest, c.due);
		if (part > 0) {
			next[c.component] = round(part);
			rest = round(rest - part);
		}
	}
	const last = Object.keys(next).pop();
	if (rest > 0.5 || (rest > 0 && !last)) next[EXCESS] = rest;
	else if (rest > 0) next[last] = round(next[last] + rest);
	write(next);
	touched.value = false;
}

// a corrected amount is split again, unless the office set the split itself
watch(
	() => [props.doc, props.doc.amount],
	([doc], [oldDoc]) => {
		if (doc !== oldDoc) touched.value = editing.value = false; // loaded, saved or discarded
		else if (props.canEdit && components.value?.length && !touched.value && !doc.components_by_hand) fill();
	},
);

async function load() {
	error.value = "";
	try {
		components.value = (await recordsApi.offlineFeePosition(props.doc.name)).result.components;
	} catch (e) {
		error.value = errorMessage(e);
	}
}
watch(() => props.doc.modified, load, { immediate: true }); // again after each save
</script>
