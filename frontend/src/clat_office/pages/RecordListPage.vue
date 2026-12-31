<template>
	<!-- Any office record type: search, filters, sort, paging, tick → export / edit field / delete, New, CSV -->
	<div>
		<PageHeader :title="section.label" :subtitle="`${section.description || ''}${list.data ? `${section.description ? ' · ' : ''}${list.data.total} in all` : ''}`">
			<template #actions>
				<Button v-if="meta?.can.export && rows.length" icon-left="lucide-download" label="Export CSV" :loading="exporting === 'all'" @click="exportCsv()" />
				<!-- Finance: approve / reject bank transfers in bulk from a sheet -->
				<Button v-if="decides" theme="green" icon-left="lucide-list-checks" label="Approve in bulk" :route="{ name: 'offline-approval' }" />
				<Button v-if="decides" theme="green" icon-left="lucide-file-spreadsheet" label="Approve from Excel" @click="bulkReview = true" />
				<Button v-if="meta?.can.create" variant="solid" icon-left="lucide-plus" :label="`New ${section.singular}`" :route="{ name: 'record', params: { recordKey, name: 'new' } }" />
			</template>
		</PageHeader>
		<div class="space-y-4">
			<ErrorMessage v-if="metaError" :message="metaError" />
			<div v-if="!meta && !metaError" class="space-y-3"><Skeleton class="h-10 w-64" /><Skeleton class="h-80 w-full rounded-6" /></div>
			<template v-if="meta">
				<FilterCard :active="activeFilters">
					<template #search>
						<FormControl v-model="search" class="w-full sm:w-64" type="search" label="Search" :placeholder="titleLabel" :debounce="300">
							<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
						</FormControl>
					</template>
					<ListFilters v-model:custom="customRows" :fields="filters" :values="filterValues" :custom-fields="customFields" :active="activeFilters" @clear="clearFilters" />
				</FilterCard>

				<ErrorMessage v-if="list.error" :message="list.error" />
				<DataTable
					v-model:selected="selected"
					v-model:page="page"
					v-model:sort="sort"
					:columns="columns"
					:rows="rows"
					:total="list.data?.total || 0"
					:loading="list.loading"
					:selectable="canSelect"
					:row-to="rowTo"
					:empty-text="activeFilters ? 'Nothing matches these filters.' : `No ${section.label.toLowerCase()} yet.`"
				>
					<template v-if="selected.length" #toolbar>
						<!-- ticked transfers open ticked on Payment Approval, which shows what each does to the fee -->
						<Button v-if="decides" variant="solid" theme="green" icon-left="lucide-list-checks" label="Approve or reject" :route="{ name: 'offline-approval', query: { tick: selected.join(',') } }" />
						<Button v-if="meta.can.export" icon-left="lucide-download" label="Export selected" :loading="exporting === 'selected'" @click="exportCsv(selected)" />
						<BulkBar :record-key="recordKey" :meta="meta" :names="selected" @done="afterBulk" />
					</template>
				</DataTable>
			</template>
		</div>
		<OfflineBulkReviewDialog v-if="recordKey === 'offline-payments'" v-model:open="bulkReview" @done="list.reload()" />
	</div>
</template>

<script setup>
import PageHeader from "../components/layout/PageHeader.vue";
import { Button, ErrorMessage, FormControl, Skeleton, toast } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { fmtDT } from "../../shared/clat/format";
import { errorMessage } from "../../shared/clat/notify";
import DataTable from "../components/common/DataTable.vue";
import FilterCard from "../components/common/FilterCard.vue";
import BulkBar from "../components/records/BulkBar.vue";
import OfflineBulkReviewDialog from "../components/candidate/OfflineBulkReviewDialog.vue";
import { useAsync } from "../composables/useAsync";
import { usePageSize } from "../composables/usePageSize";
import { sectionFor } from "../config/sections";
import { recordsApi } from "../services/records";
import { loadMeta } from "../stores/meta";
import { downloadCsv } from "../utils/csv";
import { display, listColumns } from "../utils/fields";
import ListFilters from "../components/records/ListFilters.vue";
import { buildCustomFilters, buildFieldFilters, customFilterFields, emptyValue, filterFields, isEmpty } from "../utils/listFilters";

const props = defineProps({ recordKey: { type: String, required: true } });
const section = computed(() => sectionFor(props.recordKey));

const meta = ref(null);
const metaError = ref("");
const search = ref("");
const filterValues = reactive({});
const customRows = ref([]); // Custom filter rows (any field)
const selected = ref([]);
const page = ref(1);
const pageSize = usePageSize();
const sort = ref({ key: "modified", asc: false });
const exporting = ref(""); // "all" | "selected"
const bulkReview = ref(false);
// who may approve or reject bank transfers (the server checks each payment again)
const decides = computed(() => props.recordKey === "offline-payments" && !!meta.value?.can.write);
// tick boxes where there is something to do with the ticked rows
const canSelect = computed(() => !!meta.value && (meta.value.can.export || meta.value.can.bulk_edit || meta.value.can.delete || decides.value));

