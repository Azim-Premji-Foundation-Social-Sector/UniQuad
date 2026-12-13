<template>
	<!-- Open opportunities (status Open, soonest deadline first): type, company, location, pay,
	     deadline, eligibility; Apply / Applied / Closed / Opens on … -->
	<SectionCard title="Open Opportunities" icon="lucide-briefcase" flush>
		<template #actions><span class="rounded-full bg-sp-accent-soft px-2.5 py-0.5 text-sm-semibold text-sp-accent" :aria-label="`${openCount} open`">{{ openCount }}</span></template>
		<EmptyState v-if="!rows.length" compact icon="lucide-briefcase" title="No open opportunities" description="Check back later for new placements and internships." />
		<ul v-else class="divide-y divide-sp-border">
			<li v-for="o in rows" :key="o.name" class="flex flex-wrap items-start gap-3 px-4 py-3.5" :class="o.is_closed ? 'opacity-60' : ''">
				<div class="min-w-0 flex-1 basis-60">
					<div class="mb-1.5 flex flex-wrap items-center gap-1.5">
						<StatusBadge :status="o.type" :tone="o.type === 'Internship' ? 'warning' : 'success'" :icon="false" />
						<StatusBadge v-if="o.is_closed" status="Deadline Passed" tone="danger" :icon="false" />
						<StatusBadge v-else-if="o.already_applied" status="Applied" tone="neutral" :icon="false" />
					</div>
					<div class="break-words text-sm-semibold text-ink-gray-9">{{ o.company_name }}</div>
					<div class="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-ink-gray-6">
						<span v-if="o.location" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ o.location }}</span>
						<span v-if="o.compensation" class="inline-flex items-center gap-1"><span class="lucide-indian-rupee size-3.5" aria-hidden="true" />{{ o.compensation }}</span>
						<span class="inline-flex items-center gap-1"><span class="lucide-clock size-3.5" aria-hidden="true" />Deadline: {{ formatDate(o.deadline) }}</span>
					</div>
					<p v-if="o.eligibility" class="mt-1.5 whitespace-pre-line break-words text-xs text-ink-gray-5">{{ short(o.eligibility) }}</p>
				</div>
				<div class="shrink-0 pt-0.5">
					<Button v-if="o.already_applied" icon-left="lucide-check" label="Applied" disabled />
					<Button v-else-if="o.is_closed" label="Closed" disabled />
					<Button v-else-if="o.not_open_yet" :label="`Opens ${formatDate(o.opens)}`" disabled />
					<Button
						v-else
						variant="solid"
						class="sp-btn-brand"
						icon-left="lucide-send"
						label="Apply"
						:loading="applying === o.name"
						:disabled="!!applying"
						@click="$emit('apply', o)"
					/>
				</div>
			</li>
		</ul>
	</SectionCard>
</template>

<script setup>
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import { formatDate } from "../../utils/format";

defineProps({
	rows: { type: Array, required: true }, // get_placement().opportunities
	openCount: { type: Number, default: 0 },
	applying: { type: String, default: "" }, // opportunity being applied for
});
defineEmits(["apply"]);

const short = (text) => (text.length > 150 ? text.slice(0, 150) + "…" : text);
</script>
