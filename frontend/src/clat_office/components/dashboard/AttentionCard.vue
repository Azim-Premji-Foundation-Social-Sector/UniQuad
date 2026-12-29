<template>
	<!-- What to do next: the statuses where the office acts, then the ones waiting on candidates
	     (to chase). Each line opens the Candidates list with that status. -->
	<DashPanel title="Needs attention" :description="anything ? `${totals[0]} waiting on the office, ${totals[1]} on candidates` : 'Work waiting now, by who acts next'">
		<div v-if="!anything" class="flex flex-1 items-center justify-center gap-3 border-t border-outline-gray-1 px-4 py-8 sm:px-6">
			<span class="flex size-10 items-center justify-center rounded-full bg-surface-green-2 text-ink-green-8"><span class="lucide-check size-5" aria-hidden="true" /></span>
			<span><span class="block text-sm font-medium text-ink-gray-9">Nothing is waiting</span><span class="block text-[0.8125rem] text-ink-gray-7">No candidate needs the office or is due to act.</span></span>
		</div>
		<div v-else class="flex-1 border-t border-outline-gray-1">
			<div v-for="g in groups" :key="g.title" class="pb-2 pt-4 [&+&]:border-t [&+&]:border-outline-gray-1">
				<h3 class="px-4 pb-2 text-xs font-semibold text-ink-gray-7 sm:px-6">{{ g.title }}</h3>
				<ul>
					<li v-for="it in g.items" :key="it.status">
						<!-- a line with candidates opens them; an empty line is plain text -->
						<component
							:is="it.count ? RouterLink : 'div'"
							v-bind="it.count ? { to: routeFor([it.status]), 'aria-label': `${it.label}: ${it.count}. ${it.note}. Show them` } : {}"
							class="group flex items-center gap-3.5 px-4 py-2.5 sm:px-6"
							:class="it.count ? 'transition hover:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-clat-accent/50' : ''"
						>
							<span class="flex size-8 shrink-0 items-center justify-center rounded-lg" :class="it.count ? g.iconClass : 'bg-surface-gray-1 text-ink-gray-5'">
								<span :class="[it.icon, 'size-4']" aria-hidden="true" />
							</span>
							<span class="min-w-0 flex-1">
								<span class="block truncate text-sm font-medium" :class="it.count ? 'text-ink-gray-9' : 'text-ink-gray-7'">{{ it.label }}</span>
								<span class="block truncate text-xs text-ink-gray-7">{{ it.note }}</span>
							</span>
							<span v-if="it.count" class="min-w-7 rounded-md px-1.5 py-0.5 text-center text-sm font-semibold tabular-nums" :class="g.countClass">{{ it.count }}</span>
							<span v-else class="min-w-7 text-center text-sm tabular-nums text-ink-gray-6">0</span>
							<span class="lucide-chevron-right size-4 shrink-0" :class="it.count ? 'text-ink-gray-5 group-hover:text-clat-accent' : 'invisible'" aria-hidden="true" />
						</component>
					</li>
				</ul>
			</div>
		</div>
		<div v-if="anything" class="flex justify-end border-t border-outline-gray-1 px-4 py-3 text-[0.8125rem] sm:px-6">
			<RouterLink :to="routeFor([])" class="inline-flex items-center gap-1 rounded font-medium text-ink-gray-8 hover:text-clat-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-clat-accent/50">All candidates<span class="lucide-arrow-right size-3.5" aria-hidden="true" /></RouterLink>
		</div>
	</DashPanel>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import DashPanel from "./DashPanel.vue";
import { OFFICE_TODO } from "../../config/statuses";

const props = defineProps({
	byStatus: { type: Object, required: true }, // { status: count }
	routeFor: { type: Function, required: true }, // (statuses) => candidates route
});

// the workflow steps (spec/admission/clat_admission.md): who moves each status on
const GROUPS = [
	{
		title: "For the office",
		iconClass: "bg-surface-gray-2 text-ink-gray-7",
		countClass: "bg-surface-amber-2 text-ink-amber-9",
		items: [
			{ status: OFFICE_TODO[0], label: "Forms submitted", note: "Assign an interview slot", icon: "lucide-calendar-plus" },
			{ status: OFFICE_TODO[1], label: "Interviews scheduled", note: "Record the verification", icon: "lucide-file-search" },
			{ status: OFFICE_TODO[2], label: "Corrections to review", note: "Second check by a reviewer", icon: "lucide-file-check" },
			{ status: OFFICE_TODO[3], label: "Fee paid", note: "Mark reported on Reporting Day", icon: "lucide-calendar-check" },
		],
	},
	{
		title: "Waiting on candidates",
		iconClass: "bg-surface-gray-2 text-ink-gray-7",
		countClass: "bg-surface-gray-2 text-ink-gray-9",
		items: [
			{ status: "Form Sent", label: "Form not submitted", note: "Send a form reminder", icon: "lucide-send" },
			{ status: "Returned for Correction", label: "Returned for correction", note: "Candidate re-uploads documents", icon: "lucide-undo-2" },
			{ status: "Fee Pending", label: "University fee not paid", note: "Fee link sent", icon: "lucide-indian-rupee" },
		],
	},
];
const anything = computed(() => GROUPS.some((g) => g.items.some((it) => props.byStatus[it.status])));
const totals = computed(() => groups.value.map((g) => g.items.reduce((t, it) => t + it.count, 0)));
const groups = computed(() => GROUPS.map((g) => ({ ...g, items: g.items.map((it) => ({ ...it, count: props.byStatus[it.status] || 0 })) })));
</script>
