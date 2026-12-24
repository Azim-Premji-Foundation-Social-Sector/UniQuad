<template>
	<!-- Sessions to act on, by date, each with a checkbox. Locked sessions
	     (attendance taken; cancelled too with lockCancelled) show why and
	     cannot be picked. The #row slot adds
	     per-row controls; statusOf(session) adds a live status chip. -->
	<div class="flex flex-col gap-3">
		<div v-if="!readonly" class="flex flex-wrap items-center justify-between gap-2">
			<Checkbox
				:model-value="allPicked"
				:indeterminate="somePicked"
				:disabled="disabled || !pickable.length"
				:label="`Select all (${picked.size} of ${pickable.length})`"
				@update:model-value="pickAll"
			/>
			<TextInput
				v-model="query"
				type="search"
				size="sm"
				placeholder="Find course, section, faculty, venue"
				aria-label="Find sessions"
				class="w-full sm:w-72"
			>
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</TextInput>
		</div>

		<div v-if="!shown.length" class="rounded-lg border border-dashed border-outline-gray-2 px-4 py-8 text-center text-p-sm text-ink-gray-6" role="status">
			No session matches “{{ query }}”.
		</div>

		<section v-for="day in days" :key="day.date" class="overflow-hidden rounded-lg border border-outline-gray-2" :aria-label="formatDay(day.date)">
			<header class="flex items-center justify-between gap-2 border-b border-outline-gray-1 bg-surface-gray-1 px-3 py-1.5">
				<h3 class="text-p-sm font-semibold text-ink-gray-8">{{ formatDay(day.date) }}</h3>
				<span class="text-p-xs tabular-nums text-ink-gray-6">{{ day.sessions.length }} {{ day.sessions.length === 1 ? "session" : "sessions" }}</span>
			</header>
			<ul class="divide-y divide-outline-gray-1">
				<li
					v-for="s in day.sessions"
					:key="s.name"
					class="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2"
					:class="{ 'bg-surface-gray-1': isLocked(s) }"
				>
					<Checkbox
						v-if="!readonly"
						:model-value="picked.has(s.name)"
						:disabled="disabled || isLocked(s)"
						:aria-label="`Select ${s.course_name || s.title}, ${formatTime(s.from_time)}`"
						@update:model-value="(v) => pick(s.name, v)"
					/>
					<span class="w-[8.5rem] shrink-0 text-p-sm tabular-nums text-ink-gray-7">
						{{ formatTime(s.from_time) }} – {{ formatTime(s.to_time) }}
					</span>
					<span class="min-w-[12rem] flex-1">
						<span class="flex flex-wrap items-center gap-1.5">
							<span class="text-p-sm font-medium" :class="s.cancelled ? 'text-ink-gray-5 line-through' : 'text-ink-gray-9'">
								{{ s.course_name || s.title }}
							</span>
							<Tooltip v-if="s.cancelled" :text="lockCancelled ? 'A cancelled session cannot be moved' : ''" :disabled="!lockCancelled">
								<Badge label="Cancelled" theme="orange" variant="subtle" size="sm" />
							</Tooltip>
							<Tooltip v-if="s.locked" text="Attendance was taken in this session, so it is kept">
								<Badge label="Attendance taken" theme="gray" variant="subtle" size="sm">
									<template #prefix><span class="lucide-lock size-3" aria-hidden="true" /></template>
								</Badge>
							</Tooltip>
						</span>
						<span class="block text-p-xs text-ink-gray-6">{{ sessionDetail(s) }}</span>
					</span>
					<slot name="row" :session="s" :picked="picked.has(s.name)" />
					<template v-if="statusOf && statusOf(s)">
						<span class="flex min-w-0 basis-full items-center gap-1.5 text-p-xs sm:basis-auto"
							:class="[TONES[statusOf(s).tone], readonly ? '' : 'pl-7 sm:pl-0']">
							<span :class="[statusOf(s).icon, 'size-3.5 shrink-0', { 'animate-spin': statusOf(s).spin }]" aria-hidden="true" />
							<span>{{ statusOf(s).label }}</span>
						</span>
					</template>
				</li>
			</ul>
		</section>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Badge, Checkbox, TextInput, Tooltip } from "frappe-ui";
import { formatDay, formatTime, sessionDetail } from "../sessions.js";

const props = defineProps({
	sessions: { type: Array, required: true },
	modelValue: { type: Set, required: true }, // picked names
	disabled: { type: Boolean, default: false },
	readonly: { type: Boolean, default: false }, // a plain list: no checkboxes or search
	statusOf: { type: Function, default: null }, // session -> { tone, label, icon, spin } | null
	lockCancelled: { type: Boolean, default: false }, // cancelled sessions cannot be picked
});
const emit = defineEmits(["update:modelValue"]);

const TONES = { gray: "text-ink-gray-6", green: "text-ink-green-7", amber: "text-ink-amber-7", red: "text-ink-red-7", blue: "text-ink-blue-7" };

const query = ref("");
const picked = computed(() => props.modelValue);
const isLocked = (s) => s.locked || (props.lockCancelled && s.cancelled);
const pickable = computed(() => props.sessions.filter((s) => !isLocked(s)));
const allPicked = computed(() => pickable.value.length > 0 && pickable.value.every((s) => picked.value.has(s.name)));
const somePicked = computed(() => picked.value.size > 0 && !allPicked.value);

const shown = computed(() => {
	const q = query.value.trim().toLowerCase();
	if (!q) return props.sessions;
	return props.sessions.filter((s) =>
		[s.course_name, s.title, s.section, s.venue, s.programme, ...s.faculty].some((v) => String(v || "").toLowerCase().includes(q)),
	);
});
const days = computed(() => {
	const out = new Map();
	for (const s of shown.value) {
		if (!out.has(s.date)) out.set(s.date, { date: s.date, sessions: [] });
		out.get(s.date).sessions.push(s);
	}
	return [...out.values()];
});

function pick(name, on) {
	const next = new Set(picked.value);
	if (on) next.add(name);
	else next.delete(name);
	emit("update:modelValue", next);
}

/** Select or clear every session the search shows (all of them without a search). */
function pickAll(on) {
	const next = new Set(picked.value);
	for (const s of shown.value) {
		if (isLocked(s)) continue;
		if (on) next.add(s.name);
		else next.delete(s.name);
	}
	emit("update:modelValue", next);
}
</script>
