<template>
	<!-- Assessment marks on phones: one card per student -->
	<ul class="divide-y divide-[var(--fp-border)]" data-grid-root>
		<li v-for="(s, r) in rows" :key="s.student" class="px-4 py-3" :class="s.row_editable ? '' : 'bg-surface-gray-1/60'">
			<div class="flex items-start justify-between gap-2">
				<StudentCell :s="s" />
				<StatusBadge v-if="s.status !== 'Draft'" :status="s.status" :tone="s.status === 'Locked' ? 'info' : 'success'" :icon="false" />
			</div>
			<div class="mt-3 grid grid-cols-2 gap-3">
				<label class="block min-w-0">
					<span class="mb-1 block text-xs text-ink-gray-6">1st Submission<template v-if="info.max_marks"> / {{ fmtMark(info.max_marks) }}</template></span>
					<AssessmentField :a="a" :s="s" field="first" :editable="s.row_editable" :max="info.max_marks" grid="amc" :row="r" />
				</label>
				<label v-if="info.has_second" class="block min-w-0">
					<span class="mb-1 block text-xs text-ink-gray-6">2nd Submission<template v-if="info.max_marks"> / {{ fmtMark(info.max_marks) }}</template></span>
					<AssessmentField :a="a" :s="s" field="second" :editable="s.row_editable" :max="info.max_marks" grid="amc" :row="r" />
				</label>
			</div>
			<label v-if="s.row_editable || s.remarks" class="mt-2.5 block">
				<span class="mb-1 block text-xs text-ink-gray-6">Remarks</span>
				<AssessmentField :a="a" :s="s" field="remarks" :editable="s.row_editable" />
			</label>
			<p v-if="a.rowErrors[s.student]" class="mt-1.5 text-xs text-fp-danger">{{ a.rowErrors[s.student] }}</p>
			<p v-if="s.entered_on" class="mt-1.5 text-xs text-ink-gray-5">Last entered {{ s.entered_on }} · {{ s.entered_by }}</p>
		</li>
	</ul>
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
