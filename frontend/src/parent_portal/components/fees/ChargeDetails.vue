<template>
	<!-- Payments, refunds, scholarships and credits recorded against one fee -->
	<ul class="divide-y divide-pp-border">
		<li v-for="(d, i) in details" :key="i" class="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
			<span class="rounded-full px-2 py-0.5 text-2xs font-bold uppercase tracking-[0.04em]" :class="KIND_CLASS[d.kind] || KIND_CLASS.payment">
				{{ DETAIL_KIND[d.kind] || d.kind }}
			</span>
			<span class="min-w-0 flex-[1_1_180px]">
				<span class="block truncate text-ink-gray-8">{{ d.title }}</span>
				<span v-if="d.sub" class="block truncate text-xs text-ink-gray-5" :title="d.sub">{{ d.sub }}</span>
			</span>
			<span class="text-xs text-ink-gray-6">{{ d.date_fmt || "—" }}</span>
			<span class="font-semibold tabular-nums text-ink-gray-9">{{ d.amount_fmt }}</span>
			<StatusBadge v-if="d.status" :status="d.status" />
			<DocLink v-if="receipt(d)" :kind="receipt(d).kind" :doc="receipt(d).doc" :student="student" />
		</li>
	</ul>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import DocLink from "./DocLink.vue";
import { DETAIL_KIND, receiptOf } from "./receipts";

defineProps({
	// [{ kind, date_fmt, title, sub, amount_fmt, status, receipt, re_exam_receipt, receipt_kind, receipt_doc }]
	details: { type: Array, default: () => [] },
	student: { type: String, required: true },
});

const KIND_CLASS = {
	payment: "bg-pp-success-soft text-pp-success",
	refund: "bg-pp-info-soft text-pp-info",
	scholarship: "bg-pp-accent-soft text-pp-accent",
	credit: "bg-pp-warning-soft text-pp-warning",
};
const receipt = (d) => receiptOf(d);
</script>
