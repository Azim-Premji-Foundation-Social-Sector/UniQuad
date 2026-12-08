<template>
	<!-- The student's hostel complaints (last 20): type, description, reference, date, severity,
	     status and the office's resolution -->
	<SectionCard title="My Complaints" icon="lucide-triangle-alert" flush>
		<template v-if="open" #actions><StatusBadge status="Open" :label="`${open} open`" :icon="false" /></template>
		<ul class="divide-y divide-sp-border">
			<li v-for="c in complaints" :key="c.name" class="space-y-2 px-4 py-3.5">
				<div class="flex flex-wrap items-start justify-between gap-2">
					<div class="min-w-0 flex-1">
						<div class="text-sm-semibold text-ink-gray-9">{{ c.type }}</div>
						<p v-if="c.description" class="mt-0.5 whitespace-pre-line break-words text-p-sm text-ink-gray-7">{{ short(c.description) }}</p>
						<div class="mt-1 text-xs text-ink-gray-5">{{ c.name }} · {{ formatDate(c.date) }}</div>
					</div>
					<div class="flex shrink-0 flex-wrap gap-1.5">
						<StatusBadge v-if="c.severity" :status="c.severity" :tone="['High', 'Critical'].includes(c.severity) ? 'danger' : 'neutral'" :icon="false" />
						<StatusBadge :status="c.status" />
					</div>
				</div>
				<div v-if="c.resolution" class="sp-radius-sm flex items-start gap-2 bg-sp-success-soft px-3 py-2 text-p-sm text-ink-gray-8">
					<span class="lucide-circle-check mt-0.5 size-4 shrink-0 text-sp-success" aria-hidden="true" />
					<span class="whitespace-pre-line break-words">{{ c.resolution }}</span>
				</div>
			</li>
		</ul>
	</SectionCard>
</template>

<script setup>
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { formatDate } from "../../utils/format";

defineProps({
	complaints: { type: Array, required: true }, // get_hostel().complaints
	open: { type: Number, default: 0 },
});

const short = (text) => (text.length > 160 ? text.slice(0, 160) + "…" : text);
</script>
