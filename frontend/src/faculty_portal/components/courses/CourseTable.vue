<template>
	<!-- List view: a table on wide screens (Academic year, Credits from 1280px); it scrolls inside its own box on narrow ones -->
	<div class="fp-card fp-scroll-x">
		<table class="w-full min-w-[640px] text-left text-sm xl:min-w-[820px]">
			<thead class="bg-surface-gray-1 text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">
				<tr>
					<th class="px-4 py-2.5">Course</th>
					<th class="px-3 py-2.5">Term</th>
					<th class="hidden px-3 py-2.5 xl:table-cell">Academic year</th>
					<th class="px-3 py-2.5 text-right">Students</th>
					<th class="hidden px-3 py-2.5 text-right xl:table-cell">Credits</th>
					<th class="px-3 py-2.5 text-right">Sessions</th>
					<th class="px-3 py-2.5">Status</th>
					<th class="px-4 py-2.5 text-right">Actions</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="c in rows" :key="c.name" class="border-t border-fp-border hover:bg-surface-gray-1">
					<td class="px-4 py-2.5">
						<div class="font-medium text-ink-gray-9">
							<a v-if="lmsUrl" :href="lmsUrl" target="_blank" rel="noopener" class="hover:underline" title="Open in LMS">
								{{ c.label }} <span class="lucide-external-link inline size-3.5 align-[-2px] text-ink-gray-5" aria-hidden="true" />
							</a>
							<template v-else>{{ c.label }}</template>
						</div>
						<div class="font-mono text-xs text-ink-gray-5">{{ c.name }}<template v-if="c.programme"> · {{ c.programme }}</template></div>
					</td>
					<td class="px-3 py-2.5 text-ink-gray-7">{{ c.academic_term || "—" }}</td>
					<td class="hidden px-3 py-2.5 text-ink-gray-7 xl:table-cell">{{ c.academic_year || "—" }}</td>
					<td class="px-3 py-2.5 text-right tabular-nums">{{ c.student_count }}</td>
					<td class="hidden px-3 py-2.5 text-right tabular-nums xl:table-cell">{{ c.credits || "—" }}</td>
					<td class="px-3 py-2.5 text-right tabular-nums">{{ c.total_sessions }}</td>
					<td class="px-3 py-2.5"><StatusBadge :status="c.status" :tone="c.status === 'Active' ? 'success' : 'neutral'" /></td>
					<td class="px-4 py-2.5">
						<div class="flex justify-end gap-1">
							<Button size="sm" variant="ghost" icon="lucide-user-check" aria-label="Attendance" title="Attendance" :route="{ name: 'attendance', query: { class_name: c.name } }" />
							<Button v-if="session.menu.marks" size="sm" variant="ghost" icon="lucide-graduation-cap" aria-label="Grades" title="Grades" :route="{ name: 'marks', query: { course: c.course, academic_term: c.academic_term } }" />
							<Button size="sm" variant="ghost" icon="lucide-info" aria-label="Details" title="Details" @click="$emit('details', c)" />
						</div>
					</td>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import { session } from "../../stores/session";

defineProps({
	rows: { type: Array, required: true }, // get_my_courses().classes
});
defineEmits(["details"]);

// Enable LMS Navigation + LMS URL: the course title opens the LMS (as on the grid's cards)
const lmsUrl = computed(() => (session.settings.enable_lms_navigation && session.settings.lms_url) || "");
</script>
