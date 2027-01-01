<template>
	<!-- The office lists' table: entries per page, sort by any column, tick rows (kept across pages),
	     page buttons. It shows the rows it is given: the page loads, filters, sorts and cuts them.
	     Phones get one card per row instead of a table that scrolls sideways. `grid` with a #card slot
	     shows the rows as cards, three in a row, with the same ticks and page buttons.
	     `embedded`: part of a card on a longer page. It has no box of its own and does not scroll
	     inside; its headings stay at the top of the page while its rows go by. -->
	<div :class="embedded ? 'clat-table-embedded border-t border-outline-gray-1' : 'rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm'">
		<div class="flex min-h-[3.25rem] flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-outline-gray-1 px-4 py-2.5" :class="selected.length ? 'sticky top-0 z-20 rounded-t-xl bg-clat-accent-soft' : ''">
			<div class="flex flex-wrap items-center gap-x-4 gap-y-2">
				<label v-if="(phone || grid) && selectable && rows.length" class="flex items-center gap-2 text-sm text-ink-gray-8">
					<input type="checkbox" :checked="allTicked" :indeterminate="someTicked" aria-label="Select all on this page" @change="tickAll" />
					All
				</label>
				<label v-if="!selected.length" class="flex items-center gap-2 text-sm text-ink-gray-7">
					Show
					<select v-model.number="pageSize" class="h-8 rounded-md border-outline-gray-2 bg-surface-base py-0 pl-2 pr-7 text-sm" aria-label="Entries per page">
						<option v-for="n in PAGE_SIZES" :key="n" :value="n">{{ grid ? gridSize(n) : n }}</option>
					</select>
					entries
				</label>
				<template v-else>
					<span class="text-sm font-bold text-clat-accent" aria-live="polite">{{ selected.length }} selected</span>
					<Button variant="ghost" label="Clear selection" @click="selected = []" />
				</template>
			</div>
			<div class="flex flex-wrap items-center gap-2"><slot name="toolbar" /></div>
		</div>
		<slot name="notice" />

		<div v-if="loading && !rows.length" class="space-y-2 p-4" aria-busy="true"><Skeleton v-for="i in 6" :key="i" class="h-10 w-full" /></div>
		<div v-else-if="!rows.length" class="px-4 py-12 text-center text-p-sm text-ink-gray-5"><slot name="empty">{{ emptyText }}</slot></div>

		<ul v-else-if="grid" class="grid gap-3 p-4 md:grid-cols-2 xl:grid-cols-3" :aria-busy="loading">
			<li
				v-for="r in rows"
				:key="r.name"
				class="group flex gap-3 rounded-xl border p-4 shadow-sm transition"
				:class="[isTicked(r) ? 'border-clat-accent bg-clat-accent-soft' : 'border-outline-gray-2 bg-surface-base hover:border-clat-accent/30 hover:shadow-md', rowTo ? 'cursor-pointer' : '']"
				@click="open($event, r)"
			>
				<label v-if="selectable" class="-m-2 flex h-fit cursor-pointer p-2"><input v-model="selected" type="checkbox" class="mt-0.5" :value="r.name" :aria-label="`Select ${labelOf(r)}`" /></label>
				<div class="min-w-0 flex-1"><slot name="card" :row="r" /></div>
			</li>
		</ul>

		<ul v-else-if="phone" class="divide-y divide-outline-gray-1" :aria-busy="loading">
			<li v-for="r in rows" :key="r.name" class="clat-press flex gap-1 py-3 pr-4" :class="[selectable ? 'pl-1' : 'pl-4', isTicked(r) ? 'bg-clat-accent-soft' : '']" @click="open($event, r)">
				<label v-if="selectable" class="flex size-11 shrink-0 items-start justify-center pt-0.5"><input v-model="selected" type="checkbox" class="mt-0.5" :value="r.name" :aria-label="`Select ${labelOf(r)}`" /></label>
				<div class="min-w-0 flex-1">
					<component :is="rowTo ? RouterLink : 'div'" :to="rowTo?.(r)" class="block break-words text-base font-bold text-ink-gray-9">
						<slot :name="`cell-${primary.key}`" :row="r" :value="r[primary.key]">{{ text(primary, r) }}</slot>
					</component>
					<div v-if="primary.sub?.(r)" class="text-xs text-ink-gray-6">{{ primary.sub(r) }}</div>
					<dl class="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-2">
						<div v-for="c in others" :key="c.key" class="min-w-0">
							<dt class="text-xs text-ink-gray-6">{{ c.label }}</dt>
							<dd class="break-words text-sm text-ink-gray-8"><slot :name="`cell-${c.key}`" :row="r" :value="r[c.key]">{{ text(c, r) }}</slot></dd>
						</div>
					</dl>
				</div>
			</li>
		</ul>

		<!-- long pages (25 rows and more) scroll inside the box: the headings and the page buttons stay in view -->
		<div v-else :class="embedded ? '' : 'max-h-[70dvh] overflow-auto'">
			<table class="w-full text-sm" :style="{ minWidth }" :aria-busy="loading">
				<thead class="sticky top-0 z-10 bg-surface-gray-1 text-left text-xs">
					<tr>
						<th v-if="selectable" class="w-10 px-4 py-2.5"><input type="checkbox" :checked="allTicked" :indeterminate="someTicked" aria-label="Select all on this page" @change="tickAll" /></th>
						<th v-for="c in columns" :key="c.key" scope="col" class="whitespace-nowrap px-3 py-2.5" :class="c.align === 'right' ? 'text-right' : ''" :aria-sort="c.sortable === false ? undefined : sort.key !== c.key ? 'none' : sort.asc ? 'ascending' : 'descending'">
							<template v-if="c.sortable === false">{{ c.label }}</template>
							<button v-else type="button" class="inline-flex items-center gap-1 align-middle font-bold hover:text-clat-accent" :class="c.align === 'right' ? 'flex-row-reverse' : ''" @click="sortBy(c.key)">
								{{ c.label }}
								<span :class="[sort.key !== c.key ? 'lucide-chevrons-up-down text-ink-gray-4' : sort.asc ? 'lucide-chevron-up text-clat-accent' : 'lucide-chevron-down text-clat-accent', 'size-3.5']" aria-hidden="true" />
							</button>
						</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="r in rows" :key="r.name" class="border-t border-outline-gray-1" :class="[rowTo ? 'cursor-pointer' : '', isTicked(r) ? 'bg-clat-accent-soft' : 'hover:bg-surface-gray-1']" @click="open($event, r)">
						<td v-if="selectable" class="p-0"><label class="flex cursor-pointer items-center px-4 py-2.5"><input v-model="selected" type="checkbox" :value="r.name" :aria-label="`Select ${labelOf(r)}`" /></label></td>
						<td v-for="c in columns" :key="c.key" class="px-3 py-2" :class="[c.align === 'right' ? 'text-right tabular-nums' : '', c.class || 'max-w-[260px] truncate', c === primary ? '' : 'text-ink-gray-7']">
							<template v-if="c === primary">
								<component :is="rowTo ? RouterLink : 'div'" :to="rowTo?.(r)" class="block truncate font-bold text-ink-gray-9 hover:text-clat-accent" :title="text(c, r)">
									<slot :name="`cell-${c.key}`" :row="r" :value="r[c.key]">{{ text(c, r) }}</slot>
								</component>
								<slot name="sub" :row="r"><div v-if="c.sub?.(r)" class="truncate text-xs text-ink-gray-6">{{ c.sub(r) }}</div></slot>
							</template>
							<slot v-else :name="`cell-${c.key}`" :row="r" :value="r[c.key]">{{ text(c, r) }}</slot>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<TablePager v-model:page="page" :total="total" :page-size="grid ? gridSize(pageSize) : pageSize" />
	</div>
