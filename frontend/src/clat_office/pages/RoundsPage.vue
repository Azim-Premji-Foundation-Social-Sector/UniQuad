<template>
	<div>
		<PageHeader title="Master" subtitle="Allotment-list rounds and their candidates">
			<template #actions>
				<!-- phones always show cards, so there is nothing to switch -->
				<TabButtons v-if="!phone" v-model="view" :options="VIEWS" aria-label="View" />
				<Button v-if="meta?.can.export && shown.length" icon-left="lucide-download" label="Export CSV" @click="exportCsv(sorted)" />
				<Button v-if="can('round_create')" variant="solid" icon-left="lucide-plus" label="New round" :route="{ name: 'record', params: { recordKey: 'rounds', name: 'new' } }" />
			</template>
		</PageHeader>
		<div class="space-y-4">
			<!-- the same filter card as the other office lists; filters stay in the address (?q, programme, year, list, status, cf) -->
			<FilterCard v-if="allRounds.length" :active="active">
				<template #search>
					<FormControl v-model="filters.q" type="search" label="Search" placeholder="Round name" class="w-full sm:w-64">
						<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
					</FormControl>
				</template>
				<div class="w-full sm:w-44"><MultiFilter v-model="filters.programme" label="Programme" :options="optionsFor('clat_programme')" placeholder="All programmes" /></div>
				<div class="w-full sm:w-36"><MultiFilter v-model="filters.year" label="CLAT year" :options="optionsFor('clat_year')" placeholder="All years" /></div>
				<div class="w-full sm:w-40"><MultiFilter v-model="filters.list" label="Allotment list" :options="optionsFor('allotment_list')" placeholder="All lists" /></div>
				<div class="w-full sm:w-40"><MultiFilter v-model="filters.status" label="Status" :options="optionsFor('status')" placeholder="All statuses" /></div>
				<ListFilters v-model:custom="customRows" :fields="[]" :values="{}" :custom-fields="customFields" :active="active" @clear="clear" />
				<span class="ml-auto self-center text-sm text-ink-gray-6" aria-live="polite">{{ shown.length === allRounds.length ? `${allRounds.length} rounds` : `${shown.length} of ${allRounds.length} rounds` }}</span>
			</FilterCard>
			<ErrorMessage v-if="overview.error || customError" :message="overview.error || customError" />
			<DataTable
				v-model:selected="selected"
				v-model:page="page"
				v-model:sort="sort"
				:columns="COLUMNS"
				:rows="rows"
				:grid="grid"
				:total="sorted.length"
				:loading="customLoading"
				:selectable="canSelect"
				:row-to="(r) => ({ name: 'round', params: { name: r.name } })"
				min-width="860px"
			>
				<template #card="{ row: r }">
					<div class="flex items-start justify-between gap-2">
						<RouterLink :to="{ name: 'round', params: { name: r.name } }" class="min-w-0 break-words text-base font-bold text-ink-gray-9 group-hover:text-clat-accent">{{ r.name }}</RouterLink>
						<Badge :label="r.status" :theme="r.status === 'Active' ? 'green' : 'gray'" />
					</div>
					<div class="mt-1 text-sm text-ink-gray-6">{{ [r.clat_programme, `CLAT ${r.clat_year}`, r.allotment_list && `${r.allotment_list} list`].filter(Boolean).join(" · ") }}</div>
					<div class="mt-3 flex items-baseline gap-2">
						<Skeleton v-if="!overview.data" class="h-6 w-16" />
						<template v-else>
							<span class="text-2xl-semibold tabular-nums text-ink-gray-9">{{ r.total }}</span>
							<span class="text-sm text-ink-gray-6">candidates · {{ r.admitted }} admitted</span>
						</template>
					</div>
				</template>
				<template #cell-status="{ value }"><Badge :label="value" :theme="value === 'Active' ? 'green' : 'gray'" /></template>
				<template #cell-total="{ value }"><Skeleton v-if="!overview.data" class="ml-auto h-4 w-8" /><template v-else>{{ value }}</template></template>
				<template #cell-admitted="{ value }"><Skeleton v-if="!overview.data" class="ml-auto h-4 w-8" /><template v-else>{{ value }}</template></template>
				<template v-if="selected.length" #toolbar>
					<Button v-if="meta.can.export" icon-left="lucide-download" label="Export selected" @click="exportCsv(allRows.filter((r) => selected.includes(r.name)))" />
					<BulkBar record-key="rounds" :meta="meta" :names="selected" @done="afterBulk" />
				</template>
				<template #empty>
					<template v-if="!allRounds.length">No rounds yet. Use New round to add the first one.</template>
					<template v-else>No rounds match these filters. <Button variant="ghost" size="sm" label="Clear filters" @click="clear" /></template>
				</template>
			</DataTable>
		</div>
	</div>
