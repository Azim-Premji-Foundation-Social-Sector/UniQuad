<template>
	<!-- SGPA (when two or more plans show it) else Term % across published assessments -->
	<SectionCard title="Academic performance trend" :description="`${series.label} across published exams`" icon="lucide-trending-up">
		<div class="h-[240px] min-w-0">
			<LineChart :data="series.points" x="label" :y="series.key" :series-config="{ [series.key]: { label: series.label, color } }" show-data-points />
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { LineChart } from "frappe-ui/charts";
import SectionCard from "../common/SectionCard.vue";
import { session } from "../../stores/session";
import { trendSeries } from "../../utils/exams";

const props = defineProps({
	// [{ label, sgpa, pct }]
	points: { type: Array, default: () => [] },
});

const series = computed(() => trendSeries(props.points));
// The chart needs a real colour, not a CSS variable: Student Portal Settings' Primary Color
const color = computed(() => (/^#[0-9a-f]{6}$/i.test(session.settings.primary_color || "") ? session.settings.primary_color : "#920c24"));
</script>
