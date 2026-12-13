<template>
	<!-- Outstanding (same figure as the Fees page) and the latest invoices
	     (Student Portal Settings > Fee Summary Panel) -->
	<SectionCard title="Fee Summary" icon="lucide-wallet">
		<template v-if="feesOn" #actions>
			<Button variant="ghost" size="sm" icon-right="lucide-chevron-right" :label="hasDues ? 'Pay now' : 'Fees'" :route="{ name: 'fees' }" />
		</template>
		<div class="space-y-3">
			<div class="flex items-center gap-3 rounded-5 px-3 py-2.5" :class="hasDues ? 'bg-sp-danger-soft' : 'bg-sp-success-soft'">
				<span :class="[hasDues ? 'lucide-circle-alert text-sp-danger' : 'lucide-circle-check text-sp-success', 'size-5 shrink-0']" aria-hidden="true" />
				<p class="text-sm text-ink-gray-8">
					<template v-if="hasDues"><strong class="text-sp-danger">{{ inr(outstanding) }}</strong> outstanding<template v-if="count"> across {{ count }} charge{{ count === 1 ? "" : "s" }}</template>.</template>
					<template v-else>All fees cleared.</template>
				</p>
			</div>
			<ul v-if="invoices.length" class="divide-y divide-[var(--sp-border)]">
				<li v-for="i in invoices" :key="i.name" class="flex items-center justify-between gap-3 py-2 text-sm">
					<div class="min-w-0">
						<p class="truncate text-ink-gray-9">{{ i.academic_term || i.name }}</p>
						<p class="text-xs text-ink-gray-5">{{ inr(i.amount) }}<template v-if="i.due_date"> · due {{ formatDate(i.due_date) }}</template></p>
					</div>
					<StatusBadge :status="i.status" />
				</li>
			</ul>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { formatDate } from "../../utils/format";
import { inr } from "../../utils/home";

const props = defineProps({
	outstanding: { type: Number, default: 0 },
	count: { type: Number, default: 0 },
	// [{ name, academic_term, amount, outstanding, status, due_date }]
	invoices: { type: Array, default: () => [] },
	feesOn: { type: Boolean, default: false },
});
const hasDues = computed(() => props.outstanding > 0);
</script>
