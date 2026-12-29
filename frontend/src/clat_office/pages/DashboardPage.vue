<template>
	<div>
		<PageHeader title="Dashboard">
			<template #meta>
				<p class="mt-0.5 text-sm text-ink-gray-7">
					<template v-if="d">{{ d.total }} candidates{{ round ? "" : ` in ${roundCount} rounds` }}</template><template v-else>Admissions at a glance</template><template v-if="updatedAt"> · Updated {{ updatedAt }}</template>
				</p>
			</template>
			<template #actions>
				<RoundSelect v-model="round" aria-label="Round" class="max-sm:!w-[calc(100vw-9.5rem)] sm:!w-72" />
				<Button icon-left="lucide-refresh-cw" label="Refresh" :loading="data.loading" @click="data.reload()" />
			</template>
		</PageHeader>

		<div class="space-y-4 sm:space-y-5">
			<div v-if="data.error" class="flex flex-wrap items-center gap-3 rounded-xl border border-outline-red-1 bg-surface-red-1 px-4 py-3">
				<ErrorMessage :message="data.error" class="flex-1" />
				<Button label="Try again" icon-left="lucide-rotate-cw" @click="data.reload()" />
			</div>

			<!-- first load: the same shapes as the page -->
			<template v-if="!data.data && !data.error">
				<div class="grid grid-cols-2 gap-3 xl:grid-cols-4"><Skeleton v-for="i in 4" :key="i" class="h-[7.5rem] rounded-xl" /></div>
				<Skeleton class="h-44 rounded-xl" />
				<Skeleton class="h-96 rounded-xl" />
			</template>

			<template v-else-if="data.data">
				<div class="space-y-4 transition-opacity sm:space-y-5" :class="data.loading ? 'opacity-60' : ''" :aria-busy="data.loading">
					<!-- what needs action first, then money: 2 x 2 on phone and tablet, 4 in a row on desktop -->
					<div class="grid grid-cols-2 gap-3 xl:grid-cols-4">
						<KpiCard label="Candidates" icon="lucide-users" :value="d.total" :hint="round ? 'In this round' : `In ${roundCount} rounds`" :to="routeFor([])" />
						<KpiCard label="To verify" icon="lucide-file-search" :value="toVerify" :attention="toVerify > 0" :hint="verifyHint" :to="routeFor(VERIFY)" />
						<KpiCard label="Fee due" icon="lucide-receipt-indian-rupee" :value="moneyShort(d.fee_due.amount, unit)" :value-title="money(d.fee_due.amount)" :hint="d.fee_due.count ? `${d.fee_due.count} candidates yet to pay` : 'Nothing due'" :to="routeFor(['Fee Pending'])" />
						<KpiCard label="Fee received" icon="lucide-indian-rupee" :value="moneyShort(d.fee_paid.amount, unit)" :value-title="money(d.fee_paid.amount)" :progress="paidShare" :hint="paidShare === null ? `${d.fee_paid.count} paid` : `${d.fee_paid.count} of ${d.fee_paid.count + d.fee_due.count} paid (${Math.round(paidShare)}%)`" :to="routeFor([], { university_fee_status: 'Paid' })" />
					</div>

					<PipelineCard :stages="stages" :attention="VERIFY" :by-status="d.by_status" :total="d.total" :route-for="routeFor" />

					<!-- every round at a glance (all rounds view only; a picked round is the whole page already) -->
					<RoundsTable v-if="!round && d.rounds.length" :rounds="d.rounds" :stages="STAGES" :route-for="routeFor" />
				</div>
			</template>
		</div>
	</div>
</template>

<script setup>
import { Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, ref, watch } from "vue";
import KpiCard from "../components/common/KpiCard.vue";
import RoundSelect from "../components/common/RoundSelect.vue";
import PipelineCard from "../components/dashboard/PipelineCard.vue";
import RoundsTable from "../components/dashboard/RoundsTable.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import { useAsync } from "../composables/useAsync";
import { STAGES } from "../config/statuses";
import { officeApi } from "../services/office";
import { money, moneyShort, moneyUnit } from "../../shared/clat/format";

const VERIFY = ["Form Submitted", "Interview Scheduled"];

const round = ref("");
const updatedAt = ref("");
const data = useAsync(async () => {
	const res = await officeApi.overview(round.value);
	updatedAt.value = new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
	return res;
});
watch(round, () => data.reload());

const d = computed(() => data.data);
const roundCount = computed(() => d.value?.rounds.length || 0);
const sum = (by, statuses) => statuses.reduce((t, s) => t + (by[s] || 0), 0);
const toVerify = computed(() => sum(d.value.by_status, VERIFY));
// what the To verify number is made of, e.g. "14 forms, 10 interviews"
const verifyHint = computed(() => {
	if (!toVerify.value) return "Nothing waiting";
	const [forms, interviews] = VERIFY.map((s) => d.value.by_status[s] || 0);
	return [forms && `${forms} form${forms > 1 ? "s" : ""}`, interviews && `${interviews} interview${interviews > 1 ? "s" : ""}`].filter(Boolean).join(", ");
});
// both fee cards in one unit (₹ 18.9 L next to ₹ 107.5 L, not ₹ 1.07 Cr)
const unit = computed(() => moneyUnit(d.value.fee_due.amount, d.value.fee_paid.amount));
// candidates who paid, of those who paid or have the fee link
const paidShare = computed(() => {
	const n = d.value.fee_paid.count + d.value.fee_due.count;
	return n ? (d.value.fee_paid.count / n) * 100 : null;
});
const stages = computed(() => STAGES.map((s) => ({ ...s, count: sum(d.value.by_status, s.statuses) })));

// The Candidates list with the same round plus the clicked bucket (statuses and/or a field filter)
const routeFor = (statuses, extra = {}) => {
	const r = typeof extra === "string" ? extra : round.value;
	const fields = typeof extra === "string" ? {} : extra;
	return { name: "candidates", query: { ...(r ? { round: r } : {}), ...(statuses.length ? { status: statuses.join(",") } : {}), ...fields } };
};
</script>
