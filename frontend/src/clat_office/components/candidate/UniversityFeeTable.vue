<template>
	<!-- Fees tab, University Fee section: the same fee table as on the portal's Fee page (shared FeeTable /
	     feeRows, Finance's layout), with the payment beside it. Amounts are typed in the table while "Edit fee by hand" is on;
	     the server works the totals out again on Save. Rows show only fields the user can read. -->
	<div class="space-y-4">
		<div class="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
			<dl v-if="fields.fee_category_group">
				<dt class="text-xs text-ink-gray-5">{{ fields.fee_category_group.label }}</dt>
				<dd class="mt-0.5 text-base-semibold text-ink-gray-8">{{ doc.fee_category_group || "—" }}</dd>
				<dd class="mt-0.5 text-p-xs text-ink-gray-5">The fee follows this group's row of the programme's Fee Structure.</dd>
			</dl>
			<div v-if="fields.fee_set_by_hand" class="max-w-xl">
				<FieldInput
					:model-value="doc.fee_set_by_hand"
					:field="fields.fee_set_by_hand"
					:doc="doc"
					:read-only="!editable(fields.fee_set_by_hand)"
					@update:model-value="(v) => emit('set', 'fee_set_by_hand', v)"
				/>
			</div>
		</div>

		<div class="grid items-start gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
			<!-- the fee -->
			<div class="min-w-0">
				<FeeTable :rows="rows" amount-width="sm:w-36">
					<template #input="{ fieldname, label }">
						<FormControl
							class="-mr-2 ml-auto w-28 [&_input]:text-right [&_input]:tabular-nums [&_input]:[appearance:textfield] [&_input::-webkit-inner-spin-button]:appearance-none"
							type="number"
							variant="outline"
							size="sm"
							min="0"
							step="1"
							:aria-label="label"
							:model-value="doc[fieldname] ?? 0"
							@update:model-value="(v) => emit('set', fieldname, Math.max(Number(v) || 0, 0))"
						/>
					</template>
				</FeeTable>
				<p v-if="preview" class="mt-2 text-p-xs text-ink-gray-6">Totals update as you type; the fee is worked out again when you save.</p>
			</div>

			<!-- the payment -->
			<div v-if="payRows.length" class="overflow-hidden rounded-lg border border-outline-gray-2">
				<table class="w-full text-base">
					<caption class="sr-only">Payment</caption>
					<thead class="bg-surface-gray-2 text-left text-xs font-medium uppercase tracking-wide text-ink-gray-5">
						<tr><th scope="col" colspan="2" class="px-3 py-2 font-medium">Payment</th></tr>
					</thead>
					<tbody class="divide-y divide-outline-gray-1">
						<tr v-for="r in payRows" :key="r.key">
							<th scope="row" class="px-3 py-2 text-left font-normal text-ink-gray-6">{{ r.label }}</th>
							<td class="px-3 py-2 text-right text-ink-gray-8" :class="r.money ? 'whitespace-nowrap tabular-nums' : 'break-all'">
								<FormControl
									v-if="r.input"
									class="ml-auto max-w-56"
									type="text"
									size="sm"
									:aria-label="r.label"
									:model-value="doc[r.input] || ''"
									@update:model-value="(v) => emit('set', r.input, v)"
								/>
								<Badge v-else-if="r.badge" :theme="r.badge" :label="r.value" />
								<RouterLink v-else-if="r.to" :to="r.to" class="text-clat-accent hover:underline">{{ r.value }}</RouterLink>
								<template v-else>{{ r.value }}</template>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</div>
	</div>
</template>

<script setup>
import { Badge, FormControl } from "frappe-ui";
import { computed } from "vue";
import FeeTable from "../../../shared/clat/FeeTable.vue";
import { feeRows } from "../../../shared/clat/feeRows";
import { fmtDT, money } from "../../../shared/clat/format";
import FieldInput from "../records/FieldInput.vue";

const props = defineProps({
	doc: { type: Object, required: true }, // the candidate being edited (RecordForm's copy)
	fields: { type: Object, required: true }, // the section's shown fields by fieldname
	editable: { type: Function, required: true }, // (field) -> can the user change it now
});
const emit = defineEmits(["set"]); // (fieldname, value)

