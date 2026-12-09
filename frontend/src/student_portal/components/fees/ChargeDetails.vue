<template>
	<!-- Payments, refunds, scholarships and credits recorded against one fee -->
	<ul class="divide-y divide-sp-border">
		<li v-for="(d, i) in details" :key="i" class="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
			<span class="rounded-full px-2 py-0.5 text-2xs font-bold uppercase tracking-[0.04em]" :class="KIND_CLASS[d.kind] || KIND_CLASS.payment">
				{{ DETAIL_KIND[d.kind] || d.kind }}
			</span>
			<span class="min-w-0 flex-[1_1_180px]">
				<span class="block break-words text-ink-gray-8">{{ d.title }}</span>
				<span v-if="d.sub" class="block break-all text-xs text-ink-gray-5">{{ d.sub }}</span>
			</span>
			<span class="text-xs text-ink-gray-6">{{ d.date_fmt || "—" }}</span>
			<span class="font-semibold tabular-nums text-ink-gray-9">{{ d.amount_fmt }}</span>
			<StatusBadge v-if="d.status" :status="d.status" />
			<FeeDocLink v-if="receiptOf(d)" :kind="receiptOf(d).kind" :doc="receiptOf(d).doc" :aria-label="`Download receipt ${receiptOf(d).doc}`" />
		</li>
	</ul>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import FeeDocLink from "./FeeDocLink.vue";
import { DETAIL_KIND, receiptOf } from "../../utils/fees";

defineProps({
	// [{ kind, date_fmt, title, sub, amount_fmt, status, receipt, re_exam_receipt, receipt_kind, receipt_doc }]
	details: { type: Array, default: () => [] },
});

const KIND_CLASS = {
	payment: "bg-sp-success-soft text-sp-success",
	refund: "bg-sp-info-soft text-sp-info",
	scholarship: "bg-sp-accent-soft text-sp-accent",
	credit: "bg-sp-warning-soft text-sp-warning",
};
</script>
