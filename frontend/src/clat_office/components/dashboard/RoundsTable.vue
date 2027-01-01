<template>
	<!-- One line per round: where its candidates are (stage bar) and the numbers staff act on.
	     A row opens its round, each number opens those candidates. Entries per page, sort by any
	     heading, page buttons: the shared DataTable. -->
	<DashPanel description="Active rounds first, then the most to verify">
		<template #title>Rounds <span class="font-normal text-ink-gray-7">({{ rounds.length }})</span></template>
		<template #actions>
			<FormControl v-model="q" type="search" placeholder="Find a round" aria-label="Find a round" class="w-full sm:w-56">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-6" aria-hidden="true" /></template>
			</FormControl>
		</template>
		<!-- stage colours for the bars -->
		<ul class="hidden flex-wrap gap-x-4 gap-y-1 px-6 pb-4 text-xs text-ink-gray-7 xl:flex" aria-hidden="true">
			<li v-for="s in stages" :key="s.label" class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full" :class="THEME_FILL[s.theme]" />{{ s.label }}</li>
		</ul>
		<!-- desktop: the table; narrower screens: one card per round -->
		<DataTable v-model:page="page" v-model:sort="sort" embedded :grid="!wide" :columns="columns" :rows="rows" :total="sorted.length" :row-to="can('rounds') ? (r) => ({ name: 'round', params: { name: r.name } }) : null" :empty-text="`No round matches “${q}”.`">
			<template #toolbar>
				<Button v-if="can('rounds')" variant="subtle" icon-right="lucide-arrow-right" label="Manage rounds" :route="{ name: 'rounds' }" />
			</template>
			<template #sub="{ row: r }"><RoundStatus :r="r" /></template>
			<template #cell-stages="{ row: r }"><StageBar :r="r" /></template>
			<template v-for="c in cols" :key="c.key" #[`cell-${c.key}`]="{ row: r }">
				<RouterLink v-if="r[c.key]" :to="routeFor(c.statuses, r.name)" class="-mr-1.5 rounded px-1.5 py-0.5 font-medium hover:bg-surface-gray-2 hover:text-clat-accent" :class="c.key === 'verify' ? 'text-ink-amber-9' : 'text-ink-gray-9'" :aria-label="`${r.name}, ${c.label}: ${r[c.key]}`">{{ r[c.key] }}</RouterLink>
				<template v-else><span class="text-ink-gray-5" aria-hidden="true">–</span><span class="sr-only">0</span></template>
			</template>
			<template #cell-total="{ row: r }">
				<RouterLink :to="routeFor([], r.name)" class="-mr-1.5 rounded px-1.5 py-0.5 font-semibold text-ink-gray-9 hover:bg-surface-gray-2 hover:text-clat-accent" :aria-label="`${r.name}: ${r.total} candidates`">{{ r.total }}</RouterLink>
			</template>
			<template #card="{ row: r }">
				<div class="flex items-start justify-between gap-3">
					<div class="min-w-0">
						<component :is="can('rounds') ? RouterLink : 'span'" :to="can('rounds') ? { name: 'round', params: { name: r.name } } : undefined" class="block break-words font-bold text-ink-gray-9 hover:text-clat-accent">{{ r.name }}</component>
						<RoundStatus :r="r" />
					</div>
					<RouterLink :to="routeFor([], r.name)" class="shrink-0 text-right" :aria-label="`${r.name}: ${r.total} candidates`">
						<span class="block text-base font-semibold leading-5 tabular-nums text-ink-gray-9">{{ r.total }}</span>
						<span class="text-xs text-ink-gray-7">total</span>
					</RouterLink>
				</div>
				<StageBar :r="r" class="mt-3" />
				<!-- only the numbers that are not zero -->
				<p class="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-[0.8125rem] text-ink-gray-7">
					<template v-for="c in COLS" :key="c.key">
						<RouterLink v-if="r[c.key]" :to="routeFor(c.statuses, r.name)" class="hover:text-clat-accent">{{ c.label }} <b class="tabular-nums" :class="c.key === 'verify' ? 'text-ink-amber-8' : 'text-ink-gray-9'">{{ r[c.key] }}</b></RouterLink>
					</template>
					<span v-if="!COLS.some((c) => r[c.key])">Nothing to verify, due or admitted</span>
				</p>
			</template>
		</DataTable>
	</DashPanel>
</template>

<script setup>
import { Button, FormControl } from "frappe-ui";
import { computed, h, ref, watch } from "vue";
import { RouterLink } from "vue-router";
import DashPanel from "./DashPanel.vue";
import DataTable from "../common/DataTable.vue";
import { gridSize, usePageSize } from "../../composables/usePageSize";
import { useMedia } from "../../composables/usePhone";
import { THEME_FILL } from "../../config/statuses";
import { can, session } from "../../stores/session";

