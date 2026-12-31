<template>
	<!-- One day's sessions: status, time, venue, actual in/out swipes -->
	<Dialog :open="open" :title="title" size="lg" @update:open="(v) => !v && $emit('close')">
		<div v-if="day" class="max-h-[60vh] space-y-3 overflow-y-auto">
			<div v-if="day.is_holiday" class="flex items-center gap-3 rounded-5 border border-pp-accent-mid px-3.5 py-3">
				<span class="lucide-party-popper size-6 shrink-0 text-pp-accent" aria-hidden="true" />
				<div>
					<div class="text-base-bold text-pp-accent">{{ day.holiday_name || "Holiday" }}</div>
					<div v-if="day.holiday_type" class="text-xs text-pp-accent">{{ day.holiday_type }}</div>
				</div>
			</div>

			<div v-if="sessions.length" class="grid grid-cols-2 gap-2 sm:grid-cols-4">
				<div v-for="s in stats" :key="s.label" class="rounded-4 px-3 py-2 text-center" :class="s.cls">
					<div class="text-xl-bold">{{ s.value }}</div>
					<div class="text-2xs">{{ s.label }}</div>
				</div>
			</div>

			<div
				v-for="(s, i) in sessions"
				:key="i"
				class="flex overflow-hidden rounded-5 border border-pp-border"
			>
				<div class="w-1 shrink-0" :class="BAR[tone(s.status)]" aria-hidden="true" />
				<div class="min-w-0 flex-1 p-3">
					<div class="flex items-center justify-between gap-2">
						<div class="min-w-0 truncate text-base-semibold text-ink-gray-9">{{ s.course_name }}</div>
						<StatusBadge :status="s.status || 'Not marked'" />
					</div>
					<div class="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-ink-gray-6">
						<span class="rounded-full border border-pp-border bg-surface-gray-1 px-2 py-0.5">{{ s.session_type }}</span>
						<span v-if="s.from_time" class="font-semibold text-pp-accent">{{ s.from_time }}<template v-if="s.to_time"> – {{ s.to_time }}</template></span>
						<span v-if="s.hours > 0">{{ duration(s.hours) }}</span>
						<span v-if="s.venue" class="inline-flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ s.venue }}</span>
						<span v-if="s.instructor" class="inline-flex items-center gap-1"><span class="lucide-user size-3.5" aria-hidden="true" />{{ s.instructor }}</span>
					</div>
					<div v-if="s.in_time || s.out_time" class="mt-2 flex flex-wrap gap-3 rounded-3 bg-pp-success-soft px-2 py-1 text-xs text-pp-success">
						<span v-if="s.in_time">In: <strong>{{ s.in_time }}</strong></span>
						<span v-if="s.out_time">Out: <strong>{{ s.out_time }}</strong></span>
					</div>
				</div>
			</div>

			<EmptyState v-if="!sessions.length && !day.is_holiday" compact icon="lucide-calendar-x" title="No sessions recorded for this day" />
		</div>
	</Dialog>
</template>

<script setup>
import { computed } from "vue";
import { Dialog } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import { statusTone } from "../../config/statuses";
import { duration } from "../../utils/format";

const props = defineProps({
	open: { type: Boolean, default: false },
	date: { type: String, default: "" },
	// { is_holiday, holiday_name, holiday_type, sessions: [...] }
	day: { type: Object, default: null },
});
defineEmits(["close"]);

const DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const BAR = { success: "bg-pp-success", danger: "bg-pp-danger", warning: "bg-pp-accent", neutral: "bg-surface-gray-4", info: "bg-pp-info" };

const sessions = computed(() => props.day?.sessions || []);
const title = computed(() => {
	if (!props.date) return "";
	const [y, m, d] = props.date.split("-").map(Number);
	return `${DAY_NAMES[new Date(y, m - 1, d).getDay()]}, ${d} ${MONTHS[m - 1]} ${y}`;
});
const tone = (status) => statusTone(status);

const stats = computed(() => {
	const list = sessions.value;
	const hours = list.reduce((t, s) => t + (Number(s.hours) || 0), 0);
	const present = list.filter((s) => s.status === "Present").length;
	const absent = list.filter((s) => s.status === "Absent").length;
	return [
		{ label: list.length === 1 ? "Session" : "Sessions", value: list.length, cls: "bg-surface-gray-1 text-pp-accent" },
		...(hours > 0 ? [{ label: "Total time", value: duration(hours), cls: "bg-surface-gray-1 text-pp-accent" }] : []),
		...(present ? [{ label: "Present", value: present, cls: "bg-pp-success-soft text-pp-success" }] : []),
		...(absent ? [{ label: "Absent", value: absent, cls: "bg-pp-danger-soft text-pp-danger" }] : []),
	];
});
</script>
