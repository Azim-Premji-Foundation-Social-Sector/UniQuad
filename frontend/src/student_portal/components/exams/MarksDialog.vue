<template>
	<!-- Detailed marks for one course (the marks that count: moderated > revalued > entered; "—" when none):
	     assessment components, grade, status, re-exam, improvement
	     exam and updated final grade -->
	<Dialog :open="!!row" size="4xl" @update:open="(v) => !v && $emit('close')">
		<template #title>
			<div v-if="row" class="min-w-0">
				<div class="text-xs text-ink-gray-5">{{ c.course_code || c.course }}</div>
				<div class="text-xl-semibold text-ink-gray-9">{{ c.course_name }}</div>
				<div class="mt-1.5 flex flex-wrap items-center gap-1.5">
					<StatusBadge :status="courseStatus(c)" />
					<span class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-6">{{ row.r.term || row.r.exam_name }}</span>
				</div>
			</div>
		</template>

		<div v-if="row">
			<EmptyState v-if="!c.has_comp_marks && !c.display_grade" compact icon="lucide-hourglass" title="No marks available yet" />
			<template v-else>
				<p class="mb-2 flex items-center gap-1.5 text-xs text-ink-gray-5 md:hidden">
					<span class="lucide-arrow-right size-3.5" aria-hidden="true" />Scroll sideways to see all marks
				</p>
				<div class="overflow-x-auto rounded-5 border border-sp-border">
					<table class="w-full min-w-max text-center text-sm">
						<caption class="sr-only">Marks for {{ c.course_name }}</caption>
						<thead class="bg-surface-gray-1 text-xs text-ink-gray-6">
							<tr class="font-bold uppercase tracking-[0.04em]">
								<th v-for="g in c.regular_groups" :key="'g' + g.type_name" scope="colgroup" :colspan="g.components.length" class="border-b border-r border-sp-border px-3 py-2">{{ g.type_name }}</th>
								<th scope="colgroup" :colspan="c.show_total ? 2 : 1" class="border-b border-r border-sp-border px-3 py-2">Grade</th>
								<th scope="colgroup" colspan="2" class="border-b border-r border-sp-border px-3 py-2">Status</th>
								<th v-for="(g, i) in c.reexam_groups" :key="'r' + g.type_name" scope="colgroup" :colspan="g.components.length + (i === c.reexam_groups.length - 1 ? 1 : 0)" class="border-b border-r border-sp-border px-3 py-2">{{ g.type_name }}</th>
								<th v-if="showImprove" scope="colgroup" colspan="2" class="border-b border-r border-sp-border px-3 py-2">Improvement exam</th>
								<th v-if="showUpdated" scope="colgroup" colspan="2" class="border-b border-sp-border px-3 py-2">Updated final grade</th>
							</tr>
							<tr>
								<th v-for="(comp, i) in regular" :key="'rc' + i" scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">
									{{ comp.label }}<span v-if="comp.max_marks" class="block text-2xs font-normal text-ink-gray-5">Max {{ comp.max_marks }}</span>
								</th>
								<th v-if="c.show_total" scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">Total marks</th>
								<th scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">Grade</th>
								<th scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">Enrolment</th>
								<th scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">MFA</th>
								<th v-for="(comp, i) in reexam" :key="'xc' + i" scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">
									{{ comp.label }}<span v-if="comp.max_marks" class="block text-2xs font-normal text-ink-gray-5">Max {{ comp.max_marks }}</span>
								</th>
								<th v-if="c.reexam_groups.length" scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">Re-exam grade</th>
								<template v-if="showImprove">
									<th scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">Improvement marks</th>
									<th scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">Improvement grade</th>
								</template>
								<template v-if="showUpdated">
									<th scope="col" class="border-r border-sp-border px-3 py-2 font-semibold">Updated final marks</th>
									<th scope="col" class="px-3 py-2 font-semibold">Updated grade</th>
								</template>
							</tr>
						</thead>
						<tbody>
							<tr class="border-t border-sp-border text-ink-gray-8">
								<td v-for="(comp, i) in regular" :key="'rv' + i" class="border-r border-sp-border px-3 py-2.5">{{ absent ? "Absent" : comp.marks ?? "—" }}</td>
								<td v-if="c.show_total" class="border-r border-sp-border px-3 py-2.5 font-bold">{{ totalText(c) }}</td>
								<td class="border-r border-sp-border px-3 py-2.5"><GradeChip :grade="gradeText(c)" :is-fail="c.is_fail" :marker="marker(c)" empty-text="—" /></td>
								<td class="border-r border-sp-border px-3 py-2.5 font-semibold" :class="enrolClass">{{ c.enrollment_status || "—" }}</td>
								<td class="border-r border-sp-border px-3 py-2.5">{{ c.mfa || "—" }}</td>
								<td v-for="(comp, i) in reexam" :key="'xv' + i" class="border-r border-sp-border px-3 py-2.5">{{ absent ? "Absent" : comp.marks ?? "—" }}</td>
								<td v-if="c.reexam_groups.length" class="border-r border-sp-border px-3 py-2.5">
									<GradeChip v-if="c.re_exam_grade" :grade="c.re_exam_grade" /><template v-else>—</template>
								</td>
								<template v-if="showImprove">
									<td class="border-r border-sp-border px-3 py-2.5 font-bold text-sp-accent">{{ c.improvement_marks ?? "—" }}</td>
									<td class="border-r border-sp-border px-3 py-2.5">
										<GradeChip v-if="c.improvement_grade" :grade="c.improvement_grade" :marker="c.improvement_applied ? 'I' : ''" /><template v-else>—</template>
									</td>
								</template>
								<template v-if="showUpdated">
									<td class="border-r border-sp-border px-3 py-2.5 font-bold">{{ absent || c.updated_final_marks == null ? "—" : c.updated_final_marks }}</td>
									<td class="px-3 py-2.5">
										<GradeChip v-if="!absent && c.updated_grade" :grade="c.updated_grade" :is-fail="c.is_fail" :marker="marker(c)" /><template v-else>—</template>
									</td>
								</template>
							</tr>
						</tbody>
					</table>
				</div>
			</template>
			<p v-if="c.remark" class="mt-3 flex items-start gap-1.5 rounded-4 bg-surface-gray-1 px-3 py-2 text-sm text-ink-gray-7">
				<span class="lucide-info mt-0.5 size-4 shrink-0" aria-hidden="true" />{{ c.remark }}
			</p>
		</div>
	</Dialog>
</template>

<script setup>
import { computed } from "vue";
import { Dialog } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import GradeChip from "../common/GradeChip.vue";
import { courseStatus, gradeText, marker, totalText } from "../../utils/exams";

const props = defineProps({
	// { r (assessment), c (course) } or null when closed
	row: { type: Object, default: null },
});
defineEmits(["close"]);

const c = computed(() => props.row?.c || {});
const absent = computed(() => c.value.attendance_status === "Absent");
const regular = computed(() => (c.value.regular_groups || []).flatMap((g) => g.components));
const reexam = computed(() => (c.value.reexam_groups || []).flatMap((g) => g.components));
const showImprove = computed(() => !!(c.value.improvement_setting_exists || c.value.improvement_marks != null || c.value.improvement_grade));
const showUpdated = computed(() => c.value.updated_final_marks != null || !!c.value.updated_grade);
const enrolClass = computed(() =>
	c.value.enrollment_status === "Enrolled" ? "text-sp-success" : ["Detained", "Dropped"].includes(c.value.enrollment_status) ? "text-sp-danger" : "",
);
</script>
