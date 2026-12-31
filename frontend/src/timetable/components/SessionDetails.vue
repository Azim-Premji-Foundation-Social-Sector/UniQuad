<template>
	<!-- A session's card in the calendar's popover: what it is, then the same
	     actions as the right-click menu, so they can be reached without one. -->
	<div class="w-[21rem] max-w-[calc(100vw-24px)] p-4">
		<Button
			v-if="backLabel"
			class="-ml-2 mb-2"
			variant="ghost"
			size="sm"
			icon-left="lucide-chevron-left"
			:label="backLabel"
			@click="emit('back')"
		/>
		<div class="flex items-start justify-between gap-2.5">
			<div class="min-w-0 flex-1">
				<div class="flex flex-wrap items-center gap-1.5">
					<Badge :label="session.status" :theme="statusTheme" variant="subtle" size="sm" />
					<Badge v-if="session.combined" :label="`Combined · ${session.classes.length}`" theme="gray" variant="outline" size="sm" />
				</div>
				<h2 class="mt-2 text-base-semibold leading-snug text-ink-gray-9">
					{{ session.course_name || session.title }}
				</h2>
				<p v-if="classLine" class="mt-0.5 line-clamp-2 text-p-sm text-ink-gray-6">{{ classLine }}</p>
			</div>
			<Button
				variant="ghost"
				size="sm"
				icon="lucide-x"
				aria-label="Close session details"
				title="Close"
				@click="emit('close')"
			/>
		</div>

		<dl class="mt-3.5 space-y-2 border-t border-outline-gray-1 pt-3 text-p-sm">
			<div class="flex items-start gap-2.5">
				<dt class="flex w-20 shrink-0 items-center gap-1.5 text-ink-gray-5">
					<span class="lucide-calendar size-3.5 shrink-0" aria-hidden="true" />
					<span>Date</span>
				</dt>
				<dd class="min-w-0 flex-1 tabular-nums text-ink-gray-9">{{ formatDate(session.date) }}</dd>
			</div>
			<div class="flex items-start gap-2.5">
				<dt class="flex w-20 shrink-0 items-center gap-1.5 text-ink-gray-5">
					<span class="lucide-clock size-3.5 shrink-0" aria-hidden="true" />
					<span>Time</span>
				</dt>
				<dd class="min-w-0 flex-1 tabular-nums text-ink-gray-9">
					{{ formatTime(session.from_time) }} – {{ formatTime(session.to_time) }}
				</dd>
			</div>
			<div class="flex items-start gap-2.5">
				<dt class="flex w-20 shrink-0 items-center gap-1.5 text-ink-gray-5">
					<span class="lucide-map-pin size-3.5 shrink-0" aria-hidden="true" />
					<span>Venue</span>
				</dt>
				<dd class="min-w-0 flex-1" :class="session.venue ? 'text-ink-gray-9' : 'text-ink-gray-5'">
					{{ session.venue || "Not set" }}
				</dd>
			</div>
			<div class="flex items-start gap-2.5">
				<dt class="flex w-20 shrink-0 items-center gap-1.5 text-ink-gray-5">
					<span class="lucide-users size-3.5 shrink-0" aria-hidden="true" />
					<span>Faculty</span>
				</dt>
				<dd class="min-w-0 flex-1" :class="session.faculty.length ? 'text-ink-gray-9' : 'text-ink-gray-5'">
					{{ session.faculty.join(", ") || "Not set" }}
				</dd>
			</div>
			<div v-if="session.attendance_marked" class="flex items-start gap-2.5">
				<dt class="flex w-20 shrink-0 items-center gap-1.5 text-ink-gray-5">
					<span class="lucide-circle-check size-3.5 shrink-0 text-ink-green-3" aria-hidden="true" />
					<span>Attendance</span>
				</dt>
				<dd class="min-w-0 flex-1 font-medium text-ink-green-3">Marked</dd>
			</div>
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
	backLabel: { type: String, default: "" }, // set when opened from an hour block's list
});
const emit = defineEmits(["action", "close", "back"]);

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
