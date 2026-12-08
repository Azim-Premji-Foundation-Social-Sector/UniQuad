<template>
	<!-- Course grades as cards (grid) or rows (list); phones always get cards -->
	<div v-if="view === 'grid' || isPhone" class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
		<article v-for="row in rows" :key="row.key" class="sp-card flex flex-col p-4" :class="row.c.is_fail ? 'border-l-4 border-l-[var(--sp-danger)]' : ''">
			<div class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ row.c.course_code }}</div>
			<h3 class="mt-0.5 line-clamp-2 text-base-semibold text-ink-gray-9" :title="row.c.course_name">{{ row.c.course_name }}</h3>
			<div class="mt-2 flex flex-wrap items-center gap-1.5">
				<StatusBadge :status="row.status" />
				<span v-if="row.c.mfa === 'Yes'" class="rounded-full bg-sp-warning-soft px-2 py-0.5 text-xs font-semibold text-sp-warning">Mfa</span>
				<span class="max-w-full truncate rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-6" :title="row.r.exam_name">{{ row.r.exam_name }}</span>
				<span v-if="row.r.term && row.r.term !== row.r.exam_name" class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-6">{{ row.r.term }}</span>
			</div>
			<div class="mt-3 grid grid-cols-2 gap-2">
				<div class="rounded-5 bg-surface-gray-1 px-3 py-2">
					<div class="text-2xs uppercase tracking-[0.04em] text-ink-gray-5">Grade</div>
					<GradeChip class="mt-1" :grade="gradeText(row.c)" :is-fail="row.c.is_fail" :marker="marker(row.c)" empty-text="—" size="lg" />
				</div>
				<div class="rounded-5 bg-surface-gray-1 px-3 py-2">
					<div class="text-2xs uppercase tracking-[0.04em] text-ink-gray-5">Total marks</div>
					<div class="mt-1 text-xl-bold text-ink-gray-9">{{ totalText(row.c) }}</div>
				</div>
			</div>
			<ul class="mt-2.5 space-y-1 text-xs text-ink-gray-6">
				<li class="flex items-center gap-1.5"><span class="lucide-user-check size-3.5" aria-hidden="true" />{{ row.c.enrollment_status || "Enrollment —" }}</li>
				<li v-if="row.c.re_exam_grade" class="flex items-center gap-1.5"><span class="lucide-rotate-ccw size-3.5" aria-hidden="true" />Re-exam: <strong class="text-ink-gray-8">{{ row.c.re_exam_grade }}</strong></li>
				<li v-if="row.c.improvement_grade" class="flex items-center gap-1.5"><span class="lucide-trending-up size-3.5" aria-hidden="true" />Improvement: <strong class="text-ink-gray-8">{{ row.c.improvement_grade }}</strong></li>
				<li v-if="improvementEnabled && row.c.improvement_setting_exists && !row.c.improvement_cgpa_ok" class="flex items-center gap-1.5">
					<span class="lucide-ban size-3.5" aria-hidden="true" />Improvement: Not eligible (CGPA)
				</li>
				<li v-if="row.c.remark" class="line-clamp-2" :title="row.c.remark">{{ row.c.remark }}</li>
			</ul>
			<div class="mt-auto flex flex-wrap gap-2 pt-3">
				<Button class="flex-1" icon-left="lucide-table" label="View marks" @click="$emit('marks', row)" />
				<ImproveButton v-if="row.c.improvement_available" class="flex-1" :course="row.c" @click="$emit('improve', row)" />
			</div>
		</article>
	</div>

	<div v-else class="sp-card overflow-x-auto">
		<table class="w-full min-w-[760px] text-sm">
			<caption class="sr-only">Course grades</caption>
			<thead>
				<tr class="bg-surface-gray-1 text-left text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-6">
					<th scope="col" class="px-5 py-2.5">Course</th>
					<th scope="col" class="px-3 py-2.5">Exam</th>
					<th scope="col" class="px-3 py-2.5 text-center">Grade</th>
					<th scope="col" class="px-3 py-2.5 text-right">Total</th>
					<th scope="col" class="px-3 py-2.5 text-center">Status</th>
					<th scope="col" class="px-5 py-2.5 text-right"><span class="sr-only">Actions</span></th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="row in rows" :key="row.key" class="border-t border-sp-border">
					<td class="px-5 py-3">
						<div class="font-semibold text-ink-gray-9">{{ row.c.course_name }}</div>
						<div class="text-xs text-ink-gray-5">{{ row.c.course_code }}</div>
					</td>
					<td class="px-3 py-3 text-ink-gray-7">
						{{ row.r.exam_name }}<div v-if="row.r.term && row.r.term !== row.r.exam_name" class="text-xs text-ink-gray-5">{{ row.r.term }}</div>
					</td>
					<td class="px-3 py-3 text-center"><GradeChip :grade="gradeText(row.c)" :is-fail="row.c.is_fail" :marker="marker(row.c)" empty-text="—" /></td>
					<td class="px-3 py-3 text-right tabular-nums text-ink-gray-8">{{ totalText(row.c) }}</td>
					<td class="px-3 py-3 text-center"><StatusBadge :status="row.status" /></td>
					<td class="px-5 py-3">
						<div class="flex justify-end gap-2">
							<Button icon-left="lucide-table" label="View marks" @click="$emit('marks', row)" />
							<ImproveButton v-if="row.c.improvement_available" :course="row.c" @click="$emit('improve', row)" />
						</div>
					</td>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { h, onBeforeUnmount, ref } from "vue";
import { Button } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import GradeChip from "../common/GradeChip.vue";
import { IMPROVE_BUTTON, gradeText, marker, totalText } from "../../utils/exams";

defineProps({
	// [{ key, r (assessment), c (course), status }]
	rows: { type: Array, default: () => [] },
	// grid | list
	view: { type: String, default: "grid" },
	// Student Portal Settings > Enable Improvement Exam Registration
	improvementEnabled: { type: Boolean, default: true },
});
defineEmits(["marks", "improve"]);

const phoneQuery = window.matchMedia("(max-width: 767px)");
const isPhone = ref(phoneQuery.matches);
const onChange = (e) => (isPhone.value = e.matches);
phoneQuery.addEventListener("change", onChange);
onBeforeUnmount(() => phoneQuery.removeEventListener("change", onChange));

// The improvement exam action, in its registration state ("Seats full" can't be pressed)
const ImproveButton = (p, { attrs }) => {
	const state = p.course.improvement_state;
	const b = IMPROVE_BUTTON[state] || IMPROVE_BUTTON.open;
	return h(Button, {
		...attrs,
		iconLeft: b.icon,
		label: b.label,
		disabled: state === "full",
		title: state === "full" ? "Registration limit reached" : undefined,
		variant: state === "open" || state === "retry" ? "solid" : "subtle",
		class: [attrs.class, state === "open" || state === "retry" ? "sp-btn-brand" : ""],
	});
};
ImproveButton.props = ["course"];
</script>
