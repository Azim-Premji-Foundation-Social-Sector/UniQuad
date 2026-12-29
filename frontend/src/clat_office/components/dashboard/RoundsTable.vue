<template>
	<!-- One line per round: candidates per stage (Closed included, so the stages add up to Total);
	     each number opens those candidates. The first 10 show; "Show all" lists the rest. -->
	<SectionCard icon="lucide-calendar-range" description="Active rounds first, then the largest. Stages add up to the total.">
		<template #title>Rounds <span class="text-base font-normal text-ink-gray-7">({{ rounds.length }})</span></template>
		<template #header-right>
			<FormControl v-model="q" type="search" placeholder="Find a round" aria-label="Find a round" class="w-full sm:w-52">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-6" aria-hidden="true" /></template>
			</FormControl>
		</template>
		<div class="-mx-4 -my-4 sm:-mx-5">
			<!-- desktop: table (six stages need the width) -->
			<div class="hidden overflow-x-auto xl:block">
				<table class="w-full min-w-[46rem] text-sm">
					<thead class="border-b border-outline-gray-2 text-left text-xs font-semibold text-ink-gray-7">
						<tr>
							<th scope="col" class="w-[22rem] py-2.5 pl-5 pr-3">Round</th>
							<th v-for="s in stages" :key="s.label" scope="col" class="whitespace-nowrap px-2 py-2.5 text-right" :title="s.hint">
								<span class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full" :class="THEME_FILL[s.theme]" aria-hidden="true" />{{ s.label }}</span>
							</th>
							<th scope="col" class="w-20 py-2.5 pl-2 pr-5 text-right">Total</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-outline-gray-1">
						<tr v-for="r in visible" :key="r.name" class="transition hover:bg-surface-gray-1">
							<td class="py-2 pl-5 pr-3"><RoundName :r="r" /><MiniBar :r="r" class="mt-1.5 max-w-60" /></td>
							<td v-for="s in stages" :key="s.label" class="px-2 py-2 text-right tabular-nums">
								<RouterLink v-if="count(r, s)" :to="routeFor(s.statuses, r.name)" class="-mr-1.5 rounded px-1.5 py-0.5 font-medium text-ink-gray-9 hover:bg-surface-gray-2 hover:text-clat-accent" :aria-label="`${r.name}, ${s.label}: ${count(r, s)}`">{{ count(r, s) }}</RouterLink>
								<template v-else><span class="text-ink-gray-5" aria-hidden="true">–</span><span class="sr-only">0</span></template>
							</td>
							<td class="py-2 pl-2 pr-5 text-right tabular-nums">
								<RouterLink :to="routeFor([], r.name)" class="-mr-1.5 rounded px-1.5 py-0.5 font-bold text-ink-gray-9 hover:bg-surface-gray-2 hover:text-clat-accent" :aria-label="`${r.name}: ${r.total} candidates`">{{ r.total }}</RouterLink>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<!-- phone and tablet: one card per round with every non-zero stage (two per row on tablet) -->
			<ul class="grid grid-cols-1 divide-y divide-outline-gray-1 sm:grid-cols-2 sm:gap-px sm:divide-y-0 sm:bg-surface-gray-2 xl:hidden">
				<li v-for="r in visible" :key="r.name" class="bg-surface-base px-4 py-3 sm:px-5">
					<div class="flex items-start justify-between gap-3">
						<RoundName :r="r" />
						<RouterLink :to="routeFor([], r.name)" class="shrink-0 text-right" :aria-label="`${r.name}: ${r.total} candidates`">
							<span class="block text-lg font-bold leading-none tabular-nums text-ink-gray-9">{{ r.total }}</span>
							<span class="text-xs text-ink-gray-7">total</span>
						</RouterLink>
					</div>
					<div class="mt-2 flex flex-wrap gap-1.5">
						<template v-for="s in stages" :key="s.label">
							<RouterLink v-if="count(r, s)" :to="routeFor(s.statuses, r.name)" class="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-8 hover:text-clat-accent">
								<span class="size-1.5 rounded-full" :class="THEME_FILL[s.theme]" aria-hidden="true" />{{ s.label }} <b class="tabular-nums">{{ count(r, s) }}</b>
							</RouterLink>
						</template>
					</div>
				</li>
			</ul>
			<p v-if="!shown.length" class="px-5 py-10 text-center text-p-sm text-ink-gray-7">No round matches “{{ q }}”.</p>
			<div class="flex flex-wrap items-center justify-between gap-3 border-t border-outline-gray-1 px-4 py-2.5 text-sm text-ink-gray-7 sm:px-5">
				<span class="tabular-nums">Showing {{ visible.length }} of {{ shown.length }}{{ q ? ` matching (${rounds.length} rounds)` : " rounds" }}</span>
				<div class="flex items-center gap-2">
					<Button v-if="shown.length > LIMIT" variant="ghost" :icon-right="all ? 'lucide-chevron-up' : 'lucide-chevron-down'" :label="all ? 'Show fewer' : `Show all ${shown.length}`" @click="all = !all" />
					<Button v-if="can('rounds')" variant="ghost" icon-right="lucide-arrow-right" label="Manage rounds" :route="{ name: 'rounds' }" />
				</div>
			</div>
		</div>
	</SectionCard>
