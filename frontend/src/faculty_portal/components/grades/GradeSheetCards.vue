<template>
	<!-- Grade sheet on phones: one card per student, every mark as a labelled field -->
	<ul class="divide-y divide-[var(--fp-border)]" data-grid-root>
		<li v-for="(s, r) in rows" :key="s.student" class="px-4 py-3" :class="rowEdit(s) ? '' : 'bg-surface-gray-1/60'">
			<div class="flex items-start gap-3">
				<Checkbox class="mt-1.5" :model-value="selected.has(s.student)" :aria-label="`Select ${s.student_name}`" @update:model-value="$emit('toggle', s.student)" />
				<div class="min-w-0 flex-1"><StudentCell :s="s" /></div>
				<StatusBadge :status="s.status" :tone="STATUS_TONE[s.status]" :icon="false" />
			</div>
			<div class="mt-3 grid grid-cols-2 gap-x-3 gap-y-2.5">
				<template v-for="(c, ci) in columns" :key="c.key">
					<label class="block min-w-0">
						<span class="mb-1 block truncate text-xs text-ink-gray-6">{{ c.label }} <span class="text-ink-gray-4">/ {{ fmtMark(c.max_marks) }}</span></span>
						<MarkCell :g="g" kind="mark" :s="s" :c="c" :editable="rowEdit(s)" grid="cards" :col="`m${ci}`" :row="r" />
					</label>
					<label v-if="c.is_project" class="block min-w-0">
						<span class="mb-1 block truncate text-xs text-ink-gray-6">Deduction · {{ c.label }}</span>
						<MarkCell :g="g" kind="deduction" :s="s" :c="c" :editable="rowEdit(s)" grid="cards" :col="`d${ci}`" :row="r" />
					</label>
				</template>
			</div>
			<div class="mt-3 flex items-center justify-between gap-3 rounded-4 bg-surface-gray-1 px-3 py-2">
				<span class="text-sm text-ink-gray-6">Total <strong class="ml-1 tabular-nums text-ink-gray-9">{{ s.attendance_status === "Absent" ? "—" : fmtMark(s.total) || "—" }}</strong></span>
				<GradeCell :g="g" :s="s" :editable="rowEdit(s)" />
			</div>
			<label v-if="info.remarks_enabled && (rowEdit(s) || s.remark)" class="mt-2.5 block">
				<span class="mb-1 block text-xs text-ink-gray-6">Remarks</span>
				<MarkCell :g="g" kind="remark" :s="s" :editable="rowEdit(s)" />
			</label>
		</li>
	</ul>
</template>

<script setup>
import { computed } from "vue";
import { Checkbox } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import StudentCell from "./StudentCell.vue";
import MarkCell from "./MarkCell.vue";
import GradeCell from "./GradeCell.vue";
import { fmtMark } from "../../composables/useGradeCells";

const props = defineProps({
	g: { type: Object, required: true },
	rows: { type: Array, required: true },
	selected: { type: Set, required: true },
});
defineEmits(["toggle"]);

const STATUS_TONE = { Draft: "neutral", Submitted: "success", Locked: "info" };
const info = computed(() => props.g.info.value);
const columns = computed(() => props.g.data.value?.columns || []);
const rowEdit = (s) => props.g.canEdit.value && s.status === "Draft";
</script>
