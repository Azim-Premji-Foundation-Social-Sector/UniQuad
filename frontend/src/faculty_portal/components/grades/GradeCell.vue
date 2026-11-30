<template>
	<!-- Grade: an override input (Edit Grade Access, Draft, not absent) or the grade in its colour
	     band, with the R / RR / I marker. Absent students show "Ab". -->
	<div class="flex items-center gap-1">
		<MarkInput
			v-if="overridable"
			class="!w-20"
			:model-value="value"
			:state="g.sheetCells.state(key)"
			:message="g.sheetCells.message(key)"
			:numeric="false"
			list="fg-grade-list"
			:aria-label="`Override grade for ${s.student_name}`"
			grid="sheet"
			col="grade"
			:row="row"
			@update:model-value="g.sheetCells.set(key, meta, $event)"
		/>
		<GradeChip v-else :grade="shown" :is-fail="failed" :marker="marker" empty-text="—" />
		<span v-if="overridable && marker" class="text-[10px] font-bold text-fp-warning" :title="MARKER_TITLES[marker]">{{ marker }}</span>
	</div>
</template>

<script setup>
import { computed } from "vue";
import MarkInput from "./MarkInput.vue";
import GradeChip from "../common/GradeChip.vue";
import { cellKey } from "../../composables/useGradeCells";

const props = defineProps({
	g: { type: Object, required: true },
	s: { type: Object, required: true },
	editable: { type: Boolean, default: false },
	row: { type: Number, default: null },
	// Show this grade instead (Re-Exam tab: previous / final grade); never editable
	grade: { type: String, default: null },
	arrear: { type: String, default: null },
	improved: { type: Boolean, default: null },
});

const MARKER_TITLES = { RR: "Carried-forward course", R: "Failed and rewrote (re-exam)", I: "Improved after passing (improvement exam)" };
const info = computed(() => props.g.info.value || {});
const absent = computed(() => props.s.attendance_status === "Absent");
const overridable = computed(() => props.grade === null && props.editable && info.value.can_override_grade && !absent.value);
const key = computed(() => cellKey("grade", props.s.student));
const meta = computed(() => props.g.cellMeta("grade", props.s, null, { label: "Grade" }));
const value = computed(() => props.g.sheetCells.value(key.value, meta.value.orig));
const shown = computed(() => (props.grade !== null ? props.grade : absent.value ? "Ab" : props.s.grade || ""));
const failed = computed(() => (info.value.failed_grades || []).includes(shown.value) || shown.value === "Ab");
const marker = computed(() => {
	const arrear = props.arrear !== null ? props.arrear : props.s.arrear_marker;
	const improved = props.improved !== null ? props.improved : props.s.improved;
	return arrear || (improved ? "I" : "");
});
</script>
