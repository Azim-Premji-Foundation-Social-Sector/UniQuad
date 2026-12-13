<template>
	<div>
		<PageHeader title="Dashboard" :subtitle="`Welcome, ${userName}`">
			<template #actions>
				<Button variant="ghost" icon-left="lucide-refresh-cw" label="Refresh" :loading="data.loading" @click="data.reload()" />
			</template>
		</PageHeader>

		<div class="space-y-6">
			<div class="rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
				<div class="flex flex-wrap items-end gap-3">
					<RoundSelect v-model="round" label="Round" />
					<p class="pb-1.5 text-sm text-ink-gray-5">Candidates by stage<template v-if="round"> in this round</template><template v-else> in every round</template>. Click a card to see them.</p>
				</div>
			</div>

			<ErrorMessage v-if="data.error" :message="data.error" />
			<div v-if="!data.data" class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7">
				<Skeleton v-for="i in 7" :key="i" class="h-20 rounded-xl" />
			</div>
			<template v-else>
				<div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7" :class="data.loading ? 'opacity-60' : ''">
					<KpiCard label="Total Candidates" icon="lucide-users" :value="data.data.total" :to="listRoute([])" />
					<KpiCard v-for="s in stages" :key="s.label" :label="s.label" :icon="s.icon" :value="s.count" :title="s.hint" :to="listRoute(s.statuses)" />
				</div>
				<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
					<div v-for="t in tiles" :key="t.label" class="rounded-xl border border-outline-gray-2 bg-surface-base px-4 py-3 shadow-sm">
						<div class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ t.label }}</div>
						<div class="mt-1 text-xl font-bold tabular-nums text-ink-gray-9">{{ t.value }}</div>
						<div class="truncate text-xs text-ink-gray-5" :title="t.hint">{{ t.hint }}</div>
					</div>
				</div>

				<div class="grid grid-cols-1 gap-6 xl:grid-cols-2">
			<SectionCard title="By Status" icon="lucide-list-checks">
				<ul class="grid gap-x-6 sm:grid-cols-2">
					<li v-for="st in session.boot.statuses" :key="st" class="flex items-center justify-between border-b border-outline-gray-1 py-2">
						<StatusBadge :status="st" />
						<RouterLink :to="listRoute([st])" class="tabular-nums text-base-medium text-ink-gray-9 hover:underline">{{ data.data.by_status[st] || 0 }}</RouterLink>
					</li>
				</ul>
			</SectionCard>

			<SectionCard v-if="!round && data.data.rounds.length" title="Rounds" icon="lucide-calendar-range">
				<div class="overflow-x-auto">
					<table class="w-full min-w-[560px] text-sm">
						<thead class="text-left text-sm text-ink-gray-5">
							<tr><th class="py-2 pr-3 font-normal">Round</th><th v-for="s in STAGES.slice(0, 5)" :key="s.label" class="px-2 py-2 text-right font-normal">{{ s.label }}</th><th class="py-2 pl-2 text-right font-normal">Total</th></tr>
						</thead>
						<tbody class="divide-y divide-outline-gray-1">
							<tr v-for="r in data.data.rounds" :key="r.name">
								<td class="py-2 pr-3">
									<RouterLink v-if="can('rounds')" :to="{ name: 'round', params: { name: r.name } }" class="text-ink-gray-9 hover:underline">{{ r.name }}</RouterLink>
									<span v-else>{{ r.name }}</span>
								</td>
								<td v-for="s in STAGES.slice(0, 5)" :key="s.label" class="px-2 py-2 text-right tabular-nums text-ink-gray-7">{{ sum(r.by_status, s.statuses) || "—" }}</td>
								<td class="py-2 pl-2 text-right tabular-nums text-base-medium">{{ r.total }}</td>
							</tr>
						</tbody>
					</table>
				</div>
			</SectionCard>
				</div>
			</template>
		</div>
	</div>
</template>

<script setup>
import { Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, ref, watch } from "vue";
import SectionCard from "../components/common/SectionCard.vue";
import { money } from "../../shared/clat/format";
import KpiCard from "../components/common/KpiCard.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import RoundSelect from "../components/common/RoundSelect.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import { useAsync } from "../composables/useAsync";
import { STAGES } from "../config/statuses";
import { officeApi } from "../services/office";
import { can, session } from "../stores/session";

const round = ref("");
const data = useAsync(() => officeApi.overview(round.value));
watch(round, () => data.reload());

const userName = computed(() => session.boot.user.full_name || session.boot.user.name);
const pct = (n, d) => (d ? `${Math.round((n / d) * 100)}%` : "—");
const tiles = computed(() => {
	const d = data.data;
	const admitted = sum(d.by_status, ["Fee Paid", "Admission Confirmed", "Enrolled"]);
	return [
		{ label: "Fee received", value: money(d.fee_paid.amount), hint: `${d.fee_paid.count} candidates paid the University Fee` },
		{ label: "Fee due", value: money(d.fee_due.amount), hint: `${d.fee_due.count} candidates have the fee link` },
		{ label: "Admitted", value: pct(admitted, d.total), hint: `${admitted} of ${d.total} paid, reported or enrolled` },
		{ label: "To verify", value: sum(d.by_status, ["Form Submitted", "Interview Scheduled"]), hint: "Submitted forms and scheduled interviews" },
	];
});
const sum = (by, statuses) => statuses.reduce((t, s) => t + (by[s] || 0), 0);
const stages = computed(() => STAGES.map((s) => ({ ...s, count: sum(data.data.by_status, s.statuses) })));
const listRoute = (statuses) => ({
	name: "candidates",
	query: { ...(round.value ? { round: round.value } : {}), ...(statuses.length ? { status: statuses.join(",") } : {}) },
});
</script>
