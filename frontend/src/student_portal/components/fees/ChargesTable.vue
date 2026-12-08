<template>
	<div>
		<!-- Filters: fee type and payment status -->
		<div class="flex flex-wrap items-center gap-x-5 gap-y-2 px-4 pb-3 sm:px-5" role="group" aria-label="Filter fees">
			<div class="flex flex-wrap items-center gap-1.5">
				<span class="text-xs font-semibold text-ink-gray-5">Type</span>
				<TabButtons v-model="type" :options="TYPE_OPTIONS" />
			</div>
			<div class="flex flex-wrap items-center gap-1.5">
				<span class="text-xs font-semibold text-ink-gray-5">Status</span>
				<TabButtons v-model="status" :options="STATUS_OPTIONS" />
			</div>
		</div>

		<div v-if="grouped.length" :class="['hidden gap-x-3 border-t border-sp-border px-5 py-2 text-2xs font-bold uppercase tracking-[0.06em] text-ink-gray-5 lg:grid', COLS]" aria-hidden="true">
			<span>Component</span><span>Due date</span><span class="text-right">Amount</span><span class="text-right">Scholarship</span>
			<span class="text-right">Outstanding</span><span class="text-center">Invoice</span><span class="text-right">Paid</span><span>Status</span><span class="text-right">Receipt</span>
		</div>
		<template v-for="g in grouped" :key="g.group">
			<div class="flex items-center justify-between border-y border-sp-border bg-surface-gray-1 px-4 py-2 text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-6 sm:px-5">
				<span>{{ g.group }}</span><span>{{ g.rows.length }}</span>
			</div>
			<ul>
				<li v-for="r in g.rows" :key="r._key" class="border-b border-sp-border last:border-b-0">
					<ChargeRow :row="r" :cols="COLS" :open="!!open[r._key]" :payment-enabled="paymentEnabled" :busy="busy" @toggle="open[r._key] = !open[r._key]" @pay-invoice="(inv) => $emit('pay-invoice', inv)" />
					<div v-if="open[r._key]" :id="`${r._key}-d`" class="bg-surface-gray-1 px-4 pb-1 pt-1 sm:px-5">
						<ChargeDetails :details="r.details" />
					</div>
				</li>
			</ul>
		</template>
		<EmptyState v-if="!grouped.length" compact icon="lucide-filter" title="No fees match these filters" />
	</div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { TabButtons } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import ChargeRow from "./ChargeRow.vue";
import ChargeDetails from "./ChargeDetails.vue";

const props = defineProps({
	// charge rows from get_fees (groups Academic, Non Academic, Other)
	rows: { type: Array, default: () => [] },
	// "" = all academic years
	academicYear: { type: String, default: "" },
	paymentEnabled: { type: Boolean, default: false },
	busy: { type: String, default: "" },
});
defineEmits(["pay-invoice"]);

const COLS = "lg:grid-cols-[minmax(0,2fr)_96px_88px_88px_96px_56px_88px_112px_minmax(96px,1fr)]";
const TYPE_OPTIONS = [
	{ value: "all", label: "All" },
	{ value: "Academic", label: "Academic" },
	{ value: "Non Academic", label: "Non Academic" },
];
const STATUS_OPTIONS = [
	{ value: "all", label: "All" },
	{ value: "pending", label: "Pending" },
	{ value: "overdue", label: "Overdue" },
	{ value: "paid", label: "Paid" },
];
const type = ref("all");
const status = ref("all");
const open = reactive({});

const keyed = computed(() => props.rows.map((r, i) => ({ ...r, _key: `fee-row-${i}` })));

// Same rules as the old page: a row without an academic year (re-exam fee, hostel fine…) shows under
// every year; the "Other" row (payments / refunds / credit not tied to a fee) has no type or status.
const grouped = computed(() => {
	const out = [];
	for (const group of ["Academic", "Non Academic", "Other"]) {
		const rows = keyed.value.filter((r) => {
			if (r.group !== group) return false;
			if (props.academicYear && r.academic_year && r.academic_year !== props.academicYear) return false;
			if (type.value !== "all" && r.group !== type.value) return false;
			return status.value === "all" || !r.status_key || r.status_key === status.value;
		});
		if (rows.length) out.push({ group, rows });
	}
	return out;
});
</script>
