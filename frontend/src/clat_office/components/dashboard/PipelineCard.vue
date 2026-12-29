<template>
	<!-- Where the candidates are now: one bar split by stage, then each stage with its statuses.
	     Every segment, stage and status links to the Candidates list with those statuses. -->
	<SectionCard title="Admission pipeline" description="Where candidates are now, by stage and status" icon="lucide-git-commit-horizontal">
		<template #header-right>
			<span class="hidden text-sm text-ink-gray-7 sm:inline"><span class="font-semibold tabular-nums text-ink-gray-9">{{ total }}</span> candidates</span>
		</template>
		<!-- the bar: wide segments carry their count, every segment has a tooltip and opens its stage -->
		<div class="flex h-6 w-full gap-0.5 overflow-hidden rounded-md bg-surface-gray-2" role="group" aria-label="Candidates by stage">
			<RouterLink
				v-for="s in rows.filter((x) => x.count)"
				:key="s.label"
				:to="routeFor(s.statuses)"
				class="flex min-w-1.5 items-center justify-center text-xs font-semibold text-white transition hover:brightness-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-white"
				:class="THEME_FILL[s.theme]"
				:style="{ width: `${(s.count / (total || 1)) * 100}%` }"
				:title="`${s.label}: ${s.count} (${pct(s.count)})`"
				:aria-label="`${s.label}: ${s.count} (${pct(s.count)}). Show them`"
			>
				<span v-if="s.count / (total || 1) >= 0.035" class="truncate px-1 tabular-nums" aria-hidden="true">{{ s.count }}</span>
			</RouterLink>
		</div>
		<!-- phone: one stage under another; tablet 3 x 2; desktop one row with dividers -->
		<ol class="mt-4 grid grid-cols-1 divide-y divide-outline-gray-1 sm:grid-cols-3 sm:gap-x-2 sm:gap-y-4 sm:divide-y-0 xl:grid-cols-6 xl:gap-x-0 xl:divide-x">
			<li v-for="s in rows" :key="s.label" class="min-w-0 py-1.5 sm:py-0 xl:px-2 xl:first:pl-0 xl:last:pr-0">
				<RouterLink
					:to="routeFor(s.statuses)"
					:aria-label="`${s.label}: ${s.count} candidates (${pct(s.count)}). Show them`"
					class="group flex items-center justify-between gap-3 rounded-lg px-2 py-1.5 transition hover:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-clat-accent/50 sm:block"
					:title="s.hint"
				>
					<span class="flex min-w-0 items-center gap-1.5 text-sm font-semibold text-ink-gray-8">
						<span class="size-2.5 shrink-0 rounded-full" :class="THEME_FILL[s.theme]" aria-hidden="true" />
						<span class="truncate group-hover:text-clat-accent">{{ s.label }}</span>
					</span>
					<span class="flex shrink-0 items-baseline gap-2 sm:mt-1">
						<span class="text-xl font-bold leading-none tabular-nums sm:text-[1.625rem]" :class="s.count ? 'text-ink-gray-9' : 'text-ink-gray-6'">{{ s.count }}</span>
						<span v-if="s.count" class="w-9 text-right text-sm font-medium tabular-nums text-ink-gray-7 sm:w-auto sm:text-left">{{ pct(s.count) }}</span>
					</span>
				</RouterLink>
				<!-- the statuses in the stage; an empty stage says so in one line -->
				<p v-if="!s.count" class="px-2 pb-1 text-[0.8125rem] text-ink-gray-7 max-sm:hidden">No candidates</p>
				<ul v-else class="mt-0.5 space-y-px">
					<li v-for="st in s.rows" :key="st.status" :class="st.count ? '' : 'max-sm:hidden'">
						<RouterLink
							:to="routeFor([st.status])"
							:aria-label="`${st.status}: ${st.count} candidates${st.attention ? ', counted in To verify' : ''}. Show them`"
							class="flex items-center justify-between gap-2 rounded-md px-2 py-0.5 text-[0.8125rem] transition hover:bg-surface-gray-1 hover:text-clat-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-clat-accent/50"
							:class="st.count ? 'text-ink-gray-8' : 'text-ink-gray-6'"
						>
							<span class="flex min-w-0 items-center gap-1">
								<span class="truncate" :title="st.status">{{ st.status }}</span>
								<span v-if="st.attention && st.count" class="lucide-circle-alert size-3.5 shrink-0 text-ink-amber-6" title="Counted in To verify" aria-hidden="true" />
							</span>
							<span v-if="st.count" class="font-semibold tabular-nums">{{ st.count }}</span>
								<template v-else><span aria-hidden="true">–</span><span class="sr-only">0</span></template>
						</RouterLink>
					</li>
				</ul>
			</li>
		</ol>
		<p v-if="attention.some((st) => byStatus[st])" class="mt-3 flex items-center gap-1.5 border-t border-outline-gray-1 pt-3 text-xs text-ink-gray-7">
			<span class="lucide-circle-alert size-3.5 shrink-0 text-ink-amber-6" aria-hidden="true" />Counted in To verify: {{ attention.join(" and ") }}
		</p>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import SectionCard from "../common/SectionCard.vue";
import { THEME_FILL } from "../../config/statuses";

const props = defineProps({
	stages: { type: Array, required: true }, // [{ label, theme, hint, statuses, count }] in workflow order, Closed last
	byStatus: { type: Object, required: true }, // { status: count }
	total: { type: Number, default: 0 },
	routeFor: { type: Function, required: true }, // (statuses) => candidates route
	attention: { type: Array, default: () => [] }, // statuses the To verify card counts
});
const pct = (n) => (props.total ? `${Math.round((n / props.total) * 100)}%` : "0%");
const rows = computed(() =>
	props.stages.map((s) => ({ ...s, rows: s.statuses.map((status) => ({ status, count: props.byStatus[status] || 0, attention: props.attention.includes(status) })) })),
);
</script>
