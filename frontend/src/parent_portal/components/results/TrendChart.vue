<template>
	<!-- Term % across published assessments (drawn only with two or more points) -->
	<SectionCard title="Academic performance trend" description="Term % across published assessments" icon="lucide-trending-up">
		<div class="h-[260px] min-w-0">
			<LineChart
				:data="points"
				x="label"
				y="pct"
				:series-config="{ pct: { label: 'Term %', color } }"
				:y-axis="{ min: 0, max: 100, format: (v) => `${v}%` }"
				show-data-points
			/>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { LineChart } from "frappe-ui/charts";
import SectionCard from "../common/SectionCard.vue";
import { session } from "../../stores/session";

defineProps({
	// [{ label, term, pct }]
	points: { type: Array, default: () => [] },
});

// The chart needs a real colour, not a CSS variable: Parent Portal Settings' Primary Color
const color = computed(() => (/^#[0-9a-f]{6}$/i.test(session.settings.primary_color || "") ? session.settings.primary_color : "#920c24"));
</script>
