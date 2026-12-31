<template>
	<!-- A grade in its Faculty Portal Settings colour band (Grading Colors) -->
	<span
		class="inline-flex min-w-10 items-center justify-center gap-0.5 rounded-4 px-2 py-1 font-bold tabular-nums"
		:class="[GRADE_CLASS[band], size === 'lg' ? 'text-lg' : 'text-sm']"
	>
		<span v-if="srLabel" class="sr-only">Grade </span>{{ grade || emptyText }}<sup v-if="marker && grade" class="text-[9px] font-bold" :title="markerTitle">{{ marker }}</sup>
	</span>
</template>

<script setup>
import { computed } from "vue";
import { session } from "../../stores/session";
import { GRADE_CLASS, makeGradeBands } from "../../utils/grades";

const props = defineProps({
	grade: { type: String, default: "" },
	isFail: { type: Boolean, default: false },
	// Mfa / R / RR / I next to the grade
	marker: { type: String, default: "" },
	size: { type: String, default: "md" },
	srLabel: { type: Boolean, default: true },
	// Shown when there is no grade yet
	emptyText: { type: String, default: "Pending" },
});

const bandOf = computed(() => makeGradeBands(session.settings));
const band = computed(() => bandOf.value(props.grade, props.isFail));

const MARKER_TITLES = {
	Mfa: "MFA",
	RR: "Carried-forward course",
	R: "Failed and rewrote (re-exam)",
	I: "Improved after passing (improvement exam)",
};
const markerTitle = computed(() => MARKER_TITLES[props.marker] || "");
</script>
