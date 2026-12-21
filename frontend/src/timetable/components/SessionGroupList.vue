<template>
	<!-- An hour block's sessions in the calendar's popover. Picking one shows
	     its card (SessionDetails), with the usual actions. -->
	<div class="w-[22rem] max-w-[calc(100vw-24px)]">
		<div class="flex items-start justify-between gap-2.5 px-4 pb-2.5 pt-4">
			<div class="min-w-0">
				<h2 class="text-base-semibold text-ink-gray-9">{{ sessions.length }} sessions</h2>
				<p class="mt-0.5 text-p-sm tabular-nums text-ink-gray-6">{{ when }}</p>
			</div>
			<Button
				variant="ghost"
				size="sm"
				icon="lucide-x"
				aria-label="Close sessions list"
				title="Close"
				@click="emit('close')"
			/>
		</div>
		<ul class="max-h-[min(22rem,60vh)] overflow-y-auto border-t border-outline-gray-1 py-1" :aria-label="`${sessions.length} sessions, ${when}`">
			<li v-for="s in sessions" :key="s.name">
				<button
					type="button"
					class="flex w-full items-start gap-3 px-4 py-2 text-left hover:bg-surface-gray-2 focus-visible:bg-surface-gray-2 focus-visible:outline-none"
					@click="emit('select', s)"
				>
					<span class="w-16 shrink-0 pt-px text-p-sm tabular-nums text-ink-gray-6">{{ formatTime(s.from_time) }}</span>
					<span class="min-w-0 flex-1">
						<span class="flex items-center gap-1.5">
							<span class="truncate text-p-sm font-medium" :class="s.cancelled ? 'text-ink-gray-5 line-through' : 'text-ink-gray-9'">
								{{ s.course_name || s.title }}
							</span>
							<Badge v-if="s.cancelled" label="Cancelled" theme="red" variant="subtle" size="sm" class="shrink-0" />
						</span>
						<span class="block truncate text-p-xs text-ink-gray-6">{{ detail(s) }}</span>
					</span>
					<span class="lucide-chevron-right mt-0.5 size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
				</button>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Badge, Button } from "frappe-ui";
import { formatDate, formatTime } from "../sessions.js";

const props = defineProps({
	sessions: { type: Array, required: true }, // sorted by time, then course
});
const emit = defineEmits(["select", "close"]);

const when = computed(() => {
	const first = props.sessions[0];
	if (!first) return "";
	const end = props.sessions.reduce((t, s) => (s.to_time > t ? s.to_time : t), first.to_time);
	return `${formatDate(first.date)} · ${formatTime(first.from_time)} – ${formatTime(end)}`;
});

/** "Sec A · Dr Rao · Room 101" */
function detail(s) {
	const who = s.combined ? `Combined · ${s.classes.length} classes` : s.section && `Sec ${s.section}`;
	return [who, s.faculty.join(", "), s.venue].filter(Boolean).join(" · ");
}
</script>
