<template>
	<!-- One 1st / 2nd submission / remarks field of the assessment sheet -->
	<MarkInput
		v-if="editable"
		:model-value="a.value(s, field)"
		:state="state"
		:message="message"
		:numeric="field !== 'remarks'"
		:max="field === 'remarks' ? null : max"
		:maxlength="field === 'remarks' ? 250 : 0"
		:placeholder="field === 'remarks' ? 'Add remark' : ''"
		:aria-label="`${LABELS[field]} for ${s.student_name}`"
		:grid="grid"
		:col="field"
		:row="row"
		@update:model-value="a.set(s, field, $event)"
	/>
	<span v-else class="block px-2 text-sm text-ink-gray-7" :class="field === 'remarks' ? 'truncate' : 'text-right tabular-nums'">{{
		a.value(s, field) || (field === "remarks" ? "" : "—")
	}}</span>
</template>

<script setup>
import { computed } from "vue";
import MarkInput from "./MarkInput.vue";

const props = defineProps({
	a: { type: Object, required: true },
	s: { type: Object, required: true },
	field: { type: String, required: true },
	editable: { type: Boolean, default: false },
	max: { type: [Number, String], default: null },
	grid: { type: String, default: "" },
	row: { type: Number, default: null },
});
const LABELS = { first: "1st submission marks", second: "2nd submission marks", remarks: "Remarks" };
const changed = computed(() => {
	const e = props.a.edits[props.s.student];
	return !!e && props.field in e;
});
const error = computed(() => props.a.fieldError(props.s, props.field));
const state = computed(() => (error.value ? "error" : props.a.rowErrors[props.s.student] && changed.value ? "failed" : changed.value ? "dirty" : ""));
const message = computed(() => error.value || (changed.value ? props.a.rowErrors[props.s.student] || "" : ""));
</script>