</template>

<script setup>
import PageHeader from "../components/layout/PageHeader.vue";
import { Badge, Button, ErrorMessage, FormControl, Skeleton, TabButtons } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { errorMessage } from "../../shared/clat/notify";
import DataTable from "../components/common/DataTable.vue";
import FilterCard from "../components/common/FilterCard.vue";
import MultiFilter from "../components/common/MultiFilter.vue";
import BulkBar from "../components/records/BulkBar.vue";
import ListFilters from "../components/records/ListFilters.vue";
import { useAsync } from "../composables/useAsync";
import { gridSize, usePageSize } from "../composables/usePageSize";
import { usePhone } from "../composables/usePhone";
import { officeApi } from "../services/office";
import { recordsApi } from "../services/records";
import { loadMeta } from "../stores/meta";
import { can, loadBoot, session } from "../stores/session";
import { downloadCsv } from "../utils/csv";
import { buildCustomFilters, customFilterFields, parseCustomRows, toList } from "../utils/listFilters";

const COLUMNS = [
	{ key: "name", label: "Round", primary: true, class: "max-w-[420px]" },
	{ key: "clat_programme", label: "Programme" },
	{ key: "clat_year", label: "CLAT year" },
	{ key: "allotment_list", label: "Allotment list" },
	{ key: "status", label: "Status" },
	{ key: "total", label: "Candidates", align: "right" },
	{ key: "admitted", label: "Admitted", align: "right" },
];
const VIEWS = [
	{ value: "table", label: "Table", iconLeft: "lucide-table-2" },
	{ value: "grid", label: "Grid", iconLeft: "lucide-layout-grid" },
];
const ADMITTED = ["Fee Paid", "Admission Confirmed", "Enrolled"];

const route = useRoute();
const router = useRouter();
const allRounds = computed(() => session.boot.rounds || []);

// Filters over the rounds the boot already lists (the user's permitted rounds), so no extra request.
// Each picker offers only the values that occur; the address keeps them for Back and shared links.
const FIELD = { programme: "clat_programme", year: "clat_year", list: "allotment_list", status: "status" };
const filters = reactive({ q: String(route.query.q || ""), ...Object.fromEntries(Object.keys(FIELD).map((k) => [k, toList(route.query[k])])) });
const LIST_ORDER = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Special"];

function optionsFor(field) {
	let values = [...new Set(allRounds.value.map((r) => r[field]).filter((v) => v !== null && v !== undefined && v !== ""))].map(String);
	if (field === "clat_year") values.sort((a, b) => b - a);
	else if (field === "allotment_list") values.sort((a, b) => LIST_ORDER.indexOf(a) - LIST_ORDER.indexOf(b));
	else values.sort();
	return values.map((v) => ({ label: v, value: v }));
}

// Custom filter: any field of the round, so the server answers which rounds match
const meta = ref(null);
const customFields = computed(() => (meta.value ? customFilterFields(meta.value.fields) : []));
const customRows = ref(parseCustomRows(route.query.cf));
const customNames = ref(null); // Set of matching rounds; null: no custom filter
const customLoading = ref(customRows.value.length > 0);
const customError = ref("");
let seq = 0;
async function runCustom() {
	if (!meta.value) return; // runs again once the fields are known
	const mine = ++seq;
	customError.value = "";
	const triples = buildCustomFilters(customFields.value, customRows.value);
	if (!triples.length) {
		customNames.value = null;
		customLoading.value = false;
		return;
	}
	customLoading.value = true;
	try {
		const res = await recordsApi.list(meta.value.doctype, { fields: ["name"], filters: triples, limit: 1000 });
		if (mine === seq) customNames.value = new Set(res.rows.map((r) => r.name));
	} catch (err) {
		// never show unfiltered rounds as if they matched
		if (mine === seq) (customNames.value = new Set()), (customError.value = errorMessage(err));
	} finally {
		if (mine === seq) customLoading.value = false;
	}
}
loadMeta("rounds")
	.then((m) => {
		meta.value = m;
		runCustom();
	})
	.catch((err) => {
		customError.value = errorMessage(err);
		customLoading.value = false;
	});

