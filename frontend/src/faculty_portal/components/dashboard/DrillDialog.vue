<template>
	<!-- A dashboard figure's records: search, column filters, sort, CSV export. A table from
	     640px, a card list on phones. -->
	<Dialog v-model:open="d.open.value" size="6xl">
		<template #title>
			<div class="flex min-w-0 items-center gap-3">
				<span class="flex size-9 shrink-0 items-center justify-center rounded-4 bg-fp-accent-soft text-fp-accent">
					<span class="lucide-table-2 size-5" aria-hidden="true" />
				</span>
				<div class="min-w-0">
					<h2 class="truncate text-xl-semibold text-ink-gray-9">{{ data?.title || "Details" }}</h2>
					<p v-if="data" class="text-sm text-ink-gray-5">{{ countLabel }}</p>
				</div>
			</div>
		</template>

		<div v-if="d.loading.value" class="flex items-center justify-center gap-2 py-16 text-sm text-ink-gray-5">
			<span class="lucide-loader-circle size-5 animate-spin" aria-hidden="true" />Loading data…
		</div>
		<LoadError v-else-if="d.error.value" compact what="these records" :error="d.error.value" @retry="d.show(d.kind.value)" />
		<template v-else-if="data">
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<TextInput v-model="d.search.value" type="search" placeholder="Search…" class="min-w-[12rem] flex-1" aria-label="Search records">
					<template #prefix><span class="lucide-search size-4" aria-hidden="true" /></template>
				</TextInput>
				<Select
					v-for="f in usableFilters"
					:key="f.key"
					v-model="d.filters[f.key]"
					class="w-full min-[480px]:w-44"
					:options="[{ label: `All ${f.label}`, value: '' }, ...f.options.map((o) => ({ label: o, value: o }))]"
					:placeholder="`All ${f.label}`"
					:aria-label="f.label"
				/>
				<Button icon-left="lucide-download" label="Export CSV" :disabled="!rows.length" @click="exportCsv" />
			</div>

			<EmptyState v-if="!rows.length" compact icon="lucide-inbox" title="No records found." />
			<template v-else>
				<!-- Below 1024px: one card per record -->
				<ul class="space-y-2 lg:hidden">
					<li v-for="(r, i) in rows" :key="i" class="rounded-5 border border-fp-border p-3">
						<dl class="grid grid-cols-[auto,1fr] items-center gap-x-3 gap-y-1.5 text-sm">
							<template v-for="c in data.columns" :key="c.key">
								<dt class="text-xs text-ink-gray-5">{{ c.label }}</dt>
								<dd class="min-w-0 break-words text-ink-gray-8"><DrillCell :col="c" :row="r" /></dd>
							</template>
						</dl>
					</li>
				</ul>
				<div class="hidden max-h-[60vh] overflow-auto rounded-5 border border-fp-border lg:block">
					<table class="w-full text-left text-sm">
						<thead class="sticky top-0 z-[1] bg-surface-gray-1 text-xs uppercase tracking-wide text-ink-gray-6">
							<tr>
								<th
									v-for="c in data.columns"
									:key="c.key"
									scope="col"
									class="whitespace-nowrap px-3 py-2.5 font-semibold"
									:class="{ 'text-center': c.type === 'external_link' }"
									:aria-sort="ariaSort(c)"
								>
									<button
										v-if="c.type !== 'button' && c.type !== 'external_link'"
										type="button"
										class="inline-flex items-center gap-1 hover:text-ink-gray-9"
										@click="d.toggleSort(c.key)"
									>
										{{ c.label }}<span :class="[sortIcon(c), 'size-3.5']" aria-hidden="true" />
									</button>
									<span v-else>{{ c.label }}</span>
								</th>
							</tr>
						</thead>
						<tbody>
							<tr v-for="(r, i) in rows" :key="i" class="border-t border-fp-border hover:bg-surface-gray-1">
								<td
									v-for="c in data.columns"
									:key="c.key"
									class="px-3 py-2.5 align-middle text-ink-gray-8"
									:class="{
										'whitespace-nowrap text-center': c.type === 'external_link',
										'whitespace-nowrap': c.type === 'button',
									}"
								>
									<DrillCell :col="c" :row="r" />
								</td>
							</tr>
						</tbody>
					</table>
				</div>
			</template>
		</template>
	</Dialog>
</template>

<script setup>
import { computed } from "vue";
import { Button, Dialog, Select, TextInput } from "frappe-ui";
import DrillCell from "./DrillCell.vue";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import { downloadCsv } from "../../composables/useDrilldown";

const props = defineProps({
	// the useDrilldown() state
	d: { type: Object, required: true },
});

const data = computed(() => props.d.data.value);
const rows = computed(() => props.d.rows.value);
// A filter with a single value narrows nothing: leave it out
const usableFilters = computed(() => (data.value?.filters || []).filter((f) => (f.options || []).length > 1));

const UNITS = { course: ["course", "courses"], student: ["student", "students"], session: ["session", "sessions"] };
const countLabel = computed(() => {
	const [one, many] = UNITS[data.value?.unit] || ["record", "records"];
	const n = rows.value.length;
	const total = data.value?.count ?? n;
	const word = total === 1 ? one : many;
	return n === total ? `${total} ${word}` : `${n} of ${total} ${word}`;
});

function sortIcon(c) {
	if (props.d.sort.key !== c.key) return "lucide-chevrons-up-down opacity-50";
	return props.d.sort.dir > 0 ? "lucide-arrow-up" : "lucide-arrow-down";
}
function ariaSort(c) {
	if (props.d.sort.key !== c.key) return undefined;
	return props.d.sort.dir > 0 ? "ascending" : "descending";
}
function exportCsv() {
	downloadCsv(data.value.title, data.value.columns, rows.value);
}
</script>
