<template>
	<!-- Pending Tasks (Faculty Portal Settings > Pending Evaluations Panel): each opens the
	     Attendance page filtered to that task. Same counts as the bell and the sidebar pill. -->
	<SectionCard title="Pending Tasks" icon="lucide-list-todo">
		<template #actions>
			<RouterLink :to="{ name: 'attendance', query: { pending: 'all' } }" class="text-sm-medium text-fp-accent hover:underline">View all →</RouterLink>
		</template>
		<div class="grid grid-cols-[repeat(auto-fill,minmax(min(100%,280px),1fr))] gap-2.5">
			<RouterLink
				v-for="t in TASKS"
				:key="t.key"
				:to="{ name: 'attendance', query: { tab: t.tab, pending: t.key } }"
				class="flex items-center gap-3 rounded-5 border border-fp-border p-3 transition-colors hover:border-fp-accent-mid hover:bg-fp-accent-soft"
				:class="counts[t.key] ? '' : 'opacity-75'"
			>
				<span class="flex size-10 shrink-0 items-center justify-center rounded-4 bg-fp-accent-soft text-fp-accent">
					<span :class="[t.icon, 'size-5']" aria-hidden="true" />
				</span>
				<span class="min-w-0 flex-1">
					<span class="block text-sm-semibold text-ink-gray-9">{{ t.title }}</span>
					<span class="line-clamp-2 block text-xs text-ink-gray-5">{{ counts[t.key] ? t.sub : "All caught up" }}</span>
				</span>
				<span v-if="counts[t.key]" class="flex shrink-0 items-center gap-0.5 rounded-full bg-fp-accent px-2.5 py-0.5 text-xs-semibold text-fp-on-accent">
					{{ counts[t.key] }}<span class="lucide-chevron-right size-3.5" aria-hidden="true" />
				</span>
				<span v-else class="lucide-circle-check size-5 shrink-0 text-fp-success" aria-label="All caught up" />
			</RouterLink>
		</div>
	</SectionCard>
</template>

<script setup>
import SectionCard from "../common/SectionCard.vue";

defineProps({
	// { course_att, cp_att, cp_grade, oh_att, oh_grade }
	counts: { type: Object, required: true },
});

const TASKS = [
	{ key: "course_att", tab: "att", icon: "lucide-calendar-check-2", title: "Course Attendance", sub: "Mark attendance for completed sessions" },
	{ key: "cp_att", tab: "cp", icon: "lucide-users", title: "Class Participation Attendance", sub: "Record who participated in class" },
	{ key: "oh_att", tab: "oh", icon: "lucide-user-check", title: "Office Hours Attendance", sub: "Mark attendance for Office Hours sessions" },
	{ key: "cp_grade", tab: "cp", icon: "lucide-star", title: "Class Participation Grade", sub: "Enter or update participation grades" },
	{ key: "oh_grade", tab: "oh", icon: "lucide-file-pen-line", title: "Office Hours Grading", sub: "Enter or update grades for Office Hours" },
];
</script>
