<template>
	<!-- Today's sessions, one card per class; a class with several slots today gets a slot switch. -->
	<SectionCard title="Today's Sessions" icon="lucide-calendar-days">
		<template #actions>
			<span class="rounded-full bg-fp-accent-soft px-2.5 py-0.5 text-xs-semibold text-fp-accent">
				{{ courses.length }} {{ courses.length === 1 ? "course" : "courses" }}
			</span>
		</template>
		<EmptyState
			v-if="!courses.length"
			compact
			icon="lucide-calendar-off"
			title="No sessions scheduled today"
			description="Your schedule is clear for today."
		/>
		<div v-else class="grid gap-3 grid-cols-[repeat(auto-fill,minmax(min(100%,270px),1fr))]">
			<div v-for="c in courses" :key="c.class_name" class="fp-radius-sm flex flex-col gap-2.5 border border-fp-border bg-surface-gray-1 p-3.5">
				<div class="flex items-start justify-between gap-2">
					<p class="min-w-0 text-base-semibold text-ink-gray-9" :title="c.course_name">{{ c.course_name }}</p>
					<span v-if="c.slots.length > 1" class="shrink-0 rounded-full bg-fp-accent-soft px-2 py-0.5 text-2xs font-semibold text-fp-accent">
						{{ c.slots.length }} slots
					</span>
				</div>
				<TabButtons
					v-if="c.slots.length > 1"
					:model-value="picked[c.class_name] || c.slots[0].name"
					:options="c.slots.map((s) => ({ value: s.name, label: s.from_time }))"
					@update:model-value="(v) => (picked[c.class_name] = v)"
				/>
				<template v-for="s in [slotOf(c)]" :key="s.name">
					<div class="flex flex-wrap items-center gap-2 text-sm">
						<span class="rounded-full bg-fp-accent px-2.5 py-0.5 text-xs-semibold text-fp-on-accent tabular-nums">{{ s.from_time }} – {{ s.to_time }}</span>
						<StatusBadge :status="label(s)" :tone="tone(s)" />
					</div>
					<div class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-gray-6">
						<span class="flex items-center gap-1"><span class="lucide-map-pin size-3.5" aria-hidden="true" />{{ s.venue }}</span>
						<span class="flex items-center gap-1"><span class="lucide-users size-3.5" aria-hidden="true" />{{ s.total }} students</span>
					</div>
					<Button
						class="self-start"
						:variant="canMark(s) ? 'solid' : 'subtle'"
						:class="canMark(s) ? 'fp-btn-brand' : ''"
						:icon-left="canMark(s) ? 'lucide-user-check' : 'lucide-eye'"
						:label="canMark(s) ? 'Mark' : 'View'"
						@click="$emit('open', s)"
					/>
				</template>
			</div>
		</div>
	</SectionCard>
</template>

<script setup>
import { reactive } from "vue";
import { Button, TabButtons } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { SESSION_STATUS } from "./helpers";

defineProps({
	// [{ class_name, course_name, slots: [session] }]
	courses: { type: Array, default: () => [] },
});
defineEmits(["open"]);

const picked = reactive({});
const slotOf = (c) => c.slots.find((s) => s.name === picked[c.class_name]) || c.slots[0];
const canMark = (s) => !s.marked && !s.not_held && !s.locked && s.computed_status !== "Upcoming";
const label = (s) => (s.not_held ? s.status : s.marked ? "Marked" : s.computed_status === "Upcoming" ? "Upcoming" : "Pending");
const tone = (s) => SESSION_STATUS[label(s)]?.tone || "neutral";
</script>
