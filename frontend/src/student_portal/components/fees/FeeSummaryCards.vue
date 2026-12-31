<template>
	<!-- Total levied / Settled / Scholarship / Outstanding. Each opens its Academic and
	     Non Academic split; Outstanding carries "Pay All". -->
	<div class="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
		<button
			v-for="c in tiles"
			:key="c.key"
			type="button"
			class="flex min-h-[88px] min-w-0 flex-col rounded-5 border border-sp-border bg-surface-gray-1 p-3.5 text-left transition-colors hover:border-sp-accent-mid"
			aria-haspopup="dialog"
			@click="drill = c.key"
		>
			<span class="flex items-center gap-1 text-2xs font-bold uppercase tracking-[0.05em] text-ink-gray-5">
				{{ c.label }}<span class="lucide-external-link size-3" aria-hidden="true" />
			</span>
			<span class="mt-1 break-words text-xl-bold sm:text-2xl-bold" :class="c.cls">{{ c.value }}</span>
			<span class="mt-0.5 text-xs text-ink-gray-6">{{ c.sub }}</span>
		</button>
	</div>
	<div v-if="payAll" class="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-5 border border-sp-accent-mid bg-sp-accent-soft px-3.5 py-2.5">
		<span class="text-sm text-ink-gray-8"><strong>{{ payAll.total_fmt }}</strong> due across {{ plural(payAll.names.length, "charge") }}</span>
		<Button
			variant="solid"
			class="sp-btn-brand"
			size="lg"
			icon-left="lucide-wallet"
			:label="`Pay All · ${payAll.total_fmt}`"
			:aria-label="`Pay all ${payAll.total_fmt} due across ${plural(payAll.names.length, 'charge')}`"
			:loading="paying"
			:disabled="busy"
			@click="$emit('pay-all')"
		/>
	</div>

	<Dialog :open="!!drill" :title="current?.label" size="lg" @update:open="(v) => !v && (drill = '')">
			<div v-if="current" class="max-h-[60vh] space-y-4 overflow-y-auto overscroll-contain">
				<div v-if="drill === 'outstanding' && payAll" class="flex flex-wrap items-center justify-between gap-2 rounded-5 bg-sp-accent-soft px-3 py-2">
					<span class="text-sm"><strong>{{ payAll.total_fmt }}</strong> due across {{ plural(payAll.names.length, "charge") }}</span>
					<Button variant="solid" class="sp-btn-brand" icon-left="lucide-wallet" label="Pay All" :disabled="busy" @click="payFromDrill" />
				</div>
				<section v-for="g in current.groupsShown" :key="g.label">
					<div class="flex items-center justify-between text-base-semibold text-ink-gray-9">
						<span>{{ g.label }}</span><span>{{ current.groupValue(g) }}</span>
					</div>
					<div class="mb-1.5 text-xs text-ink-gray-5">{{ current.groupSub(g) }}</div>
					<ul class="divide-y divide-sp-border rounded-5 border border-sp-border">
						<li v-for="(r, i) in items(g.label)" :key="i" class="flex items-start justify-between gap-3 px-3 py-2">
							<span class="min-w-0">
								<span class="block break-words text-sm-medium text-ink-gray-9">{{ r.component }}</span>
								<span class="block break-words text-xs text-ink-gray-5">{{ r.sub }}<template v-if="r.due_date_fmt"> · Due {{ r.due_date_fmt }}</template></span>
							</span>
							<span class="flex shrink-0 flex-col items-end gap-1 text-sm-semibold text-ink-gray-8">
								{{ current.amount(r) }}
								<StatusBadge v-if="drill === 'outstanding' && r.status" :status="r.status" />
							</span>
						</li>
						<li v-if="!items(g.label).length" class="px-3 py-2 text-sm text-ink-gray-5">{{ current.empty }}</li>
					</ul>
				</section>
			</div>
	</Dialog>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, Dialog } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import { plural } from "../../utils/format";

const props = defineProps({
	// charge_cards: [Overall, Academic?, Non Academic?]
	cards: { type: Array, default: () => [] },
	// charge rows (all, unfiltered)
	rows: { type: Array, default: () => [] },
	// { names, items, total, total_fmt } or null
	payAll: { type: Object, default: null },
	paying: { type: Boolean, default: false },
	// another payment is running
	busy: { type: Boolean, default: false },
});
const emit = defineEmits(["pay-all"]);

const groups = computed(() => props.cards.slice(1));
const drill = ref("");

const DRILLS = {
	total: { label: "Total Levied", filter: () => true, amount: (r) => r.gross_fmt, groupValue: (g) => g.total_fmt, groupSub: (g) => plural(g.count, "charge"), empty: "Nothing here" },
	paid: { label: "Settled", filter: (r) => r.paid > 0, amount: (r) => r.paid_fmt, groupValue: (g) => g.paid_fmt, groupSub: (g) => `${g.paid_count} fully paid`, empty: "No payments yet" },
	waived: {
		label: "Scholarship",
		filter: (r) => r.waiver > 0,
		amount: (r) => `−${r.waiver_fmt}`,
		groupValue: (g) => g.waived_fmt,
		groupSub: () => "Applied to academic fees",
		empty: "No scholarship applied",
		academicOnly: true,
	},
	outstanding: {
		label: "Outstanding",
		filter: (r) => r.outstanding > 0,
		amount: (r) => r.outstanding_fmt,
		groupValue: (g) => g.outstanding_fmt,
		groupSub: (g) => (g.overdue ? `${g.overdue} overdue` : g.pending ? `${g.pending} pending` : "all clear"),
		empty: "Nothing outstanding",
	},
};

const current = computed(() => {
	const d = DRILLS[drill.value];
	if (!d) return null;
	return { ...d, groupsShown: d.academicOnly ? groups.value.filter((g) => g.label === "Academic") : groups.value };
});
const items = (group) => props.rows.filter((r) => r.group === group && current.value.filter(r));

function payFromDrill() {
	drill.value = "";
	emit("pay-all");
}

const tiles = computed(() => {
	const o = props.cards[0] || {};
	return [
		{ key: "total", label: "Total Levied", value: o.total_fmt, sub: plural(o.count || 0, "charge"), cls: "text-sp-accent" },
		{ key: "paid", label: "Settled", value: o.paid_fmt, sub: `${o.paid_count || 0} paid`, cls: "text-ink-gray-9" },
		{ key: "waived", label: "Scholarship", value: o.waived_fmt, sub: "Applied to academic fees", cls: "text-ink-gray-9" },
		{
			key: "outstanding",
			label: "Outstanding",
			value: o.outstanding_fmt,
			sub: o.overdue ? `${o.overdue} overdue` : o.pending ? `${o.pending} pending` : "all clear",
			cls: o.outstanding > 0 ? "text-sp-danger" : "text-ink-gray-9",
		},
	];
});
</script>
