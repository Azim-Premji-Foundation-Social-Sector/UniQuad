<template>
	<div>
		<PageHeader title="Candidates" :subtitle="total === null ? 'CLAT candidates in every round' : `${total} candidate${total === 1 ? '' : 's'} match these filters`">
			<template #actions>
				<Button icon-left="lucide-download" label="Download" @click="downloadOpen = true" />
				<Button v-if="can('round_write') && meta?.can.create" icon-left="lucide-upload" label="Import allotment list" @click="importOpen = true" />
				<Button v-if="meta?.can.create" variant="solid" icon-left="lucide-plus" label="New candidate" :route="{ name: 'record', params: { recordKey: 'candidates', name: 'new' } }" />
			</template>
		</PageHeader>
		<div class="space-y-4">
			<FilterCard :active="activeCount > 0">
				<template #search>
					<FormControl v-model="search" type="search" label="Search" placeholder="Name or admit card" class="w-full sm:w-64">
						<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
					</FormControl>
				</template>
				<div class="w-full sm:w-64"><RoundSelect v-model="rounds" multiple label="Round" /></div>
				<div class="w-full sm:w-56"><MultiFilter v-model="statuses" label="Status" placeholder="Every status" :options="statusOptions" /></div>
				<ListFilters v-if="meta" v-model:custom="customRows" :fields="fieldFilters" :values="fieldValues" :custom-fields="customFields" :active="activeCount > 0" :shown="3" @clear="clearFilters" />
			</FilterCard>

			<ErrorMessage v-if="list.error" :message="list.error" />
			<DataTable
				v-model:selected="selected"
				v-model:page="page"
				v-model:sort="sort"
				:columns="COLUMNS"
				:rows="list.data?.rows || []"
				:total="total || 0"
				:loading="list.loading"
				selectable
				:row-to="(c) => ({ name: 'candidate', params: { name: c.name }, query: { tab: 'edit' } })"
				:row-label="(c) => c.candidate_name"
				empty-text="No candidates match these filters."
				min-width="980px"
			>
				<template #toolbar>
					<BulkBar v-if="meta && selected.length" record-key="candidates" :meta="meta" :names="selected" @done="afterBulk" />
					<Button v-if="can('rounds')" icon-left="lucide-calendar-clock" label="Interview slots" @click="slotsOpen = true" />
					<Button v-if="can('write')" icon-left="lucide-mail" :label="selected.length ? `Send mail (${selected.length})` : 'Send mail'" @click="mailOpen = true" />
					<Button v-if="can('write')" variant="solid" icon-left="lucide-zap" label="Stage action" :disabled="!selected.length" @click="bulkOpen = true" />
				</template>
				<template v-if="allChecked && total > selected.length" #notice>
					<div class="border-b border-outline-gray-1 bg-surface-gray-1 px-4 py-2 text-p-sm text-ink-gray-7">
						All {{ list.data.rows.length }} candidates on this page are ticked.
						<Button variant="ghost" size="sm" :label="total > SELECT_ALL_MAX ? `Tick the first ${SELECT_ALL_MAX} matching these filters` : `Tick all ${total} matching these filters`" :loading="selectingAll" @click="selectAllMatching" />
					</div>
				</template>
				<template #cell-status="{ value }"><StatusBadge :status="value" /></template>
			</DataTable>
		</div>
		<BulkActionDialog v-model:open="bulkOpen" :names="selected" @done="reload" />
		<BulkMailDialog v-model:open="mailOpen" :names="selected" :labels="labels" />
		<SlotsDialog v-model:open="slotsOpen" :names="selected" :initial-round="oneRound" @done="reload" />
		<DownloadDialog v-model:open="downloadOpen" :initial-round="oneRound" />
		<ImportAllotmentDialog v-model:open="importOpen" :round="oneRound" choose-round @done="reload" />
	</div>
</template>

