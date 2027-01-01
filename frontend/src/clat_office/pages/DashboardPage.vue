<template>
	<div>
		<PageHeader title="Dashboard">
			<template #meta>
				<p class="mt-0.5 text-sm text-ink-gray-7">
					<template v-if="d">{{ d.total }} candidates{{ round ? "" : ` in ${roundCount} rounds` }}</template><template v-else>Admissions at a glance</template><template v-if="updatedAt"> · Updated {{ updatedAt }}</template>
				</p>
			</template>
			<template #actions>
				<div class="w-[calc(100vw-9.5rem)] sm:w-72"><RoundSelect v-model="picked" multiple aria-label="Round" /></div>
				<Button icon-left="lucide-refresh-cw" label="Refresh" :loading="data.loading" @click="data.reload()" />
			</template>
		</PageHeader>

		<div class="space-y-5 sm:space-y-6">
			<div v-if="data.error" class="flex flex-wrap items-center gap-3 rounded-xl border border-outline-red-1 bg-surface-red-1 px-4 py-3">
				<ErrorMessage :message="data.error" class="flex-1" />
				<Button label="Try again" icon-left="lucide-rotate-cw" @click="data.reload()" />
			</div>

			<!-- first load: the same shapes as the page -->
			<template v-if="!data.data && !data.error">
				<div class="grid grid-cols-2 gap-3 sm:gap-5 xl:grid-cols-4"><Skeleton v-for="i in 4" :key="i" class="h-36 rounded-xl" /></div>
				<div class="grid gap-5 sm:gap-6 xl:grid-cols-3"><Skeleton class="h-96 rounded-xl xl:col-span-2" /><Skeleton class="h-96 rounded-xl" /></div>
			</template>

			<template v-else-if="data.data">
				<div class="space-y-5 transition-opacity sm:space-y-6" :class="data.loading ? 'opacity-60' : ''" :aria-busy="data.loading">
					<!-- the four figures, one card each: 2 x 2 on phone and tablet, one row on desktop -->
					<div class="grid grid-cols-2 gap-3 sm:gap-5 xl:grid-cols-4">
						<KpiTile label="Candidates" :value="d.total" :muted="!d.total" :hint="round ? 'In this round' : `${activeRounds} active of ${roundCount} rounds`" :to="routeFor([])" />
						<KpiTile label="Office to-do" :value="todo" :muted="!todo" :attention="todo > 0" :hint="todoHint" :to="routeFor(OFFICE_TODO)" />
						<KpiTile label="Fee due" :value="moneyShort(d.fee_due.amount, unit)" :muted="!d.fee_due.amount" :value-title="money(d.fee_due.amount)" :hint="d.fee_due.count ? `${d.fee_due.count} candidates yet to pay` : 'Nothing due'" :to="routeFor(['Fee Pending'])" />
						<KpiTile label="Fee received" :value="moneyShort(d.fee_paid.amount, unit)" :muted="!d.fee_paid.amount" :value-title="money(d.fee_paid.amount)" :progress="paidShare" :hint="paidShare === null ? `${d.fee_paid.count} paid` : `${d.fee_paid.count} of ${d.fee_paid.count + d.fee_due.count} paid (${Math.round(paidShare)}%)`" :to="routeFor([], { university_fee_status: 'Paid' })" />
					</div>

					<!-- where candidates are, beside what to do next (that comes first on smaller screens) -->
					<div class="grid items-stretch gap-5 sm:gap-6 xl:grid-cols-3">
						<PipelineCard class="xl:col-span-2" :stages="stages" :by-status="d.by_status" :total="d.total" :route-for="routeFor" />
						<AttentionCard class="max-xl:order-first" :by-status="d.by_status" :route-for="routeFor" />
					</div>

					<!-- every round at a glance; with one round picked the page itself is that -->
					<RoundsTable v-if="!round && d.rounds.length" :rounds="d.rounds" :stages="STAGES" :verify="VERIFY" :route-for="routeFor" />
				</div>
			</template>
		</div>
	</div>
</template>

<script setup>
import { Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, ref, watch } from "vue";
import RoundSelect from "../components/common/RoundSelect.vue";
import AttentionCard from "../components/dashboard/AttentionCard.vue";
import KpiTile from "../components/dashboard/KpiTile.vue";
import PipelineCard from "../components/dashboard/PipelineCard.vue";
import RoundsTable from "../components/dashboard/RoundsTable.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import { useAsync } from "../composables/useAsync";
import { OFFICE_TODO, STAGES } from "../config/statuses";
import { officeApi } from "../services/office";
import { session } from "../stores/session";
import { money, moneyShort, moneyUnit } from "../../shared/clat/format";

const VERIFY = ["Form Submitted", "Interview Scheduled"];

const picked = ref([]); // the Round filter; none: every round
const round = computed(() => (picked.value.length === 1 ? picked.value[0] : "")); // one round: the page is about it
const updatedAt = ref("");
const data = useAsync(async () => {
	const res = await officeApi.overview(picked.value);
	updatedAt.value = new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
	return res;
}, { cacheKey: () => `overview:${picked.value.join("\n")}` });
watch(picked, () => data.reload());

const d = computed(() => data.data);
const roundCount = computed(() => d.value?.rounds.length || 0);
// rounds with candidates that are still Active (status from the boot round list)
const activeRounds = computed(() => {
	const active = new Set((session.boot.rounds || []).filter((r) => r.status === "Active").map((r) => r.name));
	return (d.value?.rounds || []).filter((r) => active.has(r.name)).length;
});
const sum = (by, statuses) => statuses.reduce((t, s) => t + (by[s] || 0), 0);
// Office to-do: every status where the office acts next (the same total as Needs attention);
// the hint names the parts, e.g. "24 to verify · 2 to review · 3 to mark reported"
const todo = computed(() => sum(d.value.by_status, OFFICE_TODO));
const todoHint = computed(() => {
	if (!todo.value) return "Nothing waiting";
	const by = d.value.by_status;
	const verify = sum(by, VERIFY);
	return [verify && `${verify} to verify`, by["Correction Review"] && `${by["Correction Review"]} to review`, by["Fee Paid"] && `${by["Fee Paid"]} to mark reported`].filter(Boolean).join(" · ");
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
	const r = typeof extra === "string" ? [extra] : picked.value;
	const fields = typeof extra === "string" ? {} : extra;
	return { name: "candidates", query: { ...(r.length ? { round: r } : {}), ...(statuses.length ? { status: statuses.join(",") } : {}), ...fields } };
};
</script>
