<template>
	<div>
		<PageHeader title="Master" subtitle="Allotment-list rounds and their candidates">
			<template #actions>
				<Button icon-left="lucide-list" label="List view" :route="{ name: 'records', params: { recordKey: 'rounds' } }" />
				<Button v-if="can('round_create')" variant="solid" icon-left="lucide-plus" label="New round" :route="{ name: 'record', params: { recordKey: 'rounds', name: 'new' } }" />
			</template>
		</PageHeader>
		<div class="space-y-4">
		<!-- the same filter card as the other office lists; filters stay in the address (?q, programme, year, list, status) -->
		<div v-if="allRounds.length" class="flex flex-wrap items-end gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
			<FormControl v-model="filters.q" type="search" label="Search" placeholder="Round name" class="w-full sm:w-64" />
			<FormControl v-model="filters.programme" type="select" label="Programme" :options="optionsFor('clat_programme', 'All programmes')" class="w-full sm:w-44" />
			<FormControl v-model="filters.year" type="select" label="CLAT year" :options="optionsFor('clat_year', 'All years')" class="w-full sm:w-36" />
			<FormControl v-model="filters.list" type="select" label="Allotment list" :options="optionsFor('allotment_list', 'All lists')" class="w-full sm:w-40" />
			<FormControl v-model="filters.status" type="select" label="Status" :options="optionsFor('status', 'All statuses')" class="w-full sm:w-40" />
			<Button v-if="active" variant="ghost" icon-left="lucide-x" label="Clear filters" @click="clear" />
			<span class="ml-auto self-center text-sm text-ink-gray-5" aria-live="polite">{{ shown.length === allRounds.length ? `${allRounds.length} rounds` : `${shown.length} of ${allRounds.length} rounds` }}</span>
		</div>
		<ErrorMessage v-if="overview.error" :message="overview.error" />
		<div v-if="!allRounds.length" class="px-3 py-10 text-center text-p-sm text-ink-gray-4">No rounds yet. Use New round to add the first one.</div>
		<div v-else-if="!shown.length" class="px-3 py-10 text-center text-p-sm text-ink-gray-4">
			No rounds match these filters.
			<Button variant="ghost" size="sm" label="Clear filters" @click="clear" />
		</div>
		<div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
			<RouterLink
				v-for="r in shown"
				:key="r.name"
				:to="{ name: 'round', params: { name: r.name } }"
				class="group rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-clat-accent/30 hover:shadow-md"
			>
				<div class="flex items-start justify-between gap-2">
					<div class="text-base font-semibold text-ink-gray-9 group-hover:text-clat-accent">{{ r.name }}</div>
					<Badge :label="r.status" :theme="r.status === 'Active' ? 'green' : 'gray'" />
				</div>
				<div class="mt-1 text-sm text-ink-gray-5">{{ r.clat_programme }} · CLAT {{ r.clat_year }}</div>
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
import { Badge, Button, ErrorMessage, FormControl, Skeleton } from "frappe-ui";
import { computed, reactive, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAsync } from "../composables/useAsync";
import { officeApi } from "../services/office";
import { can, session } from "../stores/session";

const route = useRoute();
const router = useRouter();
const allRounds = computed(() => session.boot.rounds || []);

// Filters over the rounds the boot already lists (the user's permitted rounds), so no extra request.
// Each picker offers only the values that occur; the address keeps them for Back and shared links.
const KEYS = ["q", "programme", "year", "list", "status"];
const fromQuery = () => Object.fromEntries(KEYS.map((k) => [k, String(route.query[k] || "")]));
const filters = reactive(fromQuery());
const FIELD = { programme: "clat_programme", year: "clat_year", list: "allotment_list", status: "status" };
const LIST_ORDER = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Special"];

function optionsFor(field, all) {
	let values = [...new Set(allRounds.value.map((r) => r[field]).filter((v) => v !== null && v !== undefined && v !== ""))].map(String);
	if (field === "clat_year") values.sort((a, b) => b - a);
	else if (field === "allotment_list") values.sort((a, b) => LIST_ORDER.indexOf(a) - LIST_ORDER.indexOf(b));
	else values.sort();
	return [{ label: all, value: "" }, ...values.map((v) => ({ label: v, value: v }))];
}

const shown = computed(() => {
	const q = filters.q.trim().toLowerCase();
	return allRounds.value.filter(
		(r) =>
			(!q || r.name.toLowerCase().includes(q)) &&
			Object.entries(FIELD).every(([key, field]) => !filters[key] || String(r[field] ?? "") === filters[key]),
	);
});
const active = computed(() => Object.values(filters).some(Boolean));

function clear() {
	for (const k of Object.keys(filters)) filters[k] = "";
}

watch(filters, () => {
	const query = { ...route.query };
	for (const [k, v] of Object.entries(filters)) {
		if (v) query[k] = v;
		else delete query[k];
	}
	router.replace({ query });
});

const overview = useAsync(() => officeApi.overview(""));
const counts = computed(() => Object.fromEntries((overview.data?.rounds || []).map((r) => [r.name, r])));
const admitted = (name) => ["Fee Paid", "Admission Confirmed", "Enrolled"].reduce((t, s) => t + (counts.value[name]?.by_status[s] || 0), 0);
</script>
