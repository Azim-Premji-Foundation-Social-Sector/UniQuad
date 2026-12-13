<template>
	<!-- The student's appeals with progress and outcome; filter All / In progress / Closed -->
	<div>
		<TabButtons v-if="appeals.length > 1" v-model="filter" class="mb-3" :options="FILTERS" />
		<EmptyState v-if="!appeals.length" compact icon="lucide-message-square-text" title="No appeals yet" description="Appeals you raise will appear here with their progress and outcome." />
		<EmptyState v-else-if="!shown.length" compact icon="lucide-filter" title="No appeals in this view." />
		<ul v-else class="space-y-3">
			<li v-for="a in shown" :key="a.name" class="rounded-5 border border-sp-border p-3.5">
				<div class="flex items-start justify-between gap-2">
					<div class="min-w-0">
						<div class="font-semibold text-ink-gray-9">{{ a.course_name }}</div>
						<div class="text-xs text-ink-gray-6">
							{{ [a.course_code, a.exam_name, a.appeal_type].filter(Boolean).join(" · ") }}
							<template v-if="a.current_grade"> · Grade {{ a.current_grade }}<template v-if="a.status === 'Resolved' && a.revised_grade && a.revised_grade !== a.current_grade"> → {{ a.revised_grade }}</template></template>
						</div>
					</div>
					<StatusBadge :status="a.status" />
				</div>

				<ol class="my-3 flex items-center gap-1 text-xs" :aria-label="`Progress: ${a.status}`">
					<li v-for="(s, i) in steps(a)" :key="i" class="flex flex-1 items-center gap-1" :class="s.done ? (s.bad ? 'text-sp-danger' : 'text-sp-success') : 'text-ink-gray-5'">
						<span class="size-2.5 shrink-0 rounded-full" :class="s.done ? (s.bad ? 'bg-sp-danger' : 'bg-sp-success') : 'bg-surface-gray-4'" aria-hidden="true" />
						<span class="font-semibold">{{ s.label }}</span>
						<span v-if="i < 2" class="h-px flex-1" :class="steps(a)[i + 1].done ? 'bg-sp-success' : 'bg-surface-gray-4'" aria-hidden="true" />
					</li>
				</ol>

				<div class="text-xs text-ink-gray-5">
					{{ a.name }}<template v-if="a.submitted_on"> · Submitted {{ formatDate(a.submitted_on) }}</template><template v-if="a.resolved_on"> · Closed {{ formatDate(a.resolved_on) }}</template>
				</div>
				<p v-if="a.reason" class="mt-2 line-clamp-3 whitespace-pre-line text-sm text-ink-gray-7">{{ a.reason }}</p>
				<p v-if="a.resolution" class="mt-2 flex items-start gap-2 rounded-4 px-3 py-2 text-sm" :class="a.status === 'Rejected' ? 'bg-sp-danger-soft text-sp-danger' : 'bg-sp-success-soft text-sp-success'">
					<span :class="[a.status === 'Rejected' ? 'lucide-circle-x' : 'lucide-circle-check', 'mt-0.5 size-4 shrink-0']" aria-hidden="true" />
					<span class="whitespace-pre-line">{{ a.resolution }}</span>
				</p>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { TabButtons } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import { formatDate } from "../../utils/format";

const props = defineProps({
	// [{ name, course_name, course_code, exam_name, appeal_type, status, current_grade, revised_grade,
	//    reason, resolution, submitted_on, resolved_on, is_active }]
	appeals: { type: Array, default: () => [] },
});

const FILTERS = [
	{ label: "All", value: "" },
	{ label: "In progress", value: "active" },
	{ label: "Closed", value: "closed" },
];
const filter = ref("");
const shown = computed(() => props.appeals.filter((a) => !filter.value || (filter.value === "active") === a.is_active));

function steps(a) {
	const s = a.status;
	return [
		{ label: "Submitted", done: true },
		{ label: "Review", done: s !== "Submitted" },
		{ label: s === "Rejected" ? "Rejected" : "Resolved", done: s === "Resolved" || s === "Rejected", bad: s === "Rejected" },
	];
}
</script>
