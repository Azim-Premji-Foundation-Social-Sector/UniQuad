<template>
	<!-- Key figures (Faculty Portal Settings > Class Statistics Panel). Each opens its drill-down. -->
	<div class="grid grid-cols-1 fp-gap min-[420px]:grid-cols-2 lg:grid-cols-3">
		<button
			v-for="t in tiles"
			:key="t.kind"
			type="button"
			class="fp-stat-card fp-card group relative flex items-start gap-3.5 p-4 text-left transition-shadow hover:border-fp-accent-mid hover:shadow-md sm:p-5"
			:aria-label="`${t.label}: ${t.value}. Show details`"
			@click="$emit('drill', t.kind)"
		>
			<span class="flex size-12 shrink-0 items-center justify-center rounded-5 bg-fp-accent text-fp-on-accent">
				<span :class="[t.icon, 'size-6']" aria-hidden="true" />
			</span>
			<span class="min-w-0 flex-1">
				<span class="block text-3xl-bold leading-tight tabular-nums text-ink-gray-9">{{ t.value }}</span>
				<span class="mt-0.5 block text-sm-medium text-ink-gray-6">{{ t.label }}</span>
				<span class="mt-1 flex items-center gap-1 text-xs" :class="t.subClass">
					<span :class="[t.subIcon, 'size-3.5']" aria-hidden="true" />{{ t.sub }}
				</span>
			</span>
			<span class="absolute right-3 top-3 rounded-full bg-fp-accent-soft px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-fp-accent opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
				Details
			</span>
		</button>
	</div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
	// { courses, students, attendance_tasks }
	kpis: { type: Object, required: true },
});
defineEmits(["drill"]);

const more = { sub: "More", subIcon: "lucide-external-link", subClass: "text-ink-gray-5 group-hover:text-fp-accent" };
const tiles = computed(() => {
	const tasks = props.kpis.attendance_tasks || 0;
	return [
		{ kind: "subjects", icon: "lucide-book-open", label: "Courses", value: props.kpis.courses ?? 0, ...more },
		{ kind: "students", icon: "lucide-users", label: "Students", value: props.kpis.students ?? 0, ...more },
		{
			kind: "pending_attendance",
			icon: "lucide-clipboard-clock",
			label: "Attendance Tasks",
			value: tasks,
			sub: tasks ? "Action needed" : "All clear",
			subIcon: tasks ? "lucide-triangle-alert" : "lucide-circle-check",
			subClass: tasks ? "text-fp-danger font-semibold" : "text-fp-success",
		},
	];
});
</script>
