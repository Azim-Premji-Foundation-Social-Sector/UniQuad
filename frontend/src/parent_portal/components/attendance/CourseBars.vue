<template>
	<!-- Course-wise attendance bars: shades of the Primary Color, darker = better (old design),
	     bands and labels from Parent Portal Settings > Attendance Thresholds -->
	<div class="overflow-x-auto pb-1">
		<div class="flex min-h-[150px] min-w-max items-end gap-2.5" role="list" aria-label="Attendance by course">
			<div
				v-for="c in courses"
				:key="c.course_name + c.term"
				class="flex min-w-[64px] max-w-[100px] flex-1 flex-col items-center gap-1.5"
				role="listitem"
				:aria-label="`${c.course_name}: ${percent(c.pct)}${c.status_label ? ', ' + c.status_label : ''}`"
			>
				<div class="text-xs font-extrabold text-pp-accent">{{ c.pct == null ? "—" : `${Math.round(c.pct)}%` }}</div>
				<div class="flex h-[110px] w-full items-end overflow-hidden rounded-t-5 rounded-b-3 bg-surface-gray-2">
					<div
						class="w-full rounded-t-4 rounded-b-2 transition-[height] duration-700 ease-out"
						:style="{ height: `${mounted ? Math.min(c.pct || 0, 100) : 0}%`, background: SHADE[c.band] || SHADE.danger }"
					/>
				</div>
				<div class="line-clamp-2 h-[26px] max-w-[86px] text-center text-[10.5px] font-semibold leading-tight text-ink-gray-6" :title="c.course_name">
					{{ c.course_name }}
				</div>
			</div>
		</div>
	</div>
	<div class="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-ink-gray-6">
		<span v-for="l in legend" :key="l.band" class="inline-flex items-center gap-1.5">
			<span class="inline-block h-[3px] w-[18px] rounded-full" :style="{ background: SHADE[l.band] }" aria-hidden="true" />
			{{ l.text }}
		</span>
	</div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { session } from "../../stores/session";
import { percent } from "../../utils/format";

defineProps({
	// [{ course_name, term, pct, band, status_label }]
	courses: { type: Array, default: () => [] },
	// { good, warn, danger } labels
	labels: { type: Object, default: () => ({}) },
});

const SHADE = {
	good: "var(--pp-accent)",
	warn: "color-mix(in srgb, var(--pp-accent) 60%, transparent)",
	danger: "color-mix(in srgb, var(--pp-accent) 30%, transparent)",
};

const good = computed(() => Math.round(Number(session.settings.att_good_threshold) || 75));
const warn = computed(() => Math.round(Number(session.settings.att_warn_threshold) || 60));
const legend = computed(() => [
	{ band: "good", text: `≥ ${good.value}% ${session.settings.att_label_good || "Good"}` },
	{ band: "warn", text: `${warn.value}–${good.value}% ${session.settings.att_label_warn || "Low"}` },
	{ band: "danger", text: `< ${warn.value}% ${session.settings.att_label_danger || "Critical"}` },
]);

// Grow the bars in after the first paint
const mounted = ref(false);
onMounted(() => requestAnimationFrame(() => (mounted.value = true)));
</script>