const shown = computed(() => {
	if (customLoading.value && !customNames.value) return []; // the first answer is on its way
	const q = filters.q.trim().toLowerCase();
	return allRounds.value.filter(
		(r) =>
			(!q || r.name.toLowerCase().includes(q)) &&
			(!customNames.value || customNames.value.has(r.name)) &&
			Object.entries(FIELD).every(([key, field]) => !filters[key].length || filters[key].includes(String(r[field] ?? ""))),
	);
});
const active = computed(() => Object.values(filters).some((v) => v.length) || customRows.value.length > 0);

function clear() {
	filters.q = "";
	for (const k of Object.keys(FIELD)) filters[k] = [];
	customRows.value = [];
}

watch([filters, customRows], () => {
	page.value = 1;
	selected.value = [];
	const query = { ...route.query };
	for (const [k, v] of Object.entries({ ...filters, cf: customRows.value.length ? JSON.stringify(customRows.value) : "" })) {
		if (v.length) query[k] = v;
		else delete query[k];
	}
	router.replace({ query });
});
watch(customRows, runCustom);

const overview = useAsync(() => officeApi.overview(""), { cacheKey: () => "overview:" });
const counts = computed(() => Object.fromEntries((overview.data?.rounds || []).map((r) => [r.name, r])));
const withCounts = (r) => {
	const c = counts.value[r.name];
	return { ...r, total: c?.total || 0, admitted: ADMITTED.reduce((t, s) => t + (c?.by_status[s] || 0), 0) };
};
const allRows = computed(() => allRounds.value.map(withCounts));

// Newest first until a heading is clicked; Allotment list sorts First … Special, not A to Z
const page = ref(1);
const pageSize = usePageSize();
const sort = ref({ key: "", asc: true });
const sorted = computed(() => {
	const list = shown.value.map(withCounts);
	const { key, asc } = sort.value;
	if (!key) return list;
	const value = (r) => (key === "allotment_list" ? LIST_ORDER.indexOf(r[key]) : r[key]);
	return list.sort((a, b) => {
		const [x, y] = [value(a), value(b)];
		const diff = typeof x === "number" && typeof y === "number" ? x - y : String(x ?? "").localeCompare(String(y ?? ""), undefined, { numeric: true });
		return asc ? diff : -diff;
	});
});
// Table or grid, remembered in this browser; filters, sort and ticks stay when it changes
const VIEW_KEY = "clat_office_master_view";
const view = ref("table");
try {
	if (localStorage.getItem(VIEW_KEY) === "grid") view.value = "grid";
} catch {
	// storage blocked: the table
}
watch(view, (v) => {
	page.value = 1;
	try {
		localStorage.setItem(VIEW_KEY, v);
	} catch {
		// storage blocked: the choice lasts until the page is left
	}
});
const phone = usePhone();
const grid = computed(() => view.value === "grid" && !phone.value);
const rows = computed(() => {
	const size = grid.value ? gridSize(pageSize.value) : pageSize.value;
	return sorted.value.slice((page.value - 1) * size, page.value * size);
});

const selected = ref([]);
// something to do with ticked rounds: export, edit a field, delete (the server checks each again)
const canSelect = computed(() => !!meta.value && (meta.value.can.export || meta.value.can.bulk_edit || meta.value.can.delete));
async function afterBulk() {
	selected.value = [];
	await loadBoot(); // the rounds come with the boot
	overview.reload();
}
function exportCsv(list) {
	downloadCsv("rounds.csv", COLUMNS.map((c) => ({ label: c.label, get: (r) => r[c.key] })), list);
}
</script>
