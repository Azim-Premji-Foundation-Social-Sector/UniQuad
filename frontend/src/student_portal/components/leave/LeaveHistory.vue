<template>
	<!-- My leave history with All / Pending / Approved / Rejected filter -->
	<SectionCard title="My leave history" icon="lucide-history" flush>
		<template #actions>
			<span class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs font-semibold text-ink-gray-7">{{ shown.length }}</span>
		</template>
		<div class="sp-scroll-x border-b border-sp-border px-4 py-2.5">
			<TabButtons v-model="filter" :options="tabs" />
		</div>

		<EmptyState v-if="!requests.length" icon="lucide-calendar-x" title="No leave requests yet" description="Use the form above to apply for leave." />
		<EmptyState v-else-if="!shown.length" compact icon="lucide-filter-x" title="No requests match this filter." />
		<ul v-else class="divide-y divide-sp-border">
			<li v-for="r in shown" :key="r.name" class="px-4 py-4">
				<div class="flex flex-wrap items-start justify-between gap-3">
					<div class="min-w-0 flex-1">
						<div class="mb-1.5 flex flex-wrap items-center gap-1.5">
							<StatusBadge :status="r.status" />
							<span v-if="r.days" class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs font-semibold text-ink-gray-7">{{ plural(r.days, "day") }}</span>
						</div>
						<div class="text-base-semibold text-ink-gray-9">{{ formatDate(r.from_date) }} → {{ formatDate(r.to_date) }}</div>
						<div class="mt-1 text-xs text-ink-gray-5">
							Ref: <strong class="text-ink-gray-7">{{ r.name }}</strong> · Submitted: {{ formatDate(r.submitted_on) }}
							<template v-if="r.reviewed_on"> · Reviewed: {{ formatDate(r.reviewed_on) }}</template>
						</div>
						<p v-if="r.reason" class="mt-1.5 whitespace-pre-line break-words text-sm text-ink-gray-6">{{ r.reason }}</p>
					</div>
					<span v-if="NOTE[r.status]" class="inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1 text-xs" :class="NOTE[r.status].cls">
						<span :class="[NOTE[r.status].icon, 'size-3.5']" aria-hidden="true" />{{ NOTE[r.status].text }}
					</span>
				</div>
				<div v-if="r.admin_remarks" class="mt-2.5 flex items-start gap-1.5 rounded-4 border border-sp-border bg-surface-gray-1 px-3 py-2 text-sm text-ink-gray-8">
					<span class="lucide-message-square mt-0.5 size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
					<span class="min-w-0 break-words"><strong>Remarks:</strong> {{ r.admin_remarks }}</span>
				</div>
			</li>
		</ul>
	</SectionCard>
</template>

<script setup>
import { computed, ref } from "vue";
import { TabButtons } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import { formatDate, plural } from "../../utils/format";

const props = defineProps({
	// [{ name, from_date, to_date, days, reason, status, submitted_on, reviewed_on, admin_remarks }]
	requests: { type: Array, default: () => [] },
	// { total, Pending, Approved, Rejected }
	counts: { type: Object, default: () => ({}) },
});

const filter = ref("all");
const tabs = computed(() => [
	{ value: "all", label: `All (${props.counts.total || 0})` },
	{ value: "Pending", label: `Pending (${props.counts.Pending || 0})` },
	{ value: "Approved", label: `Approved (${props.counts.Approved || 0})` },
	{ value: "Rejected", label: `Rejected (${props.counts.Rejected || 0})` },
]);
const shown = computed(() => (filter.value === "all" ? props.requests : props.requests.filter((r) => r.status === filter.value)));

const NOTE = {
	Pending: { text: "Awaiting review", icon: "lucide-hourglass", cls: "bg-sp-warning-soft text-sp-warning" },
	Approved: { text: "Leave granted", icon: "lucide-circle-check", cls: "bg-sp-success-soft text-sp-success" },
	Rejected: { text: "Not approved", icon: "lucide-ban", cls: "bg-sp-danger-soft text-sp-danger" },
};
</script>