const fields = computed(() => (meta.value ? listColumns(meta.value.fields, meta.value.title_field) : []));
const titleLabel = computed(() => meta.value?.fields.find((f) => f.fieldname === meta.value.title_field)?.label || "Name");
// section.leadColumns: list columns shown before the title column, in that order (the rest follow it)
const columns = computed(() => {
	if (!meta.value) return [];
	const column = (f) => ({ key: f.fieldname, label: f.label, format: (r) => display(f, r[f.fieldname]) });
	const lead = (section.value.leadColumns || []).map((fn) => fields.value.find((f) => f.fieldname === fn)).filter(Boolean);
	const title = meta.value.title_field;
	return [
		...lead.map(column),
		{ key: title || "name", label: titleLabel.value, primary: true, class: "max-w-[320px]", format: (r) => r[title] || r.name, sub: (r) => (title && r[title] !== r.name ? r.name : "") },
		...fields.value.filter((f) => !lead.includes(f)).map(column),
		{ key: "modified", label: "Last changed", align: "right", phone: false, class: "whitespace-nowrap text-xs", format: (r) => fmtDT(r.modified) },
	];
});
// the DocType's "In Standard Filter" fields, as in Desk (utils/listFilters.js)
const filters = computed(() => (meta.value ? filterFields(meta.value.fields) : []));
const customFields = computed(() => (meta.value ? customFilterFields(meta.value.fields) : []));
const activeFilters = computed(() => !!search.value || customRows.value.length > 0 || Object.values(filterValues).some((v) => !isEmpty(v)));

function buildFilters() {
	const out = [...(meta.value.filters || [])];
	out.push(...buildFieldFilters(filters.value, filterValues), ...buildCustomFilters(customFields.value, customRows.value));
	if (search.value.trim()) out.push([meta.value.title_field || "name", "like", `%${search.value.trim()}%`]);
	return out;
}
// name last: rows that tie keep one order, so none shows on two pages
const orderBy = () => `${sort.value.key} ${sort.value.asc ? "asc" : "desc"}, name asc`;
const query = () => ({
	fields: ["name", "modified", ...new Set([meta.value.title_field, ...fields.value.map((f) => f.fieldname)].filter(Boolean))],
	filters: buildFilters(),
	orderBy: orderBy(),
	start: (page.value - 1) * pageSize.value,
	limit: pageSize.value,
});

const list = useAsync(
	async () => {
		const q = query();
		const [res, total] = await Promise.all([recordsApi.list(meta.value.doctype, q), recordsApi.count(meta.value.doctype, q.filters)]);
		return { rows: res.rows, total };
	},
	{ immediate: false, cacheKey: () => `records:${props.recordKey}:${JSON.stringify(query())}` },
);
const rows = computed(() => list.data?.rows || []);

loadMeta(props.recordKey)
	.then((m) => {
		meta.value = m;
		list.reload();
	})
	.catch((err) => (metaError.value = errorMessage(err)));

watch([search, filterValues, customRows], () => {
	selected.value = [];
	if (page.value !== 1) page.value = 1; // loads through the watch below
	else if (meta.value) list.reload();
}, { deep: true });
watch([page, pageSize, sort], () => meta.value && list.reload());

const rowTo = (r) =>
	section.value.detail ? { name: section.value.detail, params: { name: r.name }, query: { tab: "edit" } } : { name: "record", params: { recordKey: props.recordKey, name: r.name } };
function clearFilters() {
	search.value = "";
	for (const f of filters.value) filterValues[f.fieldname] = emptyValue(f);
	customRows.value = [];
}
function afterBulk() {
	selected.value = [];
	list.reload();
}

/** Every row the filters match, or only the ticked ones (`names`). */
async function exportCsv(names) {
	exporting.value = names ? "selected" : "all";
	try {
		const wanted = ["name", "modified", ...meta.value.fields.filter((f) => f.fieldname && !["Table", "Table MultiSelect", "Section Break", "Column Break", "Tab Break", "HTML", "Button", "Code", "Text Editor"].includes(f.fieldtype)).map((f) => f.fieldname)];
		const { rows: all } = await recordsApi.list(meta.value.doctype, {
			fields: [...new Set(wanted)],
			filters: names ? [...(meta.value.filters || []), ["name", "in", names]] : buildFilters(),
			orderBy: orderBy(),
			limit: 5000,
		});
		const cols = wanted.map((fn) => {
			const f = meta.value.fields.find((x) => x.fieldname === fn);
			return { label: f?.label || fn, get: (r) => r[fn] };
		});
		downloadCsv(`${section.value.label.toLowerCase().replace(/\s+/g, "-")}${names ? "-selected" : ""}.csv`, cols, all);
	} catch (err) {
		toast.error(errorMessage(err));
	} finally {
		exporting.value = "";
	}
}
</script>
