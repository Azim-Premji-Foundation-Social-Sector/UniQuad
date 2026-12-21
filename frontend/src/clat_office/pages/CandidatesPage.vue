<template>
	<div>
		<PageHeader title="Candidates" :subtitle="total === null ? 'CLAT candidates in every round' : `${total} candidate${total === 1 ? '' : 's'} match these filters`">
			<template #actions>
				<Button icon-left="lucide-download" label="Download" @click="downloadOpen = true" />
				<Button v-if="can('round_write') && meta?.can.create" icon-left="lucide-upload" label="Import allotment list" @click="importOpen = true" />
				<Button v-if="meta?.can.create" variant="solid" icon-left="lucide-plus" label="New candidate" :route="{ name: 'record', params: { recordKey: 'candidates', name: 'new' } }" />
			</template>
		</PageHeader>
		<div class="space-y-5">
		<div class="flex flex-wrap items-end gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
			<FormControl v-model="search" type="search" label="Search" placeholder="Name or admit card" class="w-full sm:w-64" />
			<RoundSelect v-model="round" label="Round" />
			<FormControl v-model="status" type="select" label="Status" :options="statusOptions" class="w-full sm:w-56" />
			<ListFilters v-if="meta" v-model:custom="customRows" :fields="fieldFilters" :values="fieldValues" :custom-fields="customFields" :active="activeCount > 0" :shown="3" @clear="clearFilters" />
		</div>

		<SectionCard icon="lucide-users">
			<template #title>
				{{ total === null ? "Candidates" : `${total} candidate${total === 1 ? "" : "s"}` }}
			</template>
			<template #header-right>
				<div class="flex items-center gap-2">
					<span v-if="selected.length" class="text-sm text-ink-gray-6">{{ selected.length }} selected</span>
					<BulkBar v-if="meta && selected.length" record-key="candidates" :meta="meta" :names="selected" @done="afterBulk" />
					<Button v-if="can('rounds')" icon-left="lucide-calendar-clock" label="Interview slots" @click="slotsOpen = true" />
					<Button v-if="can('write')" icon-left="lucide-mail" :label="selected.length ? `Send mail (${selected.length})` : 'Send mail'" @click="mailOpen = true" />
					<Button v-if="can('write')" variant="solid" icon-left="lucide-zap" label="Stage action" :disabled="!selected.length" @click="bulkOpen = true" />
				</div>
			</template>
			<ErrorMessage v-if="list.error" :message="list.error" />
			<div v-if="allChecked && total > selected.length" class="mb-2 rounded-4 bg-surface-gray-1 px-3 py-2 text-p-sm text-ink-gray-7">
				All {{ list.data.rows.length }} candidates on this page are ticked.
				<Button variant="ghost" size="sm" :label="total > SELECT_ALL_MAX ? `Tick the first ${SELECT_ALL_MAX} matching these filters` : `Tick all ${total} matching these filters`" :loading="selectingAll" @click="selectAllMatching" />
			</div>
			<div class="overflow-x-auto" :class="list.loading && list.data ? 'opacity-60' : ''">
				<table class="w-full min-w-[860px] text-base">
					<thead class="text-left text-sm text-ink-gray-5">
						<tr class="border-b border-outline-gray-1">
							<th class="w-8 py-2"><input type="checkbox" :checked="allChecked" aria-label="Select all on this page" @change="toggleAll" /></th>
							<th class="py-2 pr-3 font-normal">Candidate</th>
							<th class="px-2 py-2 text-right font-normal">Rank</th>
							<th class="px-2 py-2 font-normal">Category</th>
							<th class="px-2 py-2 font-normal">Round</th>
							<th class="px-2 py-2 font-normal">Status</th>
							<th class="px-2 py-2 font-normal">Interview</th>
							<th class="py-2 pl-2 text-right font-normal">Fee</th>
						</tr>
					</thead>
					<tbody v-if="list.data" class="divide-y divide-outline-gray-1">
						<tr v-for="c in list.data.rows" :key="c.name" class="cursor-pointer hover:bg-surface-gray-1" :title="`Open ${c.candidate_name}`" @click="openRow(c)">
							<td class="py-2" @click.stop><input v-model="selected" type="checkbox" :value="c.name" :aria-label="`Select ${c.candidate_name}`" /></td>
							<td class="py-2 pr-3">
								<RouterLink :to="{ name: 'candidate', params: { name: c.name }, query: { tab: 'edit' } }" class="block hover:underline" @click.stop>
									<span class="text-base-medium text-ink-gray-9">{{ c.candidate_name }}</span>
									<span class="block text-sm tabular-nums text-ink-gray-5">{{ c.admit_card_number }} · {{ c.clat_programme }}</span>
								</RouterLink>
							</td>
							<td class="px-2 py-2 text-right tabular-nums">{{ c.clat_rank || "—" }}</td>
							<td class="px-2 py-2 text-ink-gray-7">{{ c.allotted_category || "—" }}</td>
							<td class="max-w-[220px] truncate px-2 py-2 text-sm text-ink-gray-6" :title="c.admission_round">{{ c.admission_round }}</td>
							<td class="px-2 py-2"><StatusBadge :status="c.status" /></td>
							<td class="px-2 py-2 text-sm text-ink-gray-7">{{ c.interview_date ? `${fmtShort(c.interview_date)} ${c.interview_time || ""}` : "—" }}</td>
							<td class="py-2 pl-2 text-right text-sm text-ink-gray-7">{{ c.university_fee_status || "—" }}</td>
						</tr>
					</tbody>
				</table>
				<div v-if="!list.data" class="space-y-2 py-3"><Skeleton v-for="i in 6" :key="i" class="h-10 w-full" /></div>
				<p v-else-if="!list.data.rows.length" class="px-3 py-10 text-center text-p-sm text-ink-gray-4">No candidates match these filters.</p>
			</div>
			<div class="mt-3 flex items-center justify-between">
				<span class="text-sm text-ink-gray-5">{{ start + 1 }}–{{ start + (list.data?.rows.length || 0) }}</span>
				<div class="flex gap-2">
					<Button icon-left="lucide-chevron-left" label="Previous" :disabled="start === 0" @click="page(-1)" />
					<Button icon-right="lucide-chevron-right" label="Next" :disabled="!list.data?.hasNext" @click="page(1)" />
				</div>
			</div>
		</SectionCard>
		</div>
		<BulkActionDialog v-model:open="bulkOpen" :names="selected" @done="reload" />
		<BulkMailDialog v-model:open="mailOpen" :names="selected" :labels="labels" />
		<SlotsDialog v-model:open="slotsOpen" :names="selected" :initial-round="round" @done="reload" />
		<DownloadDialog v-model:open="downloadOpen" :initial-round="round" />
		<ImportAllotmentDialog v-model:open="importOpen" :round="round" choose-round @done="reload" />
	</div>
