<template>
	<!-- Any office record type: search, filters, paging, select → edit field / delete, New, CSV -->
	<div>
		<PageHeader :title="section.label" :subtitle="`${section.description || ''}${total !== null ? `${section.description ? ' · ' : ''}${total} in all` : ''}`">
			<template #actions>
				<Button v-if="meta?.can.export && rows.length" icon-left="lucide-download" label="Export CSV" :loading="exporting" @click="exportCsv" />
				<!-- Finance: approve / reject bank transfers in bulk from a sheet -->
				<Button v-if="recordKey === 'offline-payments' && meta?.can.write" icon-left="lucide-list-checks" label="Approve in bulk" :route="{ name: 'offline-approval' }" />
				<Button v-if="recordKey === 'offline-payments' && meta?.can.write" icon-left="lucide-file-spreadsheet" label="Approve from Excel" @click="bulkReview = true" />
				<Button v-if="meta?.can.create" variant="solid" icon-left="lucide-plus" :label="`New ${section.singular}`" :route="{ name: 'record', params: { recordKey, name: 'new' } }" />
			</template>
		</PageHeader>
		<div class="space-y-4">
		<ErrorMessage v-if="metaError" :message="metaError" />
		<div v-if="!meta && !metaError" class="space-y-3"><Skeleton class="h-10 w-64" /><Skeleton class="h-80 w-full rounded-6" /></div>
		<template v-if="meta">
			<div class="flex flex-wrap items-end gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
				<FormControl v-model="search" class="w-full sm:w-64" type="search" placeholder="Search" :debounce="300">
					<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
				</FormControl>
				<div v-for="f in filters" :key="f.fieldname" class="w-full sm:w-48">
					<LinkInput v-if="f.fieldtype === 'Link'" v-model="filterValues[f.fieldname]" :doctype="f.options" :placeholder="f.label" />
					<FormControl v-else :model-value="filterValues[f.fieldname] ?? ANY" type="select" :options="filterOptions(f)" @update:model-value="(v) => (filterValues[f.fieldname] = v)" />
				</div>
				<Button v-if="activeFilters" variant="ghost" icon-left="lucide-x" label="Clear" @click="clearFilters" />
			</div>

			<div v-if="selected.length" class="flex flex-wrap items-center justify-between gap-2 rounded-6 bg-surface-gray-2 px-3 py-2">
				<span class="text-sm-medium text-ink-gray-8">{{ selected.length }} selected</span>
				<div class="flex flex-wrap gap-2">
					<BulkBar :record-key="recordKey" :meta="meta" :names="selected" @done="afterBulk" />
					<Button variant="ghost" label="Clear selection" @click="selected = []" />
				</div>
			</div>

			<div class="overflow-x-auto rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm">
				<table class="w-full min-w-[640px] text-sm">
					<thead class="bg-surface-gray-1 text-left text-xs text-ink-gray-5">
						<tr>
							<th v-if="canSelect" class="w-10 px-3 py-2.5"><Checkbox :model-value="allSelected" aria-label="Select all on this page" @update:model-value="toggleAll" /></th>
							<th v-for="c in leadColumns" :key="c.fieldname" class="px-3 py-2.5 font-normal">{{ c.label }}</th>
							<th class="px-3 py-2.5 font-normal">{{ meta.title_field ? titleLabel : "Name" }}</th>
							<th v-for="c in restColumns" :key="c.fieldname" class="px-3 py-2.5 font-normal">{{ c.label }}</th>
							<th class="px-3 py-2.5 text-right font-normal">Last changed</th>
						</tr>
					</thead>
					<tbody>
						<tr v-if="loading && !rows.length"><td :colspan="columns.length + 3" class="p-3"><Skeleton class="h-24 w-full" /></td></tr>
						<tr v-for="r in rows" :key="r.name" class="cursor-pointer border-t border-outline-gray-1 hover:bg-surface-gray-1" @click="open(r)">
							<td v-if="canSelect" class="px-3 py-2.5" @click.stop><Checkbox :model-value="selected.includes(r.name)" :aria-label="`Select ${r.name}`" @update:model-value="(v) => toggle(r.name, v)" /></td>
							<td v-for="c in leadColumns" :key="c.fieldname" class="max-w-[240px] truncate px-3 py-2.5 text-ink-gray-7">{{ display(c, r[c.fieldname]) }}</td>
							<td class="max-w-[320px] px-3 py-2.5">
								<div class="truncate text-ink-gray-9">{{ r[meta.title_field] || r.name }}</div>
								<div v-if="meta.title_field && r[meta.title_field] !== r.name" class="truncate text-xs text-ink-gray-5">{{ r.name }}</div>
							</td>
							<td v-for="c in restColumns" :key="c.fieldname" class="max-w-[240px] truncate px-3 py-2.5 text-ink-gray-7">{{ display(c, r[c.fieldname]) }}</td>
							<td class="whitespace-nowrap px-3 py-2.5 text-right text-xs text-ink-gray-5">{{ fmtDT(r.modified) }}</td>
						</tr>
						<tr v-if="!loading && !rows.length">
							<td :colspan="columns.length + 3" class="px-3 py-12 text-center text-p-sm text-ink-gray-4">{{ activeFilters ? "Nothing matches these filters." : `No ${section.label.toLowerCase()} yet.` }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<ErrorMessage v-if="listError" :message="listError" />
			<div class="flex items-center justify-between text-sm text-ink-gray-5">
				<span>{{ rows.length ? `${start + 1}–${start + rows.length}` : "" }}<template v-if="total !== null && rows.length"> of {{ total }}</template></span>
				<div class="flex gap-2">
					<Button :disabled="!start" icon-left="lucide-chevron-left" label="Previous" @click="page(-1)" />
					<Button :disabled="!hasNext" icon-right="lucide-chevron-right" label="Next" @click="page(1)" />
				</div>
			</div>
		</template>
		</div>
		<OfflineBulkReviewDialog v-if="recordKey === 'offline-payments'" v-model:open="bulkReview" @done="load" />
	</div>
</template>

<script setup>
import PageHeader from "../components/layout/PageHeader.vue";
import { Button, Checkbox, ErrorMessage, FormControl, Skeleton } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { fmtDT } from "../../shared/clat/format";
import { errorMessage } from "../../shared/clat/notify";
import BulkBar from "../components/records/BulkBar.vue";
import OfflineBulkReviewDialog from "../components/candidate/OfflineBulkReviewDialog.vue";
import LinkInput from "../components/records/LinkInput.vue";
import { sectionFor } from "../config/sections";
import { recordsApi } from "../services/records";
import { loadMeta } from "../stores/meta";
import { downloadCsv } from "../utils/csv";
import { display, filterFields, listColumns } from "../utils/fields";

const props = defineProps({ recordKey: { type: String, required: true } });
const router = useRouter();
const PAGE = 50;
const ANY = "__any__"; // frappe-ui Select shows a placeholder for "", so "any" needs a real value
const section = computed(() => sectionFor(props.recordKey));

const meta = ref(null);
const metaError = ref("");
const rows = ref([]);
const total = ref(null);
const hasNext = ref(false);
const start = ref(0);
const loading = ref(false);
const listError = ref("");
const search = ref("");
const filterValues = reactive({});
const selected = ref([]);
const exporting = ref(false);
const bulkReview = ref(false);

const columns = computed(() => (meta.value ? listColumns(meta.value.fields, meta.value.title_field) : []));
// section.leadColumns: list columns shown before the title column, in that order (the rest follow it)
const leadColumns = computed(() => (section.value.leadColumns || []).map((fn) => columns.value.find((c) => c.fieldname === fn)).filter(Boolean));
const restColumns = computed(() => columns.value.filter((c) => !leadColumns.value.includes(c)));
const filters = computed(() => (meta.value ? filterFields(meta.value.fields) : []));
const titleLabel = computed(() => meta.value?.fields.find((f) => f.fieldname === meta.value.title_field)?.label || "Name");
const canSelect = computed(() => !!(meta.value?.can.delete || meta.value?.can.bulk_edit));
const activeFilters = computed(() => !!search.value || Object.values(filterValues).some((v) => v !== "" && v !== ANY && v !== null && v !== undefined));
const allSelected = computed(() => rows.value.length > 0 && rows.value.every((r) => selected.value.includes(r.name)));

const filterOptions = (f) => {
	const opts = f.fieldtype === "Check" ? ["Yes", "No"] : String(f.options || "").split("\n").filter(Boolean);
	return [{ label: `${f.label}: any`, value: ANY }, ...opts.map((o) => ({ label: o, value: o }))];
};

function buildFilters() {
	const out = [...(meta.value.filters || [])];
	for (const f of filters.value) {
		const v = filterValues[f.fieldname];
		if (v === "" || v === ANY || v === null || v === undefined) continue;
		out.push([f.fieldname, "=", f.fieldtype === "Check" ? (v === "Yes" ? 1 : 0) : v]);
	}
	if (search.value.trim()) out.push([meta.value.title_field || "name", "like", `%${search.value.trim()}%`]);
	return out;
}

let seq = 0;
async function load() {
	if (!meta.value) return;
	const mine = ++seq;
	loading.value = true;
	listError.value = "";
	try {
		const f = buildFilters();
		const fields = ["name", "modified", ...new Set([meta.value.title_field, ...columns.value.map((c) => c.fieldname)].filter(Boolean))];
		const [page, count] = await Promise.all([
			recordsApi.list(meta.value.doctype, { fields, filters: f, orderBy: "modified desc", start: start.value, limit: PAGE }),
			recordsApi.count(meta.value.doctype, f),
		]);
		if (mine !== seq) return;
		rows.value = page.rows;
		hasNext.value = page.hasNext;
		total.value = count;
	} catch (err) {
		if (mine === seq) listError.value = errorMessage(err);
	} finally {
		if (mine === seq) loading.value = false;
	}
}

loadMeta(props.recordKey)
	.then((m) => {
		meta.value = m;
		load();
	})
	.catch((err) => (metaError.value = errorMessage(err)));

watch([search, filterValues], () => {
	start.value = 0;
	selected.value = [];
	load();
}, { deep: true });

const page = (dir) => {
	start.value = Math.max(0, start.value + dir * PAGE);
	load();
};
const open = (r) =>
	router.push(section.value.detail ? { name: section.value.detail, params: { name: r.name }, query: { tab: "edit" } } : { name: "record", params: { recordKey: props.recordKey, name: r.name } });
const toggle = (name, on) => (selected.value = on ? [...new Set([...selected.value, name])] : selected.value.filter((n) => n !== name));
const toggleAll = (on) => (selected.value = on ? rows.value.map((r) => r.name) : []);
function clearFilters() {
	search.value = "";
	for (const k of Object.keys(filterValues)) filterValues[k] = filters.value.find((f) => f.fieldname === k)?.fieldtype === "Link" ? null : ANY;
}
function afterBulk() {
	selected.value = [];
	load();
}

async function exportCsv() {
	exporting.value = true;
	try {
		const fields = ["name", "modified", ...meta.value.fields.filter((f) => f.fieldname && !["Table", "Table MultiSelect", "Section Break", "Column Break", "Tab Break", "HTML", "Button", "Code", "Text Editor"].includes(f.fieldtype)).map((f) => f.fieldname)];
		const { rows: all } = await recordsApi.list(meta.value.doctype, { fields: [...new Set(fields)], filters: buildFilters(), orderBy: "modified desc", limit: 5000 });
		const cols = fields.map((fn) => {
			const f = meta.value.fields.find((x) => x.fieldname === fn);
			return { label: f?.label || fn, get: (r) => r[fn] };
		});
		downloadCsv(`${section.value.label.toLowerCase().replace(/\s+/g, "-")}.csv`, cols, all);
	} catch (err) {
		listError.value = errorMessage(err);
	} finally {
		exporting.value = false;
	}
}
</script>
