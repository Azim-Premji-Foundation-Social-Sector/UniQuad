<template>
	<!-- OH or Class Participation: one collapsible card per group (week), a row per session with
	     attendance and participation. Marks are never shown to students. -->
	<div class="space-y-3">
		<div class="sp-card flex flex-wrap items-center justify-between gap-3 px-4 py-3">
			<h2 class="text-lg-semibold text-ink-gray-9">{{ title }}</h2>
			<div v-if="groups.length" class="grid w-full grid-cols-2 gap-2 sm:w-auto">
				<FormControl v-model="course" type="select" :options="courseOptions" aria-label="Course" />
				<FormControl v-model="week" type="select" :options="weekOptions" aria-label="Week" />
			</div>
		</div>

		<div v-if="!groups.length" class="sp-card">
			<EmptyState :icon="emptyIcon" :title="emptyTitle" :description="emptyDescription" />
		</div>
		<div v-else-if="!shown.length" class="sp-card">
			<EmptyState icon="lucide-filter-x" title="No matching weeks" description="Try a different course or week." />
		</div>

		<article v-for="g in shown" :key="g.group" class="sp-card overflow-hidden">
			<button
				type="button"
				class="flex min-h-14 w-full items-center gap-3 px-4 py-3 text-left"
				:aria-expanded="isOpen(g)"
				@click="toggle(g)"
			>
				<span class="flex size-9 shrink-0 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent">
					<span class="lucide-calendar-days size-[18px]" aria-hidden="true" />
				</span>
				<span class="min-w-0 flex-1">
					<span class="block truncate text-base-semibold text-ink-gray-9">{{ g.course_name || g.title }}</span>
					<span class="block truncate text-sm text-ink-gray-5">{{ subtitle(g) }}</span>
					<span class="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-ink-gray-6 sm:hidden">
						<span><b class="text-ink-gray-8">{{ g.attended }}</b> / {{ g.held }} attended</span>
						<span><b class="text-ink-gray-8">{{ g.participated }}</b> / {{ g.held }} participated</span>
					</span>
				</span>
				<span class="hidden shrink-0 flex-col items-end gap-0.5 text-sm text-ink-gray-6 sm:flex">
					<span><b class="text-ink-gray-8">{{ g.attended }}</b> / {{ g.held }} attended</span>
					<span><b class="text-ink-gray-8">{{ g.participated }}</b> / {{ g.held }} participated</span>
				</span>
				<span class="lucide-chevron-down size-5 shrink-0 text-ink-gray-5 transition-transform" :class="isOpen(g) ? 'rotate-180' : ''" aria-hidden="true" />
			</button>

			<ul v-if="isOpen(g)" class="divide-y divide-sp-border border-t border-sp-border">
				<li v-for="(s, i) in g.sessions" :key="i" class="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
					<div class="w-28 shrink-0">
						<div class="text-sm font-semibold text-ink-gray-9">{{ s.date_fmt }}</div>
						<div class="text-xs text-ink-gray-5">{{ s.weekday }} · {{ s.slot_label }}</div>
					</div>
					<div class="min-w-0 flex-1 text-sm text-ink-gray-7">
						<div>{{ s.time || "—" }}</div>
						<div class="truncate text-xs text-ink-gray-5">
							<template v-if="s.venue"><span class="lucide-map-pin mr-0.5 inline-block size-3 align-[-1px]" aria-hidden="true" />{{ s.venue }}</template>
							<template v-if="s.venue && s.faculty"> · </template>{{ s.faculty }}
						</div>
					</div>
					<div class="flex flex-wrap items-center gap-1.5">
						<StatusBadge :status="s.attendance" />
						<StatusBadge :status="s.participation" />
					</div>
					<Button size="sm" icon-left="lucide-eye" label="View" class="min-h-10" @click="$emit('view', { kind, group: g, session: s })" />
				</li>
			</ul>
		</article>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, FormControl } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import StatusBadge from "../common/StatusBadge.vue";

const props = defineProps({
	// "OH" | "Class Participation"
	kind: { type: String, required: true },
	title: { type: String, required: true },
	// [{ group, title, course_name, start_date_fmt, end_date_fmt, attended, participated, held,
	//    sessions: [{ date_fmt, weekday, time, venue, faculty, slot_label, attendance, participation }] }]
	groups: { type: Array, default: () => [] },
	emptyIcon: { type: String, default: "lucide-calendar" },
	emptyTitle: { type: String, default: "" },
	emptyDescription: { type: String, default: "" },
});
defineEmits(["view"]);

const course = ref("");
const week = ref("");
const unique = (list) => [...new Set(list.filter(Boolean))];
const courseOptions = computed(() => [{ label: "All Courses", value: "" }, ...unique(props.groups.map((g) => g.course_name)).sort().map((c) => ({ label: c, value: c }))]);
const weekOptions = computed(() => [{ label: "All Weeks", value: "" }, ...unique(props.groups.map((g) => g.title)).map((w) => ({ label: w, value: w }))]);

const shown = computed(() => props.groups.filter((g) => (!course.value || g.course_name === course.value) && (!week.value || g.title === week.value)));

// The first card starts open; a filter that leaves one card opens it
const open = ref(new Set(props.groups[0] ? [props.groups[0].group] : []));
const isOpen = (g) => open.value.has(g.group);
function toggle(g) {
	const next = new Set(open.value);
	next.has(g.group) ? next.delete(g.group) : next.add(g.group);
	open.value = next;
}
watch(shown, (list) => {
	if (list.length === 1 && !isOpen(list[0])) toggle(list[0]);
});

function subtitle(g) {
	let out = g.title;
	if (g.start_date_fmt) {
		out += ` · ${g.start_date_fmt}`;
		if (g.end_date_fmt && g.end_date_fmt !== g.start_date_fmt) out += ` to ${g.end_date_fmt}`;
	}
	return out;
}
</script>
