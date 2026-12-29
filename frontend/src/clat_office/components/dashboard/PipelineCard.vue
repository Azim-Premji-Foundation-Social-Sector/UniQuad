<template>
	<!-- Where the candidates are now: one row per stage that holds candidates (count, share, bar, its
	     statuses); empty stages share one line at the end. Every stage and status opens the Candidates list. -->
	<DashPanel title="Admission pipeline" :description="`Where the ${total} candidates are now, by stage`">
		<ol class="flex-1 divide-y divide-outline-gray-1 border-t border-outline-gray-1">
			<li v-for="s in rows.filter((x) => x.count)" :key="s.label" class="px-4 py-4 sm:px-6">
				<RouterLink
					:to="routeFor(s.statuses)"
					:aria-label="`${s.label}: ${s.count} candidates (${pct(s.count)}). Show them`"
					:title="s.hint"
					class="group -mx-2 flex items-center gap-3 rounded-md px-2 py-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-clat-accent/50"
				>
					<span class="size-2.5 shrink-0 rounded-full" :class="THEME_FILL[s.theme]" aria-hidden="true" />
					<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-8 group-hover:text-clat-accent">{{ s.label }}</span>
					<span class="flex items-baseline gap-1.5 tabular-nums">
						<span class="text-base font-bold text-ink-gray-9">{{ s.count }}</span>
						<span class="w-9 text-right text-[0.8125rem] text-ink-gray-7">{{ pct(s.count) }}</span>
					</span>
				</RouterLink>
				<div class="ml-5 mt-2.5 h-2 overflow-hidden rounded-full bg-surface-gray-2" aria-hidden="true">
					<div class="h-full rounded-full" :class="THEME_FILL[s.theme]" :style="{ width: `${(s.count / (total || 1)) * 100}%` }" />
				</div>
				<!-- the statuses that hold candidates -->
				<ul class="ml-5 mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-[0.8125rem] text-ink-gray-7">
					<li v-for="st in s.rows.filter((x) => x.count)" :key="st.status">
						<RouterLink :to="routeFor([st.status])" :aria-label="`${st.status}: ${st.count} candidates. Show them`" class="rounded hover:text-clat-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-clat-accent/50">
							{{ st.status }} <span class="font-semibold tabular-nums text-ink-gray-9">{{ st.count }}</span>
						</RouterLink>
					</li>
				</ul>
			</li>
			<!-- stages with nobody in them: one quiet line instead of a row each -->
			<li v-if="empty.length" class="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-4 text-[0.8125rem] text-ink-gray-7 sm:px-6">
				<span class="font-medium">Empty stages</span>
				<span v-for="s in empty" :key="s.label" class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full" :class="THEME_FILL[s.theme]" aria-hidden="true" />{{ s.label }} <span class="tabular-nums text-ink-gray-6">0</span></span>
			</li>
		</ol>
	</DashPanel>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import DashPanel from "./DashPanel.vue";
import { THEME_FILL } from "../../config/statuses";

const props = defineProps({
	stages: { type: Array, required: true }, // [{ label, theme, hint, statuses, count }] in workflow order, Closed last
	byStatus: { type: Object, required: true }, // { status: count }
	total: { type: Number, default: 0 },
	routeFor: { type: Function, required: true }, // (statuses) => candidates route
});
const pct = (n) => (props.total ? `${Math.round((n / props.total) * 100)}%` : "0%");
const empty = computed(() => props.stages.filter((s) => !s.count));
const rows = computed(() => props.stages.map((s) => ({ ...s, rows: s.statuses.map((status) => ({ status, count: props.byStatus[status] || 0 })) })));
</script>