const props = defineProps({
	rounds: { type: Array, required: true }, // [{ name, by_status: { status: count }, total }]
	stages: { type: Array, required: true }, // [{ label, theme, hint, statuses }], every stage incl. Closed
	routeFor: { type: Function, required: true }, // (statuses, round) => candidates route
	verify: { type: Array, required: true }, // statuses the To verify card counts
});
const sum = (r, statuses) => statuses.reduce((t, st) => t + (r.by_status[st] || 0), 0);
const admitted = computed(() => props.stages.find((s) => s.theme === "green")?.statuses || []);
// the numbers staff act on (same buckets as the KPI cards)
const COLS = [
	{ key: "verify", label: "To verify", hint: "Forms submitted and interviews scheduled", get statuses() { return props.verify; } },
	{ key: "fee", label: "Fee due", hint: "University fee link sent, not paid", statuses: ["Fee Pending"] },
	{ key: "admitted", label: "Admitted", hint: "Paid, reported or enrolled", get statuses() { return admitted.value; } },
];

const q = ref("");
const wide = useMedia("(min-width: 1280px)");
const meta = computed(() => Object.fromEntries((session.boot.rounds || []).map((r) => [r.name, r])));
const info = (name) => meta.value[name] || {};
// each round with its counts under the column keys, so the headings can sort by them
const counted = computed(() => props.rounds.map((r) => ({ ...r, ...Object.fromEntries(COLS.map((c) => [c.key, sum(r, c.statuses)])) })));
const shown = computed(() => {
	const t = q.value.trim().toLowerCase();
	return t ? counted.value.filter((r) => `${r.name} ${info(r.name).clat_programme || ""}`.toLowerCase().includes(t)) : counted.value;
});
// Active rounds first, then the most to verify, then the biggest, until a heading is clicked
const byUrgency = (a, b) =>
	(info(b.name).status === "Active") - (info(a.name).status === "Active") || b.verify - a.verify || b.total - a.total || a.name.localeCompare(b.name);
const sort = ref({ key: "", asc: true });
const sorted = computed(() => {
	const { key, asc } = sort.value;
	if (!key) return [...shown.value].sort(byUrgency);
	const by = (a, b) => (key === "name" ? a.name.localeCompare(b.name, undefined, { numeric: true }) : a[key] - b[key]);
	return [...shown.value].sort((a, b) => (asc ? by(a, b) : by(b, a)) || byUrgency(a, b));
});
const page = ref(1);
const pageSize = usePageSize();
watch(q, () => (page.value = 1));
const rows = computed(() => {
	const size = wide.value ? pageSize.value : gridSize(pageSize.value);
	return sorted.value.slice((page.value - 1) * size, page.value * size);
});
// Fee due / Admitted only when some round has them, so the columns stay the same on every page
const cols = computed(() => COLS.filter((c) => c.key === "verify" || counted.value.some((r) => r[c.key])));
const columns = computed(() => [
	{ key: "name", label: "Round", primary: true, class: "max-w-[420px]" },
	{ key: "stages", label: "Stages", sortable: false, class: "w-[36%]" },
	...cols.value.map((c) => ({ key: c.key, label: c.label, align: "right" })),
	{ key: "total", label: "Total", align: "right" },
]);

// the line under a round's name: its programme and status
const RoundStatus = (p) => {
	const i = info(p.r.name);
	return h("span", { class: "mt-0.5 flex items-center gap-1.5 whitespace-nowrap text-xs text-ink-gray-7" }, [
		i.clat_programme ? h("span", i.clat_programme) : null,
		i.clat_programme && i.status ? h("span", { "aria-hidden": "true" }, "·") : null,
		i.status ? h("span", { class: "inline-flex items-center gap-1" }, [i.status === "Active" ? h("span", { class: "size-1.5 rounded-full bg-surface-green-7", "aria-hidden": "true" }) : null, i.status]) : null,
	]);
};
RoundStatus.props = ["r"];

// one bar of the round's stages, as long as the round is big (the largest round fills the track);
// screen readers get the counts
const maxTotal = computed(() => Math.max(1, ...props.rounds.map((r) => r.total)));
const StageBar = (p) => {
	const parts = props.stages.map((s) => [s, sum(p.r, s.statuses)]).filter(([, n]) => n);
	return h("div", { class: "h-2 rounded-full bg-surface-gray-1" }, [
		h(
			"div",
			{
				class: "flex h-full gap-px overflow-hidden rounded-full",
				style: { width: `${Math.max(4, (p.r.total / maxTotal.value) * 100)}%` },
				role: "img",
				"aria-label": parts.map(([s, n]) => `${s.label} ${n}`).join(", ") || "No candidates",
			},
			parts.map(([s, n]) => h("div", { class: THEME_FILL[s.theme], style: { width: `${(n / (p.r.total || 1)) * 100}%` }, title: `${s.label}: ${n}` })),
		),
	]);
};
StageBar.props = ["r"];
</script>
