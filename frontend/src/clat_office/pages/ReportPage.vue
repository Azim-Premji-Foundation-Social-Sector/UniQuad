<template>
	<!-- A CLAT query report (frappe.desk.query_report.run; the server checks report permission) -->
	<div>
		<div v-if="!report" class="py-16 text-center text-ink-gray-5">Report not found.</div>
		<template v-else>
			<PageHeader :title="report.label" :subtitle="report.description" :crumbs="[{ label: 'Reports' }, { label: report.label }]">
				<template #actions><Button v-if="rows.length" icon-left="lucide-download" label="Export CSV" @click="exportCsv" /></template>
			</PageHeader>
			<div class="space-y-4">

			<div class="flex flex-wrap items-end gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
				<div v-for="f in report.filters" :key="f.fieldname" class="w-full sm:w-56">
					<FieldInput v-model="values[f.fieldname]" :field="f" :required="!!f.reqd" />
				</div>
				<Button variant="solid" icon-left="lucide-play" label="Run" :loading="loading" :disabled="!ready" @click="run" />
			</div>
			<p v-if="!ready" class="text-p-sm text-ink-gray-5">Choose {{ missing.join(", ") }} to run the report.</p>

			<ErrorMessage v-if="error" :message="error" />
			<!-- first run: a grey table until the columns arrive (later runs keep the old rows + the button spinner) -->
			<div v-if="loading && !columns.length" class="space-y-2 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm" role="status" aria-busy="true">
				<span class="sr-only">Running the report…</span>
				<Skeleton class="h-8 w-full" />
				<Skeleton v-for="i in 6" :key="i" class="h-6 w-full" />
			</div>
			<div v-if="columns.length" class="overflow-x-auto rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm">
				<table class="w-full min-w-[720px] text-sm">
					<thead class="bg-surface-gray-1 text-left text-xs text-ink-gray-5">
						<tr><th v-for="c in columns" :key="c.fieldname" class="whitespace-nowrap px-3 py-2.5 font-normal" :class="numeric(c) ? 'text-right' : ''">{{ c.label }}</th></tr>
					</thead>
					<tbody>
						<tr v-for="(r, i) in rows" :key="i" class="border-t border-outline-gray-1" :class="r.indent === 0 && hasTree ? 'bg-surface-gray-1 font-semibold' : ''">
							<td
								v-for="(c, ci) in columns"
								:key="c.fieldname"
								class="max-w-[280px] truncate px-3 py-2 text-ink-gray-8"
								:class="[numeric(c) ? 'text-right tabular-nums' : '', tone(r[c.fieldname])]"
								:style="ci === 0 && r.indent ? { paddingLeft: `${0.75 + r.indent * 1.25}rem` } : null"
							>
								<RouterLink v-if="c.options === 'CLAT Admission Candidate' && r[c.fieldname]" :to="{ name: 'candidate', params: { name: r[c.fieldname] } }" class="hover:underline">{{ r[c.fieldname] }}</RouterLink>
								<template v-else>{{ show(c, r[c.fieldname]) }}</template>
							</td>
						</tr>
						<tr v-if="!rows.length"><td :colspan="columns.length" class="px-3 py-10 text-center text-p-sm text-ink-gray-4">No rows for these filters.</td></tr>
					</tbody>
				</table>
			</div>
			</div>
		</template>
	</div>
</template>

<script setup>
import PageHeader from "../components/layout/PageHeader.vue";
import { Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { errorMessage } from "../../shared/clat/notify";
import FieldInput from "../components/records/FieldInput.vue";
import { reportFor } from "../config/sections";
import { recordsApi } from "../services/records";
import { downloadCsv } from "../utils/csv";
import { display } from "../utils/fields";

const props = defineProps({ slug: { type: String, required: true } });
const route = useRoute();
const report = computed(() => reportFor(props.slug));
const values = reactive(Object.fromEntries((report.value?.filters || []).map((f) => [f.fieldname, route.query[f.fieldname] || null])));
const columns = ref([]);
const rows = ref([]);
const loading = ref(false);
const error = ref("");

const missing = computed(() => (report.value?.filters || []).filter((f) => f.reqd && !values[f.fieldname]).map((f) => f.label));
const ready = computed(() => !missing.value.length);
const hasTree = computed(() => rows.value.some((r) => r.indent));
const NUM = ["Int", "Float", "Currency", "Percent"];
const numeric = (c) => NUM.includes(c.fieldtype);
const show = (c, v) => display({ fieldtype: c.fieldtype }, v);
const BAD = new Set(["Not sent", "Different link"]);
const tone = (v) => (typeof v === "string" && (BAD.has(v) || / differ$/.test(v)) ? "text-ink-red-4" : v === "Yes" || v === "All match" ? "text-ink-green-4" : "");

/** Report columns come as dicts or as "Label:Type/Options:width" strings. */
function normalizeColumn(c, i) {
	if (typeof c === "object") return { fieldname: c.fieldname || c.id || `c${i}`, label: c.label || c.fieldname, fieldtype: c.fieldtype || "Data", options: c.options };
	const [label, type = "Data"] = String(c).split(":");
	const [fieldtype, options] = type.split("/");
	return { fieldname: `c${i}`, label, fieldtype, options };
}

async function run() {
	loading.value = true;
	error.value = "";
	try {
		const filters = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== null && v !== ""));
		const res = await recordsApi.runReport(report.value.name, filters);
		columns.value = (res.columns || []).map(normalizeColumn);
		rows.value = (res.result || [])
			.filter((r) => r && typeof r === "object")
			.map((r) => (Array.isArray(r) ? Object.fromEntries(columns.value.map((c, i) => [c.fieldname, r[i]])) : r));
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		loading.value = false;
	}
}

function exportCsv() {
	downloadCsv(`${props.slug}.csv`, columns.value.map((c) => ({ label: c.label, get: (r) => r[c.fieldname] })), rows.value);
}

if (ready.value) run();
</script>
