<template>
	<!-- A CLAT query report (frappe.desk.query_report.run; the server checks report permission).
	     A button per report switches between them; the rows show as a paged table (ReportTable). -->
	<div>
		<div v-if="!report" class="py-16 text-center text-ink-gray-5">Report not found.</div>
		<template v-else>
			<PageHeader :title="report.label" :subtitle="report.description" :crumbs="[{ label: 'Reports', to: { name: 'reports' } }, { label: report.label }]">
				<template #actions><Button v-if="rows.length" icon-left="lucide-download" label="Export CSV" @click="exportCsv" /></template>
			</PageHeader>
			<div class="space-y-4">
				<!-- one button per report the user may run -->
				<nav class="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" aria-label="Reports">
					<Button
						v-for="r in reports"
						:key="r.slug"
						:variant="r.slug === slug ? 'solid' : 'subtle'"
						:icon-left="r.icon"
						:label="r.label"
						:aria-current="r.slug === slug ? 'page' : undefined"
						class="shrink-0"
						:route="{ name: 'report', params: { slug: r.slug } }"
					/>
				</nav>

				<div v-if="report.filters.length" class="flex flex-wrap items-end gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
					<div v-for="f in report.filters" :key="f.fieldname" class="w-full sm:w-56">
						<MultiFilter v-if="multi(f)" v-model="values[f.fieldname]" :label="f.label" :doctype="f.fieldtype === 'Link' ? f.options : ''" :options="f.fieldtype === 'Link' ? [] : selectOptions(f).filter((o) => o.value !== NOT_SET)" />
						<FieldInput v-else v-model="values[f.fieldname]" :field="f" :required="!!f.reqd" />
					</div>
					<Button variant="solid" icon-left="lucide-play" label="Run" :loading="loading" :disabled="!ready" @click="run" />
				</div>
				<p v-if="!ready" class="text-p-sm text-ink-gray-5">Choose {{ missing.join(", ") }} to run the report.</p>

				<ErrorMessage v-if="error" :message="error" />
				<!-- the report's summary figures (report_summary), e.g. candidates paid / not paid -->
				<div v-if="summary.length" class="grid grid-cols-2 gap-3 sm:grid-cols-4">
					<div v-for="s in summary" :key="s.label" class="rounded-xl border border-outline-gray-2 bg-surface-base p-3 shadow-sm">
						<p class="text-xs text-ink-gray-5">{{ s.label }}</p>
						<p class="mt-1 text-xl font-semibold tabular-nums" :class="s.indicator === 'green' ? 'text-ink-green-8' : s.indicator === 'orange' ? 'text-ink-amber-8' : 'text-ink-gray-9'">{{ show({ fieldtype: s.datatype || 'Data' }, s.value) }}</p>
					</div>
				</div>
				<!-- first run: a grey table until the columns arrive (later runs keep the old rows + the button spinner) -->
				<div v-if="loading && !columns.length" class="space-y-2 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm" role="status" aria-busy="true">
					<span class="sr-only">Running the report…</span>
					<Skeleton class="h-8 w-full" />
					<Skeleton v-for="i in 6" :key="i" class="h-6 w-full" />
				</div>
				<ReportTable v-if="columns.length" :columns="columns" :rows="rows" @update:visible="visible = $event">
					<template #cell="{ row, column }">
						<RouterLink v-if="column.options === 'CLAT Admission Candidate' && row[column.fieldname]" :to="{ name: 'candidate', params: { name: row[column.fieldname] } }" class="hover:underline">{{ row[column.fieldname] }}</RouterLink>
						<template v-else>{{ show(column, row[column.fieldname]) }}</template>
					</template>
				</ReportTable>
			</div>
		</template>
	</div>
</template>

<script setup>
import { Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { errorMessage } from "../../shared/clat/notify";
import PageHeader from "../components/layout/PageHeader.vue";
import MultiFilter from "../components/common/MultiFilter.vue";
import FieldInput from "../components/records/FieldInput.vue";
import ReportTable from "../components/reports/ReportTable.vue";
import { REPORTS, reportFor } from "../config/sections";
import { recordsApi } from "../services/records";
import { session } from "../stores/session";
import { downloadCsv } from "../utils/csv";
import { display } from "../utils/fields";
import { isEmpty, isMulti, NOT_SET, selectOptions, toList } from "../utils/listFilters";

const props = defineProps({ slug: { type: String, required: true } });
const route = useRoute();
const report = computed(() => reportFor(props.slug));
const reports = computed(() => REPORTS.filter((r) => (session.boot.reports || []).includes(r.name)));
const values = reactive({});
const columns = ref([]);
const rows = ref([]);
const visible = ref([]);
const summary = ref([]);
const loading = ref(false);
const error = ref("");

// several values to tick, unless the report works on one (config: single)
const multi = (f) => isMulti(f) && !f.single;
const missing = computed(() => (report.value?.filters || []).filter((f) => f.reqd && isEmpty(values[f.fieldname])).map((f) => f.label));
const ready = computed(() => !missing.value.length);
const show = (c, v) => display({ fieldtype: c.fieldtype }, v);

/** Report columns come as dicts or as "Label:Type/Options:width" strings. */
function normalizeColumn(c, i) {
	if (typeof c === "object") return { fieldname: c.fieldname || c.id || `c${i}`, label: c.label || c.fieldname, fieldtype: c.fieldtype || "Data", options: c.options };
	const [label, type = "Data"] = String(c).split(":");
	const [fieldtype, options] = type.split("/");
	return { fieldname: `c${i}`, label, fieldtype, options };
}

let seq = 0; // switching reports while one runs: only the latest answer counts
async function run() {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const filters = Object.fromEntries(Object.entries(values).filter(([, v]) => !isEmpty(v)));
		const res = await recordsApi.runReport(report.value.name, filters);
		if (mine !== seq) return;
		columns.value = (res.columns || []).map(normalizeColumn);
		summary.value = (res.report_summary || []).filter((s) => s && s.label);
		rows.value = (res.result || [])
			.filter((r) => r && typeof r === "object")
			.map((r) => (Array.isArray(r) ? Object.fromEntries(columns.value.map((c, i) => [c.fieldname, r[i]])) : r));
	} catch (err) {
		if (mine === seq) error.value = errorMessage(err);
	} finally {
		if (mine === seq) loading.value = false;
	}
}

// the same page serves every report: start afresh when the button / link changes the report
watch(
	() => props.slug,
	() => {
		for (const k of Object.keys(values)) delete values[k];
		for (const f of report.value?.filters || []) values[f.fieldname] = multi(f) ? toList(route.query[f.fieldname]) : route.query[f.fieldname] || null;
		columns.value = [];
		rows.value = [];
		summary.value = [];
		error.value = "";
		if (report.value && ready.value) run();
	},
	{ immediate: true },
);

function exportCsv() {
	downloadCsv(`${props.slug}.csv`, columns.value.map((c) => ({ label: c.label, get: (r) => r[c.fieldname] })), visible.value);
}
</script>
