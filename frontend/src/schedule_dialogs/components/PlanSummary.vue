<template>
	<!-- What a preview will create: the counts, then what blocks or needs a look. -->
	<div class="flex flex-col gap-3">
		<div class="flex flex-wrap items-center justify-between gap-4 rounded-5 bg-surface-gray-1 px-4 py-3">
			<div class="min-w-0">
				<div class="truncate text-base font-semibold text-ink-gray-9">{{ title }}</div>
				<div class="mt-0.5 text-p-sm text-ink-gray-6">{{ subtitle }}</div>
			</div>
			<dl class="flex gap-6">
				<div v-for="stat in stats" :key="stat.label" class="text-right">
					<dt class="text-p-xs text-ink-gray-5">{{ stat.label }}</dt>
					<dd class="text-2xl-semibold tabular-nums" :class="stat.tone || 'text-ink-gray-9'">{{ stat.value }}</dd>
				</div>
			</dl>
		</div>

		<Alert
			v-if="tooMany"
			theme="red"
			title="Too many sessions"
			:description="`This would create ${summary.create} sessions; the limit is ${summary.max_sessions}. Shorten the date range or use fewer slots.`"
		/>
		<Alert
			v-else-if="!summary.create"
			theme="red"
			title="Every date was skipped"
			description="Go back to the setup and change the dates, slots or exclusions."
		/>
		<Alert
			v-else-if="summary.warnings"
			theme="amber"
			:title="`${plural(summary.warnings, 'session')} with warnings`"
			:description="warningText"
		/>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Alert } from "frappe-ui";
import { plural } from "../format.js";

const props = defineProps({
	title: { type: String, required: true },
	subtitle: { type: String, default: "" },
	summary: { type: Object, required: true }, // { create, warnings, skipped, max_sessions }
	createLabel: { type: String, default: "To create" },
	extraStats: { type: Array, default: () => [] }, // [{ label, value }]
	warningText: {
		type: String,
		default: "For example, the faculty teach another class at the same time, or it is a non-teaching day. They are still created, but flagged.",
	},
});

const tooMany = computed(() => props.summary.create > props.summary.max_sessions);
const stats = computed(() => [
	{ label: props.createLabel, value: props.summary.create, tone: tooMany.value ? "text-ink-red-5" : "" },
	{ label: "Warnings", value: props.summary.warnings, tone: props.summary.warnings ? "text-ink-amber-6" : "" },
	{ label: "Skipped", value: props.summary.skipped },
	...props.extraStats,
]);
</script>
