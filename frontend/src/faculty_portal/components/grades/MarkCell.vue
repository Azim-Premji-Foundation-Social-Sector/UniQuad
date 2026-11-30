<template>
	<!-- A sheet cell bound to the sheet's edits: marks / deduction / re-exam / improvement / remark -->
	<MarkInput
		v-if="editable"
		:model-value="value"
		:state="cells.state(key)"
		:message="cells.message(key)"
		:numeric="kind !== 'remark'"
		:max="max"
		:maxlength="kind === 'remark' ? 500 : 0"
		:placeholder="kind === 'remark' ? 'Add remark' : ''"
		:aria-label="`${label} for ${s.student_name}`"
		:grid="grid"
		:col="col"
		:row="row"
		@update:model-value="cells.set(key, meta, $event)"
	/>
	<span v-else class="block px-2 text-sm text-ink-gray-7" :class="kind === 'remark' ? 'truncate' : 'text-right tabular-nums'" :title="value || undefined">{{
		value || (kind === "remark" ? "" : "—")
	}}</span>
</template>

<script setup>
import { computed } from "vue";
import MarkInput from "./MarkInput.vue";
import { cellKey } from "../../composables/useGradeCells";

const props = defineProps({
	// the useGradeSheet() object
	g: { type: Object, required: true },
	// mark | deduction | reexam | improvement | remark
	kind: { type: String, required: true },
	s: { type: Object, required: true },
	c: { type: Object, default: null },
	editable: { type: Boolean, default: false },
	// Max for improvement marks (the course total)
	maxOverride: { type: Number, default: null },
	grid: { type: String, default: "" },
	col: { type: [String, Number], default: null },
	row: { type: Number, default: null },
});

const cells = computed(() => (["reexam", "improvement"].includes(props.kind) ? props.g.reexamCells : props.g.sheetCells));
const key = computed(() => cellKey(props.kind, props.s.student, props.c?.component, props.c?.assessment_type));
const label = computed(
	() => ({ deduction: `${props.c?.label} deduction`, improvement: "Improvement marks", remark: "Remark" })[props.kind] || props.c?.label || "Marks",
);
const max = computed(() => (props.kind === "improvement" ? props.maxOverride : props.kind === "remark" ? null : props.c?.max_marks));
const meta = computed(() => props.g.cellMeta(props.kind, props.s, props.c, { max: max.value, label: label.value }));
const value = computed(() => cells.value.value(key.value, meta.value.orig));
</script>
