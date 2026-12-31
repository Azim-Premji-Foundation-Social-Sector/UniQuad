<template>
	<!-- One line per round: where its candidates are (stage bar) and the numbers staff act on.
	     Each number opens those candidates. The first 10 show; "Show all" lists the rest. -->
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
		<!-- desktop: table -->
		<div class="hidden border-t border-outline-gray-1 xl:block">
			<table class="w-full table-fixed text-sm">
				<thead class="bg-surface-gray-1 text-left text-xs text-ink-gray-7">
					<tr>
						<th scope="col" class="w-[34%] py-2.5 pl-6 pr-3">Round</th>
						<th scope="col" class="px-4 py-2.5">Stages</th>
						<th v-for="c in cols" :key="c.key" scope="col" class="w-28 whitespace-nowrap px-4 py-2.5 text-right" :title="c.hint">{{ c.label }}</th>
						<th scope="col" class="w-24 py-2.5 pl-4 pr-6 text-right">Total</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="r in visible" :key="r.name" class="transition hover:bg-surface-gray-1">
						<td class="py-3.5 pl-6 pr-3"><RoundName :r="r" /></td>
						<td class="px-4 py-3.5"><StageBar :r="r" /></td>
						<td v-for="c in cols" :key="c.key" class="px-4 py-3.5 text-right tabular-nums">
							<RouterLink v-if="c.count(r)" :to="routeFor(c.statuses, r.name)" class="-mr-1.5 rounded px-1.5 py-0.5 font-medium hover:bg-surface-gray-2 hover:text-clat-accent" :class="c.key === 'verify' ? 'text-ink-amber-9' : 'text-ink-gray-9'" :aria-label="`${r.name}, ${c.label}: ${c.count(r)}`">{{ c.count(r) }}</RouterLink>
							<template v-else><span class="text-ink-gray-5" aria-hidden="true">–</span><span class="sr-only">0</span></template>
						</td>
						<td class="py-3.5 pl-4 pr-6 text-right tabular-nums">
							<RouterLink :to="routeFor([], r.name)" class="-mr-1.5 rounded px-1.5 py-0.5 font-semibold text-ink-gray-9 hover:bg-surface-gray-2 hover:text-clat-accent" :aria-label="`${r.name}: ${r.total} candidates`">{{ r.total }}</RouterLink>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<!-- phone and tablet: one card per round (two per row on tablet) -->
		<ul class="grid grid-cols-1 gap-px border-t border-outline-gray-1 bg-surface-gray-2 md:grid-cols-2 xl:hidden">
			<li v-for="r in visible" :key="r.name" class="bg-surface-base px-4 py-4 sm:px-6">
				<div class="flex items-start justify-between gap-3">
					<RoundName :r="r" />
					<RouterLink :to="routeFor([], r.name)" class="shrink-0 text-right" :aria-label="`${r.name}: ${r.total} candidates`">
						<span class="block text-base font-semibold leading-5 tabular-nums text-ink-gray-9">{{ r.total }}</span>
						<span class="text-xs text-ink-gray-7">total</span>
					</RouterLink>
				</div>
				<StageBar :r="r" class="mt-3" />
				<!-- only the numbers that are not zero -->
				<p class="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-[0.8125rem] text-ink-gray-7">
					<template v-for="c in COLS" :key="c.key">
						<RouterLink v-if="c.count(r)" :to="routeFor(c.statuses, r.name)" class="hover:text-clat-accent">{{ c.label }} <b class="tabular-nums" :class="c.key === 'verify' ? 'text-ink-amber-8' : 'text-ink-gray-9'">{{ c.count(r) }}</b></RouterLink>
					</template>
					<span v-if="!COLS.some((c) => c.count(r))">Nothing to verify, due or admitted</span>
				</p>
			</li>
		</ul>
		<p v-if="!shown.length" class="px-5 py-10 text-center text-sm text-ink-gray-7">No round matches “{{ q }}”.</p>
		<div class="mt-auto flex flex-wrap items-center justify-between gap-3 border-t border-outline-gray-1 px-4 py-3 text-sm text-ink-gray-7 sm:px-6">
			<span class="tabular-nums">Showing {{ visible.length }} of {{ shown.length }}{{ q ? ` matching (${rounds.length} rounds)` : " rounds" }}</span>
			<div class="flex items-center gap-2">
				<Button v-if="shown.length > LIMIT" variant="ghost" :icon-right="all ? 'lucide-chevron-up' : 'lucide-chevron-down'" :label="all ? 'Show fewer' : `Show all ${shown.length}`" @click="all = !all" />
				<Button v-if="can('rounds')" variant="subtle" icon-right="lucide-arrow-right" label="Manage rounds" :route="{ name: 'rounds' }" />
			</div>
		</div>
	</DashPanel>
