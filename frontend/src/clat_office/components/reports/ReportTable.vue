<template>
	<!-- A report's rows as a DataTables-style table: entries per page, search, sort by any column,
	     "Showing 1 to 10 of N entries" and page buttons. Rows marked `bold` (the report's Total) are
	     kept out of search, sort and paging and always shown at the bottom. -->
	<div class="rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm">
		<div class="flex flex-wrap items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3">
			<label class="flex items-center gap-2 text-sm text-ink-gray-7">
				Show
				<select v-model.number="pageSize" class="h-8 rounded-md border-outline-gray-2 bg-surface-gray-1 py-0 pl-2 pr-7 text-sm" aria-label="Entries per page">
					<option v-for="n in PAGE_SIZES" :key="n" :value="n">{{ n === ALL ? "All" : n }}</option>
				</select>
				entries
			</label>
			<div class="w-full sm:w-64">
				<FormControl v-model="search" type="text" placeholder="Search in the results" aria-label="Search in the results">
					<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
				</FormControl>
			</div>
		</div>

		<div class="relative overflow-x-auto">
			<table class="w-full min-w-[720px] text-sm">
				<thead class="bg-surface-gray-1 text-left text-xs text-ink-gray-6">
					<tr>
						<th v-for="c in columns" :key="c.fieldname" class="whitespace-nowrap px-3 py-2.5 font-semibold" :class="numeric(c) ? 'text-right' : ''" :aria-sort="sortKey === c.fieldname ? (sortAsc ? 'ascending' : 'descending') : 'none'">
							<button type="button" class="inline-flex items-center gap-1 hover:text-ink-gray-9" :class="numeric(c) ? 'flex-row-reverse' : ''" @click="sortBy(c.fieldname)">
								{{ c.label }}
								<span :class="[sortKey !== c.fieldname ? 'lucide-chevrons-up-down text-ink-gray-4' : sortAsc ? 'lucide-chevron-up' : 'lucide-chevron-down', 'size-3.5']" aria-hidden="true" />
							</button>
						</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(r, i) in [...pageRows, ...pinned]" :key="i" class="border-t border-outline-gray-1" :class="r.bold || (r.indent === 0 && hasTree) ? 'bg-surface-gray-1 font-semibold' : 'hover:bg-surface-gray-1/60'">
						<td
							v-for="(c, ci) in columns"
							:key="c.fieldname"
							class="max-w-[280px] truncate px-3 py-2 text-ink-gray-8"
							:class="[numeric(c) ? 'text-right tabular-nums' : '', tone(r[c.fieldname])]"
							:style="ci === 0 && r.indent ? { paddingLeft: `${0.75 + r.indent * 1.25}rem` } : null"
						>
							<slot name="cell" :row="r" :column="c" />
						</td>
					</tr>
					<tr v-if="!pageRows.length && !pinned.length">
						<td :colspan="columns.length" class="px-3 py-10 text-center text-p-sm text-ink-gray-4">{{ search ? "No rows match your search." : "No rows for these filters." }}</td>
					</tr>
				</tbody>
			</table>
		</div>

		<div class="flex flex-wrap items-center justify-between gap-3 border-t border-outline-gray-1 px-4 py-3 text-sm text-ink-gray-6">
			<p>
				<template v-if="filtered.length">Showing {{ start + 1 }} to {{ Math.min(start + size, filtered.length) }} of {{ filtered.length }} entries</template>
				<template v-else>Showing 0 entries</template>
				<template v-if="search && filtered.length !== body.length"> (filtered from {{ body.length }})</template>
			</p>
			<nav v-if="pages > 1" class="flex items-center gap-1" aria-label="Pages">
				<Button size="sm" label="Previous" :disabled="page === 1" @click="page--" />
				<template v-for="(p, i) in pageButtons" :key="i">
					<span v-if="p === GAP" class="px-1 text-ink-gray-4">…</span>
					<Button v-else size="sm" :variant="p === page ? 'solid' : 'subtle'" :label="String(p)" :aria-current="p === page ? 'page' : undefined" @click="page = p" />
				</template>
				<Button size="sm" label="Next" :disabled="page === pages" @click="page++" />
			</nav>
		</div>
	</div>
</template>

<script setup>
import { Button, FormControl } from "frappe-ui";
import { computed, ref, watch } from "vue";

const props = defineProps({
	columns: { type: Array, required: true }, // [{ fieldname, label, fieldtype, options }]
	rows: { type: Array, required: true }, // [{ [fieldname]: value, bold?, indent? }]
});
const emit = defineEmits(["update:visible"]);

const ALL = 0;
const GAP = "gap";
const PAGE_SIZES = [10, 25, 50, 100, ALL];
const NUM = ["Int", "Float", "Currency", "Percent"];
const numeric = (c) => NUM.includes(c.fieldtype);
const BAD = new Set(["Not sent", "Different link"]);
const tone = (v) => (typeof v === "string" && (BAD.has(v) || / differ$/.test(v)) ? "text-ink-red-8" : v === "Yes" || v === "All match" ? "text-ink-green-8" : "");

const pageSize = ref(25);
const search = ref("");
const page = ref(1);
const sortKey = ref("");
const sortAsc = ref(true);

// tree reports (indent) keep their own order: no sorting there
const hasTree = computed(() => props.rows.some((r) => r.indent));
const pinned = computed(() => props.rows.filter((r) => r.bold));
const body = computed(() => props.rows.filter((r) => !r.bold));
const filtered = computed(() => {
	const q = search.value.trim().toLowerCase();
	let list = q ? body.value.filter((r) => props.columns.some((c) => String(r[c.fieldname] ?? "").toLowerCase().includes(q))) : body.value;
	if (sortKey.value && !hasTree.value) {
		const col = props.columns.find((c) => c.fieldname === sortKey.value);
		const num = col && numeric(col);
		const dir = sortAsc.value ? 1 : -1;
		list = [...list].sort((a, b) => {
			const x = a[sortKey.value];
			const y = b[sortKey.value];
			if (x == null || x === "") return 1;
			if (y == null || y === "") return -1;
			return (num ? Number(x) - Number(y) : String(x).localeCompare(String(y), undefined, { numeric: true })) * dir;
		});
	}
	return list;
});
const size = computed(() => pageSize.value || filtered.value.length || 1);
const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / size.value)));
const start = computed(() => (page.value - 1) * size.value);
const pageRows = computed(() => filtered.value.slice(start.value, start.value + size.value));
// 1 … 4 5 6 … 12
const pageButtons = computed(() => {
	const n = pages.value;
	const p = page.value;
	if (n <= 7) return Array.from({ length: n }, (_, i) => i + 1);
	const out = [1];
	if (p > 3) out.push(GAP);
	for (let i = Math.max(2, p - 1); i <= Math.min(n - 1, p + 1); i++) out.push(i);
	if (p < n - 2) out.push(GAP);
	out.push(n);
	return out;
});

function sortBy(key) {
	if (sortKey.value === key) sortAsc.value = !sortAsc.value;
	else {
		sortKey.value = key;
		sortAsc.value = true;
	}
}

watch([search, pageSize, () => props.rows], () => (page.value = 1));
watch(pages, (n) => page.value > n && (page.value = n));
// what Export CSV should write: the searched and sorted rows (all pages) and the Total
watch([filtered, pinned], () => emit("update:visible", [...filtered.value, ...pinned.value]), { immediate: true });
</script>
