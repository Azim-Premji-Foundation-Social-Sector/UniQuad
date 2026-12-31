<template>
	<!-- Parent Portal Settings > Dashboard Features > Attendance Overview Panel (the setting had no
	     effect on the old portal) -->
	<SectionCard title="Attendance overview" icon="lucide-calendar-check">
		<template v-if="link" #actions>
			<RouterLink :to="link" class="inline-flex items-center gap-1 text-sm-semibold text-pp-accent hover:underline">
				Full report <span class="lucide-arrow-right size-4" aria-hidden="true" />
			</RouterLink>
		</template>
		<LoadError v-if="failed" compact what="attendance" @retry="$emit('retry')" />
		<template v-else-if="att.courses.length">
			<div class="mb-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
				<span class="text-4xl-bold" :class="avgTone">{{ percent(att.avg) }}</span>
				<span class="text-sm text-ink-gray-6">average across {{ plural(att.courses.length, "course") }}</span>
			</div>
			<div class="h-2 overflow-hidden rounded-full bg-surface-gray-2" role="progressbar" :aria-valuenow="att.avg || 0" aria-valuemin="0" aria-valuemax="100" aria-label="Average attendance">
				<div class="h-full rounded-full transition-[width] duration-700" :class="avgBar" :style="{ width: `${Math.min(att.avg || 0, 100)}%` }" />
			</div>
			<div class="mt-4 grid grid-cols-3 gap-2.5">
				<div v-for="m in metrics" :key="m.label" class="min-w-0 rounded-5 bg-surface-gray-1 px-3 py-2.5">
					<div class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ m.label }}</div>
					<div class="mt-0.5 truncate text-xl-bold" :class="m.cls">{{ m.value ?? "—" }}</div>
				</div>
			</div>
			<p class="mt-4 flex flex-wrap items-center gap-1.5 text-sm text-ink-gray-6">
				<span :class="[att.below ? 'lucide-triangle-alert text-pp-danger' : 'lucide-circle-check text-pp-success', 'size-4']" aria-hidden="true" />
				<template v-if="att.below">{{ plural(att.below, "course") }} below {{ threshold }}%</template>
				<template v-else>Every course at or above {{ threshold }}%</template>
				<span aria-hidden="true">·</span> {{ att.eligible }} eligible for the exam
			</p>
		</template>
		<EmptyState v-else compact icon="lucide-calendar-check" title="No attendance data yet" description="Attendance appears once faculty record sessions." />
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import { session } from "../../stores/session";
import { percent, plural } from "../../utils/format";

const props = defineProps({
	// { courses, avg, below, eligible, sessions, present, absent }
	att: { type: Object, required: true },
	failed: { type: Boolean, default: false },
	link: { type: Object, default: null },
});
defineEmits(["retry"]);

const threshold = computed(() => Math.round(Number(session.settings.att_good_threshold) || 75));
const warn = computed(() => Number(session.settings.att_warn_threshold) || 60);
const band = computed(() => (props.att.avg == null ? "" : props.att.avg >= threshold.value ? "good" : props.att.avg >= warn.value ? "warn" : "danger"));
const avgTone = computed(() => ({ good: "text-pp-success", warn: "text-pp-warning", danger: "text-pp-danger" })[band.value] || "text-ink-gray-9");
const avgBar = computed(() => ({ good: "bg-pp-success", warn: "bg-pp-warning", danger: "bg-pp-danger" })[band.value] || "bg-surface-gray-4");
const metrics = computed(() => [
	{ label: "Sessions", value: props.att.sessions, cls: "text-ink-gray-9" },
	{ label: "Present", value: props.att.present, cls: "text-pp-success" },
	{ label: "Absent", value: props.att.absent, cls: props.att.absent ? "text-pp-danger" : "text-ink-gray-9" },
]);
</script>