</template>

<script setup>
import { Button, FormControl } from "frappe-ui";
import { computed, h, ref } from "vue";
import { RouterLink } from "vue-router";
import DashPanel from "./DashPanel.vue";
import { THEME_FILL } from "../../config/statuses";
import { can, session } from "../../stores/session";

const LIMIT = 10;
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
	{ key: "verify", label: "To verify", hint: "Forms submitted and interviews scheduled", get statuses() { return props.verify; }, count: (r) => sum(r, props.verify) },
	{ key: "fee", label: "Fee due", hint: "University fee link sent, not paid", statuses: ["Fee Pending"], count: (r) => sum(r, ["Fee Pending"]) },
	{ key: "admitted", label: "Admitted", hint: "Paid, reported or enrolled", get statuses() { return admitted.value; }, count: (r) => sum(r, admitted.value) },
];

const q = ref("");
const all = ref(false);
const meta = computed(() => Object.fromEntries((session.boot.rounds || []).map((r) => [r.name, r])));
const info = (name) => meta.value[name] || {};
// Active rounds first, then the most to verify, then the biggest; the search narrows by name or programme
const sorted = computed(() =>
	[...props.rounds].sort(
		(a, b) =>
			(info(b.name).status === "Active") - (info(a.name).status === "Active") ||
			sum(b, props.verify) - sum(a, props.verify) ||
			b.total - a.total ||
			a.name.localeCompare(b.name),
	),
);
const shown = computed(() => {
	const t = q.value.trim().toLowerCase();
	return t ? sorted.value.filter((r) => `${r.name} ${info(r.name).clat_programme || ""}`.toLowerCase().includes(t)) : sorted.value;
});
const visible = computed(() => (all.value ? shown.value : shown.value.slice(0, LIMIT)));
// table columns: To verify always; Fee due / Admitted only when a shown round has some
const cols = computed(() => COLS.filter((c) => c.key === "verify" || visible.value.some((r) => c.count(r))));

// round name (wraps, never cut) with its programme and status
const RoundName = (p) => {
	const r = p.r;
	const i = info(r.name);
	const cls = "block font-medium text-ink-gray-9";
	const name = can("rounds")
		? h(RouterLink, { to: { name: "round", params: { name: r.name } }, class: [cls, "hover:text-clat-accent hover:underline"] }, () => r.name)
		: h("span", { class: cls }, r.name);
	return h("div", { class: "min-w-0" }, [
		name,
		h("span", { class: "mt-0.5 flex items-center gap-1.5 whitespace-nowrap text-xs text-ink-gray-7" }, [
			i.clat_programme ? h("span", i.clat_programme) : null,
			i.clat_programme && i.status ? h("span", { "aria-hidden": "true" }, "·") : null,
			i.status ? h("span", { class: "inline-flex items-center gap-1" }, [i.status === "Active" ? h("span", { class: "size-1.5 rounded-full bg-surface-green-7", "aria-hidden": "true" }) : null, i.status]) : null,
		]),
	]);
};
RoundName.props = ["r"];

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
