<template>
	<!-- One OH / Class Participation session: attendance and participation only, no marks -->
	<Dialog :open="!!item" title="Session details" @update:open="(v) => !v && $emit('close')">
		<div v-if="item" class="space-y-3">
			<div>
				<div class="text-base-semibold text-ink-gray-9">{{ item.group.course_name || item.kind }}</div>
				<div class="text-sm text-ink-gray-5">{{ item.kind === "OH" ? "Office Hours" : item.kind }} · {{ item.group.title }} · {{ item.session.slot_label }}</div>
			</div>
			<dl class="divide-y divide-sp-border rounded-5 border border-sp-border">
				<div v-for="row in rows" :key="row.label" class="flex items-center gap-3 px-3 py-2.5">
					<span :class="[row.icon, 'size-4 shrink-0 text-ink-gray-5']" aria-hidden="true" />
					<dt class="w-28 shrink-0 text-sm text-ink-gray-5">{{ row.label }}</dt>
					<dd class="min-w-0 break-words text-sm font-semibold text-ink-gray-8">
						<StatusBadge v-if="row.status" :status="row.value" />
						<template v-else>{{ row.value || "—" }}</template>
					</dd>
				</div>
			</dl>
		</div>
	</Dialog>
</template>

<script setup>
import { computed } from "vue";
import { Dialog } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";

const props = defineProps({
	// { kind: "OH" | "Class Participation", group: {...}, session: {...} } or null
	item: { type: Object, default: null },
});
defineEmits(["close"]);

const rows = computed(() => {
	const s = props.item?.session;
	if (!s) return [];
	return [
		{ icon: "lucide-calendar", label: "Date", value: `${s.date_fmt} (${s.weekday})` },
		{ icon: "lucide-clock", label: "Time", value: s.time },
		{ icon: "lucide-map-pin", label: "Venue", value: s.venue },
		{ icon: "lucide-user", label: "Faculty", value: s.faculty },
		{ icon: "lucide-user-check", label: "Attendance", value: s.attendance, status: true },
		{ icon: "lucide-mic", label: "Participation", value: s.participation, status: true },
	];
});
</script>
