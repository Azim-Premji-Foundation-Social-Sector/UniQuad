<template>
	<!-- Re-Exam & Improvement tab: students with a paid registration, their previous result next to
	     the new marks, and the final result -->
	<div>
		<p class="border-b border-fp-border px-4 py-3 text-p-sm text-ink-gray-6">
			Only students with a <strong class="font-semibold">paid</strong> re-exam or improvement exam registration are listed. Their previous
			result is shown next to the new marks. <strong class="font-semibold">R</strong> one per re-exam written ·
			<strong class="font-semibold">I</strong> the final result was improved.
		</p>
		<div v-if="g.reexamLoading.value" class="space-y-2 p-4"><Skeleton v-for="i in 4" :key="i" class="h-10 w-full rounded-4" /></div>
		<LoadError v-else-if="g.reexamError.value" compact what="the re-exam sheet" :error="g.reexamError.value" @retry="g.loadReexam()" />
		<template v-else-if="d">
			<SaveBar v-if="editable && d.students.length" :count="g.reexamCells.dirty.value.length" :saving="g.saving.reexam" :status="g.status.reexam" @save="$emit('save')" @discard="$emit('discard')" />
			<EmptyState v-if="!d.students.length" compact icon="lucide-rotate-ccw" title="No students have a paid re-exam or improvement exam registration for this assessment." />
			<div v-else class="fp-scroll-x" data-grid-root>
				<table class="w-full min-w-max border-separate border-spacing-0 text-sm">
					<thead class="bg-surface-gray-1 text-left text-xs font-semibold uppercase tracking-[0.04em] text-ink-gray-6">
						<tr>
							<th class="sticky left-0 z-[2] min-w-[200px] border-b border-fp-border bg-surface-gray-1 px-3 py-2.5">Student</th>
							<th class="border-b border-fp-border px-3 py-2.5">Type</th>
							<th class="border-b border-fp-border px-3 py-2.5 text-right">Previous Total</th>
							<th class="border-b border-fp-border px-3 py-2.5">Previous Grade</th>
							<th v-for="c in d.columns" :key="c.key" class="min-w-[100px] border-b border-fp-border px-2 py-2.5 text-right normal-case">
								<span class="block text-xs font-semibold text-ink-gray-8">{{ c.label }}</span>
								<span class="block text-2xs font-normal text-ink-gray-5">Re-exam · Max {{ fmtMark(c.max_marks) }}</span>
							</th>
							<th v-if="d.columns.length" class="border-b border-fp-border px-3 py-2.5">Re-exam Grade</th>
							<th class="min-w-[110px] border-b border-fp-border px-2 py-2.5 text-right normal-case">
								<span class="block text-xs font-semibold text-ink-gray-8">Improvement Marks</span>
								<span v-if="d.max_total" class="block text-2xs font-normal text-ink-gray-5">Max {{ fmtMark(d.max_total) }}</span>
							</th>
							<th class="border-b border-fp-border px-3 py-2.5">Improvement Grade</th>
							<th class="border-b border-fp-border px-3 py-2.5 text-right">Final Marks</th>
							<th class="border-b border-fp-border px-3 py-2.5">Final Grade</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="(s, r) in d.students" :key="s.student">
							<td class="sticky left-0 z-[1] border-b border-fp-border bg-fp-card px-3 py-2"><StudentCell :s="s" /></td>
							<td class="border-b border-fp-border px-3 py-2">
								<div class="flex flex-wrap gap-1">
									<span v-if="s.reexam" class="rounded-full bg-fp-warning-soft px-2 py-0.5 text-xs font-semibold text-fp-warning">Re-Exam</span>
									<span v-if="s.improvement" class="rounded-full bg-fp-info-soft px-2 py-0.5 text-xs font-semibold text-fp-info">Improvement</span>
								</div>
							</td>
							<td class="border-b border-fp-border px-3 py-2 text-right tabular-nums">{{ fmtMark(s.previous_total) || "—" }}</td>
							<td class="border-b border-fp-border px-3 py-2"><GradeCell :g="g" :s="s" :grade="s.previous_grade || ''" arrear="" :improved="false" /></td>
							<td v-for="(c, ci) in d.columns" :key="c.key" class="border-b border-fp-border px-2 py-1.5">
								<MarkCell v-if="s.reexam" :g="g" kind="reexam" :s="s" :c="c" :editable="editable" grid="reexam" :col="`r${ci}`" :row="r" />
								<span v-else class="block text-right text-ink-gray-4">—</span>
							</td>
							<td v-if="d.columns.length" class="border-b border-fp-border px-3 py-2"><GradeCell :g="g" :s="s" :grade="s.re_exam_grade || ''" arrear="" :improved="false" /></td>
							<td class="border-b border-fp-border px-2 py-1.5">
								<MarkCell v-if="s.improvement" :g="g" kind="improvement" :s="s" :editable="editable" :max-override="d.max_total" grid="reexam" col="imp" :row="r" />
								<span v-else class="block text-right text-ink-gray-4">—</span>
							</td>
							<td class="border-b border-fp-border px-3 py-2"><GradeCell :g="g" :s="s" :grade="s.improvement_grade || ''" arrear="" :improved="false" /></td>
							<td class="border-b border-fp-border px-3 py-2 text-right font-semibold tabular-nums">{{ fmtMark(s.updated_final_marks) || "—" }}</td>
							<td class="border-b border-fp-border px-3 py-2"><GradeCell :g="g" :s="s" :grade="s.updated_grade || ''" /></td>
						</tr>
					</tbody>
				</table>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Skeleton } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import SaveBar from "./SaveBar.vue";
import StudentCell from "./StudentCell.vue";
import MarkCell from "./MarkCell.vue";
import GradeCell from "./GradeCell.vue";
import { fmtMark } from "../../composables/useGradeCells";

const props = defineProps({ g: { type: Object, required: true } });
defineEmits(["save", "discard"]);

const d = computed(() => props.g.reexam.value);
const editable = computed(() => !!d.value && !d.value.edit_block);
</script>