<script setup>
import { Button, ErrorMessage, FormControl, toast } from "frappe-ui";
import { errorMessage } from "../../shared/clat/notify";
import { computed, reactive, ref, watch } from "vue";
import ListFilters from "../components/records/ListFilters.vue";
import { anyOf, buildCustomFilters, buildFieldFilters, customFilterFields, filterFields, isEmpty, parseCustomRows, toList } from "../utils/listFilters";
import { useRoute, useRouter } from "vue-router";
import DataTable from "../components/common/DataTable.vue";
import FilterCard from "../components/common/FilterCard.vue";
import MultiFilter from "../components/common/MultiFilter.vue";
import { fmtShort } from "../../shared/clat/format";
import BulkActionDialog from "../components/candidates/BulkActionDialog.vue";
import BulkMailDialog from "../components/candidates/BulkMailDialog.vue";
import SlotsDialog from "../components/candidates/SlotsDialog.vue";
import DownloadDialog from "../components/candidates/DownloadDialog.vue";
import ImportAllotmentDialog from "../components/round/ImportAllotmentDialog.vue";
import BulkBar from "../components/records/BulkBar.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import { loadMeta } from "../stores/meta";
import RoundSelect from "../components/common/RoundSelect.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import { useAsync } from "../composables/useAsync";
import { usePageSize } from "../composables/usePageSize";
import { officeApi } from "../services/office";
import { can, session } from "../stores/session";

const COLUMNS = [
	{ key: "candidate_name", label: "Candidate", primary: true, class: "max-w-[280px]", sub: (c) => `${c.admit_card_number} · ${c.clat_programme}` },
	{ key: "clat_rank", label: "Rank", align: "right", format: (c) => c.clat_rank || "—" },
	{ key: "allotted_category", label: "Category", format: (c) => c.allotted_category || "—" },
	{ key: "admission_round", label: "Round", class: "max-w-[240px] truncate" },
	{ key: "status", label: "Status" },
	{ key: "interview_date", label: "Interview", format: (c) => (c.interview_date ? `${fmtShort(c.interview_date)} ${c.interview_time || ""}` : "—") },
	{ key: "university_fee_status", label: "Fee", align: "right", format: (c) => c.university_fee_status || "—" },
];
const route = useRoute();
const router = useRouter();
// several rounds and statuses: ?round=A&round=B; the dashboard's stage links write ?status=A,B
const rounds = ref(toList(route.query.round));
const statuses = ref(toList(route.query.status).flatMap((s) => s.split(",")));
const oneRound = computed(() => (rounds.value.length === 1 ? rounds.value[0] : "")); // the dialogs work on one round
const search = ref(route.query.q || "");
const page = ref(1);
const pageSize = usePageSize();
const sort = ref({ key: "clat_rank", asc: true });
// name last: rows that tie keep one order, so none shows on two pages
const orderBy = () => `${sort.value.key} ${sort.value.asc ? "asc" : "desc"}, name asc`;
const selected = ref([]);
const bulkOpen = ref(false);
const slotsOpen = ref(false);
const mailOpen = ref(false);
// "Name (admit card)" of every candidate seen on any page, for the mail dialog's preview and results
const labels = ref({});
const downloadOpen = ref(false);
const importOpen = ref(false);
const meta = ref(null);
loadMeta("candidates")
	.then((m) => {
		meta.value = m;
		// filters from the address need the meta: load again with them
		if (Object.keys(fieldValues).length || customRows.value.length) reload();
	})
	.catch(() => {});

