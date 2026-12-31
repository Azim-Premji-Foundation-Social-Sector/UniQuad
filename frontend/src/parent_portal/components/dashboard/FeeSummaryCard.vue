<template>
	<!-- Parent Portal Settings > Dashboard Features > Fee Summary Card -->
	<SectionCard title="Fees & payments" icon="lucide-wallet">
		<template v-if="link" #actions>
			<RouterLink :to="link" class="inline-flex items-center gap-1 whitespace-nowrap text-sm-semibold text-pp-accent hover:underline">
				View payments <span class="lucide-arrow-right size-4" aria-hidden="true" />
			</RouterLink>
		</template>
		<LoadError v-if="failed" compact what="fee information" @retry="$emit('retry')" />
		<template v-else-if="fee">
			<div class="mb-3 flex flex-wrap items-center justify-between gap-2">
				<span class="text-sm text-ink-gray-6">Payment status</span>
				<StatusBadge :status="fee.status" size="md" />
			</div>
			<div class="grid gap-2 sm:grid-cols-3 sm:gap-2.5">
				<div v-for="m in metrics" :key="m.label" class="flex min-w-0 items-center justify-between gap-3 rounded-5 bg-surface-gray-1 px-3 py-2.5 sm:block">
					<div class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ m.label }}</div>
					<div class="truncate text-lg-bold sm:mt-0.5 sm:text-xl-bold" :class="m.cls" :title="m.value">{{ m.value }}</div>
				</div>
			</div>
		</template>
		<EmptyState v-else compact icon="lucide-receipt" title="No payment information available" description="Fee details will appear once invoices are raised." />
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import StatusBadge from "../common/StatusBadge.vue";

const props = defineProps({
	// { status, fmt_total, fmt_paid, fmt_outstanding, outstanding }
	fee: { type: Object, default: null },
	failed: { type: Boolean, default: false },
	link: { type: Object, default: null },
});
defineEmits(["retry"]);

const metrics = computed(() => [
	{ label: "Total", value: props.fee.fmt_total, cls: "text-ink-gray-9" },
	{ label: "Paid", value: props.fee.fmt_paid, cls: "text-pp-success" },
	{ label: "Outstanding", value: props.fee.fmt_outstanding, cls: props.fee.outstanding > 0 ? "text-pp-danger" : "text-ink-gray-9" },
]);
</script>
