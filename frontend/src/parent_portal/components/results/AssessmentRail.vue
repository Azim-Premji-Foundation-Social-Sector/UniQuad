<template>
	<!-- One card per published assessment; picking one filters the course grades below.
	     Term SGPA / CGPA show when the assessment's Publish Result Setting allows SGPA (the old
	     portal worked them out but never showed them). -->
	<div class="relative">
		<div ref="rail" class="flex snap-x gap-3 overflow-x-auto pb-2" role="group" aria-label="Filter by assessment">
			<button
				v-for="r in results"
				:key="r.exam_plan"
				type="button"
				class="pp-card flex w-[280px] shrink-0 snap-start flex-col text-left transition-shadow hover:shadow-md sm:w-[300px]"
				:class="modelValue === r.exam_plan ? 'ring-2 ring-[var(--pp-accent)]' : ''"
				:aria-pressed="modelValue === r.exam_plan"
				@click="$emit('update:modelValue', modelValue === r.exam_plan ? '' : r.exam_plan)"
			>
				<div class="px-4 pb-3 pt-3.5">
					<div class="text-2xs font-bold uppercase tracking-[0.06em] text-ink-gray-5">{{ r.term || "Assessment" }}</div>
					<div class="mt-0.5 line-clamp-2 text-base-semibold text-ink-gray-9">{{ r.exam_name }}</div>
					<div class="mt-2 flex flex-wrap items-center gap-1.5">
						<span class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-6">
							<span class="lucide-calendar size-3" aria-hidden="true" />{{ formatDate(r.published_on) }}
						</span>
						<StatusBadge :status="r.has_any_fail ? 'Fail' : r.pending_count ? 'Pending' : 'Pass'" :label="r.has_any_fail ? 'Has fail' : r.pending_count ? 'Pending' : 'All clear'" />
					</div>
				</div>
				<div class="grid border-t border-pp-border" :class="stats(r).length > 2 ? 'grid-cols-3' : 'grid-cols-2'">
					<div v-for="s in stats(r)" :key="s.label" class="border-r border-pp-border px-3 py-2.5 text-center last:border-r-0">
						<div class="text-lg-bold text-ink-gray-9">{{ s.value }}</div>
						<div class="text-2xs uppercase tracking-[0.04em] text-ink-gray-5">{{ s.label }}</div>
					</div>
				</div>
				<div class="mt-auto flex items-center gap-1.5 border-t border-pp-border px-4 py-2 text-xs font-semibold" :class="r.has_any_fail ? 'text-pp-danger' : r.pending_count ? 'text-ink-gray-6' : 'text-pp-success'">
					<span :class="[r.has_any_fail ? 'lucide-circle-x' : 'lucide-circle-check', 'size-3.5']" aria-hidden="true" />
					{{ r.pass_count }} passed<template v-if="r.fail_count"> · {{ r.fail_count }} failed</template><template v-if="r.pending_count"> · {{ r.pending_count }} pending</template>
				</div>
			</button>
		</div>
	</div>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import { formatDate, percent } from "../../utils/format";

defineProps({
	// published assessments (slcm.api.parent_portal.get_results → results)
	results: { type: Array, default: () => [] },
	// selected exam_plan ("" = all)
	modelValue: { type: String, default: "" },
});
defineEmits(["update:modelValue"]);

function stats(r) {
	const out = [{ label: "Term %", value: r.term_percentage == null ? "—" : percent(r.term_percentage, 2) }];
	if (r.show_sgpa && r.term_gpa != null) out.push({ label: "SGPA", value: r.term_gpa });
	else out.push({ label: "Courses", value: r.courses.length });
	if (r.show_sgpa && r.cumulative_gpa != null) out.push({ label: "CGPA", value: r.cumulative_gpa });
	return out;
}
</script>