</template>

<script setup>
import { Button, ErrorMessage, FormControl, Skeleton, toast } from "frappe-ui";
import { errorMessage } from "../../shared/clat/notify";
import { computed, reactive, ref, watch } from "vue";
import ListFilters from "../components/records/ListFilters.vue";
import { buildCustomFilters, buildFieldFilters, customFilterFields, filterFields, isEmpty } from "../utils/listFilters";
import { useRoute, useRouter } from "vue-router";
import SectionCard from "../components/common/SectionCard.vue";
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
import { officeApi } from "../services/office";
import { can, session } from "../stores/session";

const PAGE = 50;
const route = useRoute();
const router = useRouter();
const round = ref(route.query.round || "");
const status = ref(route.query.status || "__all__");
const search = ref(route.query.q || "");
const start = ref(0);
const selected = ref([]);
const bulkOpen = ref(false);
const slotsOpen = ref(false);
const mailOpen = ref(false);
// "Name (admit card)" of every candidate seen on any page, for the mail dialog's preview and results
const labels = ref({});
const downloadOpen = ref(false);
const importOpen = ref(false);
const total = ref(null);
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
const customRows = ref(parseCustom(route.query.cf));
function parseCustom(cf) {
	try {
		const rows = JSON.parse(cf || "[]");
		return Array.isArray(rows) ? rows.filter((r) => r && typeof r.fieldname === "string" && typeof r.op === "string") : [];
	} catch {
		return [];
	}
}
const activeCount = computed(() =>
	Object.values(fieldValues).filter((v) => !isEmpty(v)).length + customRows.value.length + (round.value ? 1 : 0) + (status.value !== "__all__" ? 1 : 0) + (search.value.trim() ? 1 : 0));
