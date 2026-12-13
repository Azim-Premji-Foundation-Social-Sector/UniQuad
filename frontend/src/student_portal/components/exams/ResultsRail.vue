<template>
	<!-- One card per published assessment; picking one filters the course grades below -->
	<div class="flex snap-x gap-3 overflow-x-auto overscroll-x-contain pb-2" role="group" aria-label="Filter by assessment">
		<button
			v-for="r in results"
			:key="r.exam_plan"
			type="button"
			class="sp-card flex w-[260px] shrink-0 snap-start flex-col text-left transition-shadow sm:w-[290px]"
			:class="modelValue === r.exam_plan ? 'ring-2 ring-[var(--sp-accent)]' : ''"
			:aria-pressed="modelValue === r.exam_plan"
			@click="$emit('update:modelValue', modelValue === r.exam_plan ? '' : r.exam_plan)"
		>
			<div class="px-4 pb-3 pt-3.5">
				<div class="text-2xs font-bold uppercase tracking-[0.06em] text-ink-gray-5">{{ r.term || "Assessment" }}</div>
				<div class="mt-0.5 line-clamp-2 text-base-semibold text-ink-gray-9">{{ r.exam_name }}</div>
				<div class="mt-2 flex flex-wrap items-center gap-1.5">
					<span class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-6">
						<span class="lucide-calendar size-3" aria-hidden="true" />Published {{ formatDate(r.published_on) }}
					</span>
					<StatusBadge :status="r.has_any_fail ? 'Fail' : r.pending_count ? 'Pending' : 'Pass'" :label="r.has_any_fail ? 'Has fail' : r.pending_count ? 'Pending' : 'All clear'" />
				</div>
			</div>
			<div class="grid grid-cols-3 border-t border-sp-border">
				<div v-for="s in stats(r)" :key="s.label" class="border-r border-sp-border px-2 py-2.5 text-center last:border-r-0">
					<div class="text-lg-bold text-ink-gray-9">{{ s.value }}</div>
					<div class="text-2xs uppercase tracking-[0.04em] text-ink-gray-5">{{ s.label }}</div>
				</div>
			</div>
			<div
				v-if="!r.has_any_fail"
				class="mt-auto flex items-center gap-1.5 border-t border-sp-border px-4 py-2 text-xs font-semibold"
				:class="r.pending_count ? 'text-ink-gray-6' : 'text-sp-success'"
			>
				<span class="lucide-circle-check size-3.5" aria-hidden="true" />{{ r.pass_count }} passed<template v-if="r.pending_count"> · {{ r.pending_count }} pending</template>
			</div>
		</button>
	</div>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import { formatDate } from "../../utils/format";

defineProps({
	// published assessments (get_results → results)
	results: { type: Array, default: () => [] },
	// selected exam_plan ("" = all)
	modelValue: { type: String, default: "" },
});
defineEmits(["update:modelValue"]);

// SGPA (only when the plan's Publish Result Setting shows it), Term %, Cumulative % (else course count)
function stats(r) {
	return [
		{ label: "SGPA", value: r.show_sgpa && r.term_gpa != null ? r.term_gpa : "—" },
		{ label: "Term %", value: r.term_percentage != null ? `${r.term_percentage}%` : "—" },
		r.cumulative_percentage != null ? { label: "Cumul. %", value: `${r.cumulative_percentage}%` } : { label: "Courses", value: r.courses.length },
	];
}
</script>
