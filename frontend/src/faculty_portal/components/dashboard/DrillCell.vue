<template>
	<!-- One drill-down value, drawn by its column type -->
	<span v-if="col.type === 'person'" class="flex items-center gap-2">
		<span class="flex size-7 shrink-0 items-center justify-center overflow-hidden rounded-full bg-fp-accent-soft text-xs-semibold text-fp-accent">
			<img v-if="photo && !failed" :src="photo" alt="" class="size-full object-cover" @error="failed = true" />
			<span v-else aria-hidden="true">{{ String(value || "?")[0] }}</span>
		</span>
		<span>{{ value }}</span>
	</span>
	<span v-else-if="col.type === 'percent'" class="inline-flex min-w-[5rem] flex-col gap-1">
		<span class="font-semibold tabular-nums" :class="band.text">{{ value === null || value === undefined ? "—" : `${value}%` }}</span>
		<span v-if="value !== null && value !== undefined" class="h-1.5 w-full overflow-hidden rounded-full bg-surface-gray-2">
			<span class="block h-full rounded-full" :class="band.bar" :style="{ width: `${Math.min(100, Number(value) || 0)}%` }" />
		</span>
	</span>
	<StatusBadge v-else-if="col.type === 'overdue'" :status="overdueLabel" :tone="Number(value) > 0 ? 'danger' : 'warning'" :icon="false" />
	<StatusBadge v-else-if="col.type === 'badge'" :status="String(value || '')" :icon="false" />
	<RouterLink v-else-if="col.type === 'link' && row[col.link_key]" :to="row[col.link_key]" class="font-medium text-fp-accent hover:underline">{{ value }}</RouterLink>
	<template v-else-if="col.type === 'external_link'">
		<a
			v-if="externalUrl"
			:href="externalUrl"
			target="_blank"
			rel="noopener noreferrer"
			class="inline-flex size-8 items-center justify-center rounded-4 text-fp-accent transition-colors hover:bg-fp-accent-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-fp-accent"
			title="Open in LMS"
			:aria-label="externalAriaLabel"
		>
			<span class="lucide-external-link size-4" aria-hidden="true" />
		</a>
		<span v-else class="text-ink-gray-4" aria-label="Not available">—</span>
	</template>
	<RouterLink
		v-else-if="col.type === 'button' && row[col.link_key]"
		:to="row[col.link_key]"
		class="inline-flex rounded-full bg-fp-accent px-3 py-1 text-xs-semibold text-fp-on-accent hover:bg-fp-accent-strong"
		>{{ value }}</RouterLink
	>
	<span v-else :class="col.type === 'number' ? 'tabular-nums' : ''">{{ value ?? "—" }}</span>
</template>

<script setup>
import { computed, ref } from "vue";
import StatusBadge from "../common/StatusBadge.vue";
import { TONE_BAR, TONE_TEXT, attendanceBand } from "../../utils/attendance";
import { session } from "../../stores/session";

const props = defineProps({
	// { key, label, type, link_key?, image_key? }
	col: { type: Object, required: true },
	row: { type: Object, required: true },
});

const failed = ref(false);
const value = computed(() => props.row[props.col.key]);
const photo = computed(() => {
	const p = props.row[props.col.image_key] || "";
	return /^(\/|https?:)/.test(p) ? p : "";
});
const externalUrl = computed(() => {
	const u = String(value.value || "").trim();
	return /^(\/(?!\/)|https?:\/\/)/.test(u) ? u : "";
});
const externalAriaLabel = computed(() => {
	const subject = props.col.title_key ? props.row[props.col.title_key] : "";
	const action = `Open in ${props.col.label || "LMS"}`;
	return subject ? `${subject} — ${action}` : action;
});
const overdueLabel = computed(() => {
	const n = Number(value.value) || 0;
	return n > 0 ? `${n} day${n === 1 ? "" : "s"}` : "Today";
});
const band = computed(() => {
	const b = attendanceBand(value.value, session.settings);
	return b ? { text: TONE_TEXT[b.tone], bar: TONE_BAR[b.tone] } : { text: "text-ink-gray-5", bar: "" };
});
</script>