const n = (k) => Number(props.doc[k]) || 0;
const has = (k) => !!props.fields[k];
// the fee's amounts: feeRows key → candidate field
const FIELDS = {
	admission: "admission_fee", tuition: "tuition_fee", confirmation: "less_confirmation_fee", counselling: "less_counselling_fee",
	housing: "housing_fee", deposit: "refundable_deposit",
};
const AMOUNTS = Object.values(FIELDS);
const canType = (k) => has(k) && !!props.doc.fee_set_by_hand && props.editable(props.fields[k]);
// any amount open for typing: the totals are worked out here as the server does on save
// (clat_admission_candidate.py _total_manual_fee / _set_net_fee); otherwise the saved figures
const preview = computed(() => AMOUNTS.some(canType));
const paid = computed(() => props.doc.university_fee_status === "Paid");

const fee = computed(() => {
	if (!preview.value) {
		return {
			net: n("net_fee_payable"),
			aidTuition: n("less_aid_tuition_fee"), aidHousing: n("less_aid_housing_fee"), aid: n("less_financial_aid"),
		};
	}
	const total = n("admission_fee") + n("tuition_fee") + n("housing_fee") + n("refundable_deposit");
	const clat = n("less_counselling_fee") + n("less_confirmation_fee");
	const due = Math.max(total - clat, 0);
	// waivers: only when approved, each capped by the fee it waives; without the aid fields, the saved ones
	const approved = props.doc.financial_aid_status === "Approved";
	const known = "aid_tuition_fee" in props.doc;
	const aidTuition = !known ? n("less_aid_tuition_fee") : approved ? Math.min(Math.max(n("aid_tuition_fee"), 0), Math.max(n("tuition_fee") - clat, 0)) : 0;
	const aidHousing = !known ? n("less_aid_housing_fee") : approved ? Math.min(Math.max(n("aid_housing_fee"), 0), n("housing_fee")) : 0;
	const aid = Math.min(aidTuition + aidHousing, due);
	return { net: due - aid, aidTuition, aidHousing, aid };
});

// paid: the amount paid; not yet: the bank transfers accepted so far (part payments)
const received = computed(() => (paid.value ? n("fee_paid_amount") : n("offline_received")));
function housingText() {
	if (props.doc.accommodation_eligible === 0) return "Not eligible (Bengaluru resident)";
	if (props.doc.hostel_required === "No") return "Not opted (no Housing Fee)";
	if (!props.doc.hostel_required) return "Not chosen yet";
	return ""; // opted: ₹ 0
}

const rows = computed(() => {
	const f = fee.value;
	// a field the user can't read is left undefined: its row is not shown
	const amounts = Object.fromEntries(Object.entries(FIELDS).map(([k, field]) => [k, has(field) ? n(field) : undefined]));
	const inputs = Object.fromEntries(Object.entries(FIELDS).filter(([, field]) => canType(field)));
	return feeRows(
		{
			...amounts, housingText: housingText(), net: has("net_fee_payable") ? f.net : undefined,
			aid: f.aid, aidTuition: f.aidTuition, aidHousing: f.aidHousing, paid: paid.value, received: received.value,
		},
		inputs,
	);
});

const STATUS_THEME = { Paid: "green", Pending: "orange", Overdue: "red", "Not Due": "gray" };
const payRows = computed(() => {
	const d = props.doc;
	const out = [];
	const add = (key, value, extra = {}) => has(key) && out.push({ key, label: props.fields[key].label, value, ...extra });
	add("university_fee_status", d.university_fee_status || "Not Due", { badge: STATUS_THEME[d.university_fee_status] || "gray" });
	add("offline_received", money(n("offline_received")), { money: true });
	add("fee_paid_amount", money(n("fee_paid_amount")), { money: true });
	add("fee_paid_on", d.fee_paid_on ? fmtDT(d.fee_paid_on) : "—");
	add("payment_mode", d.payment_mode || "—");
	add("payment_reference", d.payment_reference || "—");
	add("receipt_number", d.receipt_number || "—");
	add("payment_bank", d.payment_bank || "—", has("payment_bank") && props.editable(props.fields.payment_bank) ? { input: "payment_bank" } : {});
	add("payment_request", d.payment_request || "—", d.payment_request ? { to: { name: "record", params: { recordKey: "payments", name: d.payment_request } } } : {});
	return out;
});
</script>