function clearFilters() {
	for (const k of Object.keys(fieldValues)) delete fieldValues[k];
	customRows.value = [];
	round.value = "";
	status.value = "__all__";
	search.value = "";
}

const statusOptions = computed(() => {
	const list = [{ label: "Every status", value: "__all__" }, ...session.boot.statuses.map((s) => ({ label: s, value: s }))];
	// a stage from the dashboard (several statuses) stays selectable
	if (status.value.includes(",")) list.splice(1, 0, { label: status.value.split(",").join(" / "), value: status.value });
	return list;
});

function filters() {
	const f = [];
	if (round.value) f.push(["admission_round", "=", round.value]);
	if (status.value && status.value !== "__all__") f.push(status.value.includes(",") ? ["status", "in", status.value.split(",")] : ["status", "=", status.value]);
	// field filters wait for the meta (field types, and only fields this user can read)
	if (meta.value) f.push(...buildFieldFilters(fieldFilters.value, fieldValues), ...buildCustomFilters(customFields.value, customRows.value));
	const q = search.value.trim();
	if (q) {
		if (/^\d+$/.test(q)) f.push(["admit_card_number", "like", `${q}%`]);
		else f.push(["candidate_name", "like", `%${q}%`]);
	}
	return f;
}
const list = useAsync(async () => {
	const res = await officeApi.candidates({ filters: filters(), orderBy: "clat_rank asc", start: start.value, limit: PAGE });
	for (const r of res.rows) labels.value[r.name] = `${r.candidate_name} (${r.admit_card_number || r.name})`;
	return res;
});
async function reload() {
	list.reload();
	total.value = await officeApi.countCandidates(filters()).catch(() => null);
}
reload();

// The top bar's search pushes ?q= onto this page while it is open
watch(() => route.query.q, (q) => {
	if ((q || "") !== search.value) search.value = q || "";
});

let timer = null;
watch([round, status, search, fieldValues, customRows], () => {
	clearTimeout(timer);
	timer = setTimeout(() => {
		start.value = 0;
		selected.value = [];
		const more = Object.fromEntries(Object.entries(fieldValues).map(([k, v]) => [k, isEmpty(v) ? undefined : v]));
		router.replace({
			query: {
				round: round.value || undefined, status: status.value !== "__all__" ? status.value : undefined, q: search.value || undefined, ...more,
				cf: customRows.value.length ? JSON.stringify(customRows.value) : undefined,
			},
		});
		reload();
	}, 300);
});
// As in Pathways: a click anywhere on the row opens the record, on its edit form
const openRow = (c) => router.push({ name: "candidate", params: { name: c.name } });
function afterBulk() {
	selected.value = [];
	reload();
}
const page = (d) => {
	start.value = Math.max(0, start.value + d * PAGE);
	list.reload();
};
const SELECT_ALL_MAX = 1000; // bulk_mail.MAX_CANDIDATES
const selectingAll = ref(false);
async function selectAllMatching() {
	selectingAll.value = true;
	try {
		const res = await officeApi.candidates({ fields: ["name", "candidate_name", "admit_card_number"], filters: filters(), orderBy: "clat_rank asc", limit: SELECT_ALL_MAX });
		for (const r of res.rows) labels.value[r.name] = `${r.candidate_name} (${r.admit_card_number || r.name})`;
		selected.value = [...new Set([...selected.value, ...res.rows.map((r) => r.name)])];
	} catch (err) {
		toast.error(errorMessage(err));
	} finally {
		selectingAll.value = false;
	}
}
const allChecked = computed(() => !!list.data?.rows.length && list.data.rows.every((r) => selected.value.includes(r.name)));
function toggleAll() {
	const names = list.data.rows.map((r) => r.name);
	selected.value = allChecked.value ? selected.value.filter((n) => !names.includes(n)) : [...new Set([...selected.value, ...names])];
}
</script>