</template>

<script setup>
import { Button, Skeleton } from "frappe-ui";
import { computed, watch } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { gridSize, PAGE_SIZES, usePageSize } from "../../composables/usePageSize";
import { usePhone } from "../../composables/usePhone";
import TablePager from "./TablePager.vue";

const props = defineProps({
	// [{ key, label, primary?, align?: "right", sortable?: false, phone?: false, class?, format?(row), sub?(row) }]
	// primary: the bold column that names the row (the first column when none is marked)
	// phone: false leaves the column off the phone cards
	columns: { type: Array, required: true },
	rows: { type: Array, default: () => [] }, // this page's rows; `name` is their id
	total: { type: Number, default: 0 }, // rows that match, on every page
	loading: { type: Boolean, default: false },
	selectable: { type: Boolean, default: false },
	grid: { type: Boolean, default: false }, // cards (#card slot) instead of a table; the page cuts rows by gridSize
	embedded: { type: Boolean, default: false }, // inside a card of a page with more on it
	rowTo: { type: Function, default: null }, // (row) => route: the name is a link and the whole row opens it
	rowLabel: { type: Function, default: null }, // (row) => the name read out for its checkbox
	emptyText: { type: String, default: "Nothing here yet." },
	minWidth: { type: String, default: "720px" }, // narrower screens scroll the table sideways in its box
});
const selected = defineModel("selected", { type: Array, default: () => [] }); // ticked row names
const page = defineModel("page", { type: Number, default: 1 });
const sort = defineModel("sort", { type: Object, default: () => ({ key: "", asc: true }) });

const router = useRouter();
const phone = usePhone();
const pageSize = usePageSize();
watch(pageSize, () => (page.value = 1));

const primary = computed(() => props.columns.find((c) => c.primary) || props.columns[0]);
const others = computed(() => props.columns.filter((c) => c !== primary.value && c.phone !== false));
const text = (c, r) => (c.format ? c.format(r) : (r[c.key] ?? "—"));
const labelOf = (r) => props.rowLabel?.(r) || r.name;

const isTicked = (r) => selected.value.includes(r.name);
const allTicked = computed(() => props.rows.length > 0 && props.rows.every(isTicked));
const someTicked = computed(() => !allTicked.value && props.rows.some(isTicked));
function tickAll() {
	const names = props.rows.map((r) => r.name);
	selected.value = allTicked.value ? selected.value.filter((n) => !names.includes(n)) : [...new Set([...selected.value, ...names])];
}

function sortBy(key) {
	sort.value = { key, asc: sort.value.key === key ? !sort.value.asc : true };
	page.value = 1;
}

// a click anywhere on the row opens it, except on its own links and checkbox, or while selecting text
function open(e, r) {
	if (!props.rowTo || e.target.closest("a, button, input, label") || window.getSelection()?.toString()) return;
	router.push(props.rowTo(r));
}
</script>