</template>

<script setup>
import { Button, FormControl } from "frappe-ui";
import { computed, h, ref } from "vue";
import { RouterLink } from "vue-router";
import SectionCard from "../common/SectionCard.vue";
import { THEME_FILL } from "../../config/statuses";
import { can, session } from "../../stores/session";

const LIMIT = 10;
const props = defineProps({
	rounds: { type: Array, required: true }, // [{ name, by_status: { status: count }, total }]
	stages: { type: Array, required: true }, // [{ label, theme, hint, statuses }], every stage incl. Closed
	routeFor: { type: Function, required: true }, // (statuses, round) => candidates route
});
const q = ref("");
const all = ref(false);
const meta = computed(() => Object.fromEntries((session.boot.rounds || []).map((r) => [r.name, r])));
const info = (name) => meta.value[name] || {};
const count = (r, s) => s.statuses.reduce((t, st) => t + (r.by_status[st] || 0), 0);
// Active rounds first, then the biggest; the search narrows by name or programme
const sorted = computed(() =>
	[...props.rounds].sort((a, b) => (info(b.name).status === "Active") - (info(a.name).status === "Active") || b.total - a.total || a.name.localeCompare(b.name)),
);
const shown = computed(() => {
	const t = q.value.trim().toLowerCase();
	return t ? sorted.value.filter((r) => `${r.name} ${info(r.name).clat_programme || ""}`.toLowerCase().includes(t)) : sorted.value;
});
const visible = computed(() => (all.value ? shown.value : shown.value.slice(0, LIMIT)));

// round name (wraps, never cut) with its programme and status
const RoundName = (p) => {
	const r = p.r;
	const i = info(r.name);
	const cls = "block break-words font-medium text-ink-gray-9";
	const name = can("rounds")
		? h(RouterLink, { to: { name: "round", params: { name: r.name } }, class: [cls, "hover:text-clat-accent hover:underline"] }, () => r.name)
		: h("span", { class: cls }, r.name);
	return h("div", { class: "min-w-0" }, [
		name,
		h("span", { class: "flex items-center gap-1.5 text-xs text-ink-gray-7" }, [
			i.clat_programme ? h("span", i.clat_programme) : null,
			i.clat_programme && i.status ? h("span", { "aria-hidden": "true" }, "·") : null,
			i.status ? h("span", { class: i.status === "Active" ? "rounded-full bg-surface-green-2 px-1.5 font-medium text-ink-green-8" : "" }, i.status) : null,
		]),
	]);
};
RoundName.props = ["r"];

// thin stacked bar of the round's stages (same colours as the pipeline)
const MiniBar = (p) =>
	h(
		"div",
		{ class: "flex h-1.5 gap-px overflow-hidden rounded-full bg-surface-gray-2", "aria-hidden": "true" },
		props.stages
			.map((s) => [s, count(p.r, s)])
			.filter(([, n]) => n)
			.map(([s, n]) => h("div", { class: THEME_FILL[s.theme], style: { width: `${(n / (p.r.total || 1)) * 100}%` }, title: `${s.label}: ${n}` })),
	);
MiniBar.props = ["r"];
</script>
