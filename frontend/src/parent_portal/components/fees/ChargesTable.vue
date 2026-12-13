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

		<div
			v-if="grouped.length"
			class="hidden gap-x-4 border-t border-pp-border px-5 py-2 text-2xs font-bold uppercase tracking-[0.06em] text-ink-gray-5 lg:grid lg:grid-cols-[minmax(0,2fr)_110px_repeat(3,minmax(0,100px))_110px_minmax(0,220px)]"
			aria-hidden="true"
		>
			<span>Fee</span><span>Due date</span><span class="text-right">Amount</span><span class="text-right">Scholarship</span>
			<span class="text-right">Outstanding</span><span>Status</span><span class="text-right">Documents</span>
		</div>
		<template v-for="g in grouped" :key="g.group">
			<div class="flex items-center justify-between border-y border-pp-border bg-surface-gray-1 px-4 py-2 text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-6 sm:px-5">
				<span>{{ g.group === "Other" ? "Payments, refunds and credit" : g.group }}</span><span>{{ g.rows.length }}</span>
			</div>
			<ul>
				<li v-for="(r, i) in g.rows" :key="`${g.group}-${i}`" class="border-b border-pp-border last:border-b-0">
					<div class="grid items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-5 lg:grid-cols-[minmax(0,2fr)_110px_repeat(3,minmax(0,100px))_110px_minmax(0,220px)]">
						<!-- Component -->
						<div class="min-w-0">
							<div class="flex items-center gap-2">
								<span class="min-w-0 break-words text-base-semibold text-ink-gray-9">{{ r.component }}</span>
								<button
									v-if="r.details.length"
									type="button"
									class="inline-flex shrink-0 items-center gap-0.5 rounded-full border border-pp-border px-1.5 text-xs text-ink-gray-6 hover:bg-surface-gray-2"
									:aria-expanded="isOpen(g.group, i)"
									:title="'Payments, refunds and scholarships for this fee'"
									@click="toggle(g.group, i)"
								>
									<span :class="['lucide-chevron-down size-3.5 transition-transform', isOpen(g.group, i) ? 'rotate-180' : '']" aria-hidden="true" />{{ r.details.length }}
								</button>
							</div>
							<div class="truncate text-xs text-ink-gray-5" :title="r.sub">{{ r.sub }}</div>
						</div>
						<template v-if="r.group !== 'Other'">
							<!-- Figures: labelled on phones, columns on desktop -->
							<div class="grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-4 lg:contents">
								<Figure label="Due" :value="r.due_date_fmt || '—'" :hint="r.status_key === 'overdue' && r.days_overdue ? `${r.days_overdue}d overdue` : ''" />
								<Figure label="Amount" :value="r.gross_fmt" num />
								<Figure label="Scholarship" :value="r.waiver > 0 ? `−${r.waiver_fmt}` : '—'" num />
								<Figure label="Outstanding" :value="r.outstanding_fmt" num :danger="r.outstanding > 0" />
							</div>
							<div class="flex items-center gap-2 lg:block">
								<StatusBadge v-if="r.status" :status="r.status" />
								<span v-if="r.paid > 0" class="text-xs text-ink-gray-5 lg:mt-1 lg:block">Paid {{ r.paid_fmt }}</span>
							</div>
							<ChargeActions :row="r" :student="student" :payment-enabled="paymentEnabled" :busy="busy" align="end" @pay-invoice="(inv) => $emit('pay-invoice', inv)" />
						</template>
					</div>
					<div v-if="isOpen(g.group, i) || r.group === 'Other'" class="bg-surface-gray-1 px-4 pb-1 sm:px-5" :class="r.group === 'Other' ? '' : 'pt-1'">
						<ChargeDetails :details="r.details" :student="student" />
					</div>
				</li>
			</ul>
		</template>
		<EmptyState v-if="!grouped.length" compact icon="lucide-filter" title="No fees match these filters" />
	</div>
</template>

<script setup>
import { computed, h, reactive, ref } from "vue";
import { TabButtons } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import ChargeActions from "./ChargeActions.vue";
import ChargeDetails from "./ChargeDetails.vue";

const props = defineProps({
	// charge rows from get_fees (Academic, Non Academic, Other)
	rows: { type: Array, default: () => [] },
	student: { type: String, required: true },
	// "" = all academic years
	academicYear: { type: String, default: "" },
	paymentEnabled: { type: Boolean, default: false },
	busy: { type: String, default: "" },
});
defineEmits(["pay-invoice"]);

const TYPE_OPTIONS = [
	{ value: "all", label: "All" },
	{ value: "Academic", label: "Academic" },
	{ value: "Non Academic", label: "Non academic" },
];
const STATUS_OPTIONS = [
	{ value: "all", label: "All" },
	{ value: "pending", label: "Pending" },
	{ value: "overdue", label: "Overdue" },
	{ value: "paid", label: "Paid" },
];
const type = ref("all");
const status = ref("all");

const grouped = computed(() => {
	const order = ["Academic", "Non Academic", "Other"];
	const out = [];
	for (const group of order) {
		const rows = props.rows.filter((r) => {
			if (r.group !== group) return false;
			// A row without an academic year (re-exam fee, hostel fine…) shows under every year
			if (props.academicYear && r.academic_year && r.academic_year !== props.academicYear) return false;
			if (group === "Other") return type.value === "all" && status.value === "all";
			return (type.value === "all" || r.group === type.value) && (status.value === "all" || r.status_key === status.value);
		});
		if (rows.length) out.push({ group, rows });
	}
	return out;
});

const open = reactive({});
const isOpen = (g, i) => !!open[`${g}-${i}`];
const toggle = (g, i) => (open[`${g}-${i}`] = !open[`${g}-${i}`]);

// One figure: label above the value on phones, a plain column cell on desktop
const Figure = (p) =>
	h("div", { class: ["min-w-0", p.num ? "lg:text-right" : ""] }, [
		h("div", { class: "text-2xs uppercase tracking-[0.04em] text-ink-gray-5 lg:hidden" }, p.label),
		h("div", { class: ["truncate tabular-nums", p.danger ? "font-semibold text-pp-danger" : "text-ink-gray-8"] }, p.value),
		p.hint ? h("div", { class: "text-xs text-pp-danger" }, p.hint) : null,
	]);
Figure.props = ["label", "value", "hint", "num", "danger"];
</script>
