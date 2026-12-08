<template>
	<!-- The student's applications, newest first: status, type, company, applied date, remarks -->
	<SectionCard title="My Applications" icon="lucide-clipboard-list" flush>
		<template #actions><span class="rounded-full bg-sp-accent-soft px-2.5 py-0.5 text-sm-semibold text-sp-accent" :aria-label="`${rows.length} applications`">{{ rows.length }}</span></template>
		<EmptyState v-if="!rows.length" compact icon="lucide-inbox" title="No applications yet" description="Apply to open opportunities above." />
		<ul v-else class="divide-y divide-sp-border">
			<li v-for="a in rows" :key="a.name" class="space-y-1 px-4 py-3.5">
				<div class="flex flex-wrap items-center gap-1.5">
					<StatusBadge :status="a.status" />
					<StatusBadge v-if="a.type" :status="a.type" tone="neutral" :icon="false" />
				</div>
				<div class="break-words text-sm-semibold text-ink-gray-9">{{ a.company_name }}</div>
				<div class="break-words text-xs text-ink-gray-5">
					Applied: {{ formatDate(a.applied_on) }}<template v-if="a.remarks"> · {{ short(a.remarks) }}</template>
				</div>
			</li>
		</ul>
	</SectionCard>
</template>

<script setup>
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import { formatDate } from "../../utils/format";

defineProps({
	rows: { type: Array, required: true }, // get_placement().applications
});

const short = (text) => (text.length > 80 ? text.slice(0, 80) + "…" : text);
</script>
