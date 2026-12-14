<template>
	<div>
		<PageHeader title="Master" subtitle="Allotment-list rounds and their candidates">
			<template #actions>
				<Button icon-left="lucide-list" label="List view" :route="{ name: 'records', params: { recordKey: 'rounds' } }" />
				<Button v-if="can('round_create')" variant="solid" icon-left="lucide-plus" label="New round" :route="{ name: 'record', params: { recordKey: 'rounds', name: 'new' } }" />
			</template>
		</PageHeader>
		<div class="space-y-4">
		<ErrorMessage v-if="overview.error" :message="overview.error" />
		<div v-if="!session.boot.rounds.length" class="px-3 py-10 text-center text-p-sm text-ink-gray-4">No rounds yet. Use New round to add the first one.</div>
		<div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
			<RouterLink
				v-for="r in session.boot.rounds"
				:key="r.name"
				:to="{ name: 'round', params: { name: r.name } }"
				class="group rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-clat-accent/30 hover:shadow-md"
			>
				<div class="flex items-start justify-between gap-2">
					<div class="text-base font-semibold text-ink-gray-9 group-hover:text-clat-accent">{{ r.name }}</div>
					<Badge :label="r.status" :theme="r.status === 'Active' ? 'green' : 'gray'" />
				</div>
				<div class="mt-1 text-sm text-ink-gray-5">{{ r.programme_level === "PG" ? "LLM" : "BA LLB" }} · CLAT {{ r.clat_year }}</div>
				<div class="mt-3 flex items-baseline gap-2">
					<Skeleton v-if="!overview.data" class="h-6 w-16" />
					<template v-else>
						<span class="text-2xl-semibold tabular-nums text-ink-gray-9">{{ counts[r.name]?.total || 0 }}</span>
						<span class="text-sm text-ink-gray-5">candidates · {{ admitted(r.name) }} admitted</span>
					</template>
				</div>
			</RouterLink>
		</div>
		</div>
	</div>
</template>

<script setup>
import PageHeader from "../components/layout/PageHeader.vue";
import { Badge, Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed } from "vue";
import { useAsync } from "../composables/useAsync";
import { officeApi } from "../services/office";
import { can, session } from "../stores/session";

const overview = useAsync(() => officeApi.overview(""));
const counts = computed(() => Object.fromEntries((overview.data?.rounds || []).map((r) => [r.name, r])));
const admitted = (name) => ["Fee Paid", "Admission Confirmed", "Enrolled"].reduce((t, s) => t + (counts.value[name]?.by_status[s] || 0), 0);
</script>
