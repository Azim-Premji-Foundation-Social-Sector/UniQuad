<template>
	<div class="fp-scroll-x max-h-[70vh] overflow-y-auto" data-grid-root>
		<table class="w-full min-w-max border-separate border-spacing-0 text-sm">
			<thead class="sticky top-0 z-[2] bg-surface-gray-1 text-left text-xs font-semibold uppercase tracking-[0.04em] text-ink-gray-6">
				<tr>
					<th class="border-b border-fp-border px-3 py-2.5">#</th>
					<th class="min-w-[220px] border-b border-fp-border px-3 py-2.5">Student</th>
					<th class="min-w-[110px] border-b border-fp-border px-2 py-2.5 text-right normal-case">
						<span class="block text-xs font-semibold text-ink-gray-8">1st Submission</span>
						<span v-if="info.max_marks" class="block text-2xs font-normal text-ink-gray-5">out of {{ fmtMark(info.max_marks) }}</span>
					</th>
					<th v-if="info.has_second" class="min-w-[110px] border-b border-fp-border px-2 py-2.5 text-right normal-case">
						<span class="block text-xs font-semibold text-ink-gray-8">2nd Submission</span>
						<span v-if="info.max_marks" class="block text-2xs font-normal text-ink-gray-5">out of {{ fmtMark(info.max_marks) }}</span>
					</th>
					<th class="min-w-[200px] border-b border-fp-border px-3 py-2.5">Remarks</th>
					<th class="border-b border-fp-border px-3 py-2.5">Last Entered</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="(s, r) in rows" :key="s.student" :class="s.row_editable ? '' : 'bg-surface-gray-1/60'">
					<td class="border-b border-fp-border px-3 py-2 tabular-nums text-ink-gray-5">{{ r + 1 }}</td>
					<td class="border-b border-fp-border px-3 py-2">
						<div class="flex items-center gap-2">
							<StudentCell :s="s" />
							<StatusBadge v-if="s.status !== 'Draft'" :status="s.status" :tone="s.status === 'Locked' ? 'info' : 'success'" :icon="false" />
						</div>
						<p v-if="a.rowErrors[s.student]" class="mt-1 text-xs text-fp-danger">{{ a.rowErrors[s.student] }}</p>
					</td>
					<td class="border-b border-fp-border px-2 py-1.5"><AssessmentField :a="a" :s="s" field="first" :editable="s.row_editable" :max="info.max_marks" grid="am" :row="r" /></td>
					<td v-if="info.has_second" class="border-b border-fp-border px-2 py-1.5">
						<AssessmentField :a="a" :s="s" field="second" :editable="s.row_editable" :max="info.max_marks" grid="am" :row="r" />
					</td>
					<td class="border-b border-fp-border px-2 py-1.5"><AssessmentField :a="a" :s="s" field="remarks" :editable="s.row_editable" grid="am" :row="r" /></td>
					<td class="border-b border-fp-border px-3 py-2 text-xs text-ink-gray-5">
						<template v-if="s.entered_on">{{ s.entered_on }}<span class="block truncate">{{ s.entered_by }}</span></template>
						<template v-else>—</template>
					</td>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import StudentCell from "./StudentCell.vue";
import AssessmentField from "./AssessmentField.vue";
import { fmtMark } from "../../composables/useGradeCells";

defineProps({
	a: { type: Object, required: true },
	rows: { type: Array, required: true },
	info: { type: Object, required: true },
});
</script>
