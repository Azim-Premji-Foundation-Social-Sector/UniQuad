<template>
	<!-- Quick Actions (Faculty Portal Settings > Quick Actions Panel) -->
	<SectionCard title="Quick Actions" icon="lucide-zap">
		<div class="grid grid-cols-1 gap-2.5 min-[420px]:grid-cols-2 lg:grid-cols-4">
			<RouterLink
				v-for="a in actions"
				:key="a.route"
				:to="{ name: a.route }"
				class="flex items-center gap-3 rounded-5 border border-fp-border p-3 transition-colors hover:border-fp-accent-mid hover:bg-fp-accent-soft"
			>
				<span class="flex size-10 shrink-0 items-center justify-center rounded-4 bg-fp-accent text-fp-on-accent">
					<span :class="[a.icon, 'size-5']" aria-hidden="true" />
				</span>
				<span class="min-w-0">
					<span class="block text-sm-semibold text-ink-gray-9">{{ a.title }}</span>
					<span class="block truncate text-xs text-ink-gray-5">{{ a.sub }}</span>
				</span>
			</RouterLink>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import SectionCard from "../common/SectionCard.vue";
import { session } from "../../stores/session";

const ALL = [
	{ key: "attendance", route: "attendance", icon: "lucide-user-check", title: "Take Attendance", sub: "Mark today's session" },
	{ key: "my_classes", route: "my-classes", icon: "lucide-book-open", title: "My Courses", sub: "View your classes" },
	{ key: "marks", route: "marks", icon: "lucide-graduation-cap", title: "Grades", sub: "Enter or update grades" },
	{ key: "venue_booking", route: "venue-booking", icon: "lucide-door-open", title: "Venue Booking", sub: "Book a room or venue" },
];
const actions = computed(() => ALL.filter((a) => session.menu[a.key]));
</script>
