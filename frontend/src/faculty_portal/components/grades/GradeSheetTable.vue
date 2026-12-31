<template>
	<!-- Grade sheet, tablet and desktop: sticky header and student column; wide sheets scroll inside -->
	<div class="fp-scroll-x max-h-[70vh] overflow-y-auto" data-grid-root>
		<table class="w-full min-w-max border-separate border-spacing-0 text-sm">
			<thead class="sticky top-0 z-[2] bg-surface-gray-1 text-left text-xs font-semibold uppercase tracking-[0.04em] text-ink-gray-6">
				<tr>
					<th class="sticky left-0 z-[3] w-10 border-b border-fp-border bg-surface-gray-1 px-3 py-2.5">
						<Checkbox :model-value="allSelected" :indeterminate="someSelected" aria-label="Select all shown students" @update:model-value="$emit('select-all', $event)" />
					</th>
					<th class="sticky left-10 z-[3] min-w-[200px] border-b border-fp-border bg-surface-gray-1 px-3 py-2.5">Student</th>
					<template v-for="c in columns" :key="c.key">
						<th class="min-w-[96px] border-b border-fp-border px-2 py-2.5 text-right normal-case">
							<span class="block text-xs font-semibold text-ink-gray-8">{{ c.label }}</span>
							<span class="block text-2xs font-normal text-ink-gray-5">Max {{ fmtMark(c.max_marks) }}</span>
						</th>
						<th v-if="c.is_project" class="min-w-[96px] border-b border-fp-border px-2 py-2.5 text-right normal-case">
							<span class="block text-xs font-semibold text-ink-gray-8">Deduction</span>
							<span class="block text-2xs font-normal text-ink-gray-5">{{ c.label }}</span>
						</th>
					</template>
					<th class="border-b border-fp-border px-3 py-2.5 text-right">Total</th>
					<th class="min-w-[110px] border-b border-fp-border px-3 py-2.5">Grade</th>
					<th v-if="info.remarks_enabled" class="min-w-[180px] border-b border-fp-border px-3 py-2.5">Remarks</th>
					<th class="border-b border-fp-border px-3 py-2.5">Status</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="(s, r) in rows" :key="s.student" :class="rowEdit(s) ? '' : 'bg-surface-gray-1/60'">
					<td class="sticky left-0 z-[1] border-b border-fp-border bg-fp-card px-3 py-2">
						<Checkbox :model-value="selected.has(s.student)" :aria-label="`Select ${s.student_name}`" @update:model-value="$emit('toggle', s.student)" />
					</td>
					<td class="sticky left-10 z-[1] border-b border-fp-border bg-fp-card px-3 py-2"><StudentCell :s="s" /></td>
					<template v-for="(c, ci) in columns" :key="c.key">
						<td class="border-b border-fp-border px-2 py-1.5">
							<MarkCell :g="g" kind="mark" :s="s" :c="c" :editable="rowEdit(s)" grid="sheet" :col="`m${ci}`" :row="r" />
						</td>
						<td v-if="c.is_project" class="border-b border-fp-border px-2 py-1.5">
							<MarkCell :g="g" kind="deduction" :s="s" :c="c" :editable="rowEdit(s)" grid="sheet" :col="`d${ci}`" :row="r" />
						</td>
					</template>
					<td class="border-b border-fp-border px-3 py-2 text-right font-semibold tabular-nums text-ink-gray-9">{{ absent(s) ? "—" : fmtMark(s.total) || "—" }}</td>
					<td class="border-b border-fp-border px-3 py-1.5"><GradeCell :g="g" :s="s" :editable="rowEdit(s)" :row="r" /></td>
					<td v-if="info.remarks_enabled" class="border-b border-fp-border px-2 py-1.5">
						<MarkCell :g="g" kind="remark" :s="s" :editable="rowEdit(s)" grid="sheet" col="remark" :row="r" />
					</td>
					<td class="border-b border-fp-border px-3 py-2"><StatusBadge :status="s.status" :tone="STATUS_TONE[s.status]" :icon="false" /></td>
				</tr>
			</tbody>
		</table>
	</div>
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
defineEmits(["toggle", "select-all"]);

const STATUS_TONE = { Draft: "neutral", Submitted: "success", Locked: "info" };
const info = computed(() => props.g.info.value);
const columns = computed(() => props.g.data.value?.columns || []);
const rowEdit = (s) => props.g.canEdit.value && s.status === "Draft";
const absent = (s) => s.attendance_status === "Absent";
const allSelected = computed(() => props.rows.length > 0 && props.rows.every((s) => props.selected.has(s.student)));
const someSelected = computed(() => !allSelected.value && props.rows.some((s) => props.selected.has(s.student)));
</script>
