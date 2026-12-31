<template>
	<!-- Student Portal Settings links (addresses already checked on the server); unset ones hidden -->
	<SectionCard v-if="links.length" title="Important Links" icon="lucide-link">
		<div class="grid gap-2.5 md:grid-cols-3">
			<a
				v-for="l in links"
				:key="l.key"
				:href="l.href"
				target="_blank"
				rel="noopener noreferrer"
				class="flex min-h-12 items-center gap-3 rounded-5 border border-sp-border px-3.5 py-3 text-ink-gray-9 transition-colors hover:border-sp-accent-mid active:bg-surface-gray-1"
			>
				<span :class="[l.icon, 'size-5 shrink-0 text-sp-accent']" aria-hidden="true" />
				<span class="min-w-0 flex-1 truncate text-sm-semibold">{{ l.label }}</span>
				<span class="lucide-external-link size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
			</a>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import SectionCard from "../common/SectionCard.vue";

const props = defineProps({
	// session.settings
	settings: { type: Object, default: () => ({}) },
});

const links = computed(() =>
	[
		{ key: "academic_calendar", label: "Academic Calendar", icon: "lucide-calendar-range" },
		{ key: "student_handbook", label: "Student Handbook", icon: "lucide-book-open" },
		{ key: "examination_guidelines", label: "Assessment Guidelines", icon: "lucide-file-text" },
	]
		.map((l) => ({ ...l, href: props.settings[l.key] || "" }))
		.filter((l) => l.href),
);
</script>
