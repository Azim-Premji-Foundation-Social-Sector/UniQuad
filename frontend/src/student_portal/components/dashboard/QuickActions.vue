<template>
	<!-- Shortcuts to the pages that are switched on (Student Portal Settings > Quick Actions) -->
	<SectionCard v-if="actions.length" title="Quick Actions" icon="lucide-zap">
		<div class="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-[repeat(auto-fill,minmax(13rem,1fr))]">
			<RouterLink
				v-for="a in actions"
				:key="a.route"
				:to="{ name: a.route }"
				class="flex min-h-14 items-center gap-3 rounded-5 border border-sp-border px-3 py-2.5 transition-colors hover:border-sp-accent-mid active:bg-surface-gray-1"
			>
				<span class="flex size-9 shrink-0 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent">
					<span :class="[a.icon, 'size-[18px]']" aria-hidden="true" />
				</span>
				<span class="min-w-0 flex-1">
					<span class="block truncate text-sm-semibold text-ink-gray-9">{{ a.label }}</span>
					<span class="block truncate text-xs text-ink-gray-5">{{ a.sub }}</span>
				</span>
				<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
			</RouterLink>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import SectionCard from "../common/SectionCard.vue";

const props = defineProps({
	// session.menu: page key -> on/off
	menu: { type: Object, default: () => ({}) },
});

// Same four as the old dashboard
const ALL = [
	{ key: "attendance", route: "attendance", label: "Attendance", sub: "View your attendance", icon: "lucide-calendar-check" },
	{ key: "results", route: "results", label: "Grades", sub: "View marks and grades", icon: "lucide-award" },
	{ key: "courses", route: "courses", label: "Course Materials", sub: "Access learning resources", icon: "lucide-file-text" },
	{ key: "fees", route: "fees", label: "Fees & Payments", sub: "View and pay fees", icon: "lucide-credit-card" },
];
const actions = computed(() => ALL.filter((a) => props.menu[a.key]));
</script>
