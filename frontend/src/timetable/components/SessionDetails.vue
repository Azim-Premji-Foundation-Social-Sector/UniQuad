<template>
	<!-- A session's card in the calendar's popover: what it is, then the same
	     actions as the right-click menu, so they can be reached without one. -->
	<div class="w-80 max-w-[90vw] p-4">
		<div class="flex items-start justify-between gap-3">
			<div class="min-w-0">
				<div class="text-base-semibold text-ink-gray-9">{{ session.course_name || session.title }}</div>
				<div class="mt-0.5 truncate text-p-sm text-ink-gray-6">{{ classLine }}</div>
			</div>
			<Badge :label="session.status" :theme="statusTheme" variant="subtle" />
		</div>

		<dl class="mt-3 grid grid-cols-[72px_1fr] gap-x-3 gap-y-1.5 text-p-sm">
			<dt class="text-ink-gray-5">Date</dt>
			<dd class="text-ink-gray-8">{{ formatDate(session.date) }}</dd>
			<dt class="text-ink-gray-5">Time</dt>
			<dd class="text-ink-gray-8">{{ formatTime(session.from_time) }} – {{ formatTime(session.to_time) }}</dd>
			<dt class="text-ink-gray-5">Venue</dt>
			<dd :class="session.venue ? 'text-ink-gray-8' : 'text-ink-gray-5'">{{ session.venue || "Not set" }}</dd>
			<dt class="text-ink-gray-5">Faculty</dt>
			<dd :class="session.faculty.length ? 'text-ink-gray-8' : 'text-ink-gray-5'">
				{{ session.faculty.join(", ") || "Not set" }}
			</dd>
			<template v-if="session.attendance_marked">
				<dt class="text-ink-gray-5">Attendance</dt>
				<dd class="text-ink-gray-8">Marked</dd>
			</template>
		</dl>

		<div class="mt-4 flex flex-wrap items-center gap-1.5 border-t border-outline-gray-1 pt-3">
			<Button
				v-for="a in buttons"
				:key="a.key"
				:label="a.label"
				:icon-left="a.icon"
				:theme="a.danger ? 'red' : 'gray'"
				variant="subtle"
				size="sm"
				:disabled="!actions[a.key].enabled"
				:title="actions[a.key].reason || a.label"
				@click="emit('action', a.key)"
			/>
			<Button
				class="ml-auto"
				variant="ghost"
				size="sm"
				icon="lucide-external-link"
				aria-label="Open Time Table record"
				title="Open Time Table record"
				@click="emit('action', 'openRecord')"
			/>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Badge, Button } from "frappe-ui";
import { formatDate, formatTime, sessionActions } from "../sessions.js";

const props = defineProps({
	session: { type: Object, required: true },
	can: { type: Object, required: true },
});
const emit = defineEmits(["action"]);

const buttons = [
	{ key: "edit", label: "Edit", icon: "lucide-pencil" },
	{ key: "swap", label: "Swap", icon: "lucide-arrow-left-right" },
	{ key: "cancel", label: "Cancel", icon: "lucide-calendar-x" },
	{ key: "remove", label: "Delete", icon: "lucide-trash-2", danger: true },
];

const actions = computed(() => sessionActions(props.session, props.can));
const classLine = computed(() => {
	const s = props.session;
	const where = s.combined ? `Combined · ${s.classes.length} classes` : [s.section && `Sec ${s.section}`, s.class_name].filter(Boolean).join(" · ");
	return [s.programme, where].filter(Boolean).join(" · ");
});
const statusTheme = computed(() => ({ Cancelled: "red", Completed: "green", Swapped: "orange" })[props.session.status] || "blue");
</script>