// Filters from the DocType, as in Desk: its "In Standard Filter" fields (Round and Status have their
// own pickers above), plus Custom filters on any field. Both kept in the address (?<field>=, ?cf=).
const OWN = ["admission_round", "status"];
const fieldFilters = computed(() => (meta.value ? filterFields(meta.value.fields, OWN) : []));
const customFields = computed(() => (meta.value ? customFilterFields(meta.value.fields) : []));
const fieldValues = reactive(Object.fromEntries(Object.entries(route.query).filter(([k]) => /^[a-z_]+$/.test(k) && !["round", "status", "q", "cf"].includes(k))));
const customRows = ref(parseCustomRows(route.query.cf));
const activeCount = computed(() =>
	Object.values(fieldValues).filter((v) => !isEmpty(v)).length + customRows.value.length + (rounds.value.length ? 1 : 0) + (statuses.value.length ? 1 : 0) + (search.value.trim() ? 1 : 0));
function clearFilters() {
	for (const k of Object.keys(fieldValues)) delete fieldValues[k];
	customRows.value = [];
	rounds.value = [];
	statuses.value = [];
	search.value = "";
}

const statusOptions = computed(() => session.boot.statuses.map((s) => ({ label: s, value: s })));

function filters() {
	const f = [];
	if (rounds.value.length) f.push(anyOf("admission_round", rounds.value));
	if (statuses.value.length) f.push(anyOf("status", statuses.value));
	// field filters wait for the meta (field types, and only fields this user can read)
	if (meta.value) f.push(...buildFieldFilters(fieldFilters.value, fieldValues), ...buildCustomFilters(customFields.value, customRows.value));
	const q = search.value.trim();
	if (q) {
		if (/^\d+$/.test(q)) f.push(["admit_card_number", "like", `${q}%`]);
		else f.push(["candidate_name", "like", `%${q}%`]);
	}
	return f;
}
const query = () => ({ filters: filters(), orderBy: orderBy(), start: (page.value - 1) * pageSize.value, limit: pageSize.value });
const list = useAsync(
	async () => {
		const q = query();
		const [res, count] = await Promise.all([officeApi.candidates(q), officeApi.countCandidates(q.filters)]);
		for (const r of res.rows) labels.value[r.name] = `${r.candidate_name} (${r.admit_card_number || r.name})`;
		return { rows: res.rows, total: count };
	},
	{ immediate: false, cacheKey: () => `candidates:${JSON.stringify(query())}` },
);
const total = computed(() => list.data?.total ?? null);
const reload = () => list.reload();
watch([page, pageSize, sort], reload);
reload();

// The top bar's search pushes ?q= onto this page while it is open
watch(() => route.query.q, (q) => {
	if ((q || "") !== search.value) search.value = q || "";
});

let timer = null;
watch([rounds, statuses, search, fieldValues, customRows], () => {
	clearTimeout(timer);
	timer = setTimeout(() => {
		page.value = 1;
		selected.value = [];
		const more = Object.fromEntries(Object.entries(fieldValues).map(([k, v]) => [k, isEmpty(v) ? undefined : v]));
		router.replace({
			query: {
				round: rounds.value.length ? rounds.value : undefined, status: statuses.value.length ? statuses.value : undefined, q: search.value || undefined, ...more,
				cf: customRows.value.length ? JSON.stringify(customRows.value) : undefined,
			},
		});
		reload();
	}, 300);
});
function afterBulk() {
	selected.value = [];
	reload();
}
const SELECT_ALL_MAX = 1000; // bulk_mail.MAX_CANDIDATES
const selectingAll = ref(false);
async function selectAllMatching() {
	selectingAll.value = true;
	try {
		const res = await officeApi.candidates({ fields: ["name", "candidate_name", "admit_card_number"], filters: filters(), orderBy: orderBy(), limit: SELECT_ALL_MAX });
		for (const r of res.rows) labels.value[r.name] = `${r.candidate_name} (${r.admit_card_number || r.name})`;
		selected.value = [...new Set([...selected.value, ...res.rows.map((r) => r.name)])];
	} catch (err) {
		toast.error(errorMessage(err));
	} finally {
		selectingAll.value = false;
	}
}
const allChecked = computed(() => !!list.data?.rows.length && list.data.rows.every((r) => selected.value.includes(r.name)));
</script>
