<template>
	<!-- Course details: figures, next session, pending attendance and the enrolled students
	     (loaded when opened, for this class only) -->
	<Dialog :open="!!course" :title="course?.label || 'Course details'" size="2xl" @update:open="(v) => !v && $emit('close')">
		<template v-if="course">
			<div class="space-y-4">
				<div class="flex flex-wrap items-center gap-2 text-sm text-ink-gray-6">
					<span v-if="course.programme" class="rounded-full bg-fp-accent-soft px-2.5 py-0.5 text-xs font-semibold text-fp-accent">{{ course.programme }}</span>
					<span class="font-mono text-xs">{{ course.name }}</span>
				</div>

				<Alert v-if="course.pending_sessions" theme="amber" :title="`${course.pending_sessions} session${course.pending_sessions === 1 ? '' : 's'} pending attendance`" />

				<div class="grid grid-cols-2 gap-2 sm:grid-cols-3">
					<div v-for="f in facts" :key="f.label" class="rounded-4 border border-fp-border p-3">
						<div class="flex items-center gap-1.5 text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">
							<span :class="[f.icon, 'size-3.5']" aria-hidden="true" />{{ f.label }}
						</div>
						<div class="mt-1 text-sm-semibold text-ink-gray-9">{{ f.value }}</div>
					</div>
				</div>

				<section>
					<h3 class="mb-2 text-sm-semibold text-ink-gray-9">
						Enrolled students<template v-if="students.data"> ({{ students.data.length }})</template>
					</h3>
					<div v-if="students.loading" class="space-y-2"><Skeleton v-for="i in 4" :key="i" class="h-8 w-full rounded-3" /></div>
					<ErrorMessage v-else-if="students.error" :message="errorMessage(students.error)" />
					<EmptyState v-else-if="!students.data?.length" compact icon="lucide-users" title="No students enrolled yet" />
					<div v-else class="max-h-80 overflow-y-auto rounded-4 border border-fp-border">
						<table class="w-full text-left text-sm">
							<thead class="sticky top-0 bg-surface-gray-1 text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">
								<tr><th class="w-12 px-3 py-2">#</th><th class="px-3 py-2">Name</th><th class="px-3 py-2">Student ID</th></tr>
							</thead>
							<tbody>
								<tr v-for="(s, i) in students.data" :key="s.id" class="border-t border-fp-border">
									<td class="px-3 py-2 tabular-nums text-ink-gray-5">{{ i + 1 }}</td>
									<td class="px-3 py-2 text-ink-gray-9">{{ s.name }}</td>
									<td class="px-3 py-2 font-mono text-xs text-ink-gray-7">{{ s.reg_id }}</td>
								</tr>
							</tbody>
						</table>
					</div>
				</section>
			</div>
		</template>
		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<a
					v-if="course?.lms_url"
					:href="course.lms_url"
					target="_blank"
					rel="noopener noreferrer"
					class="inline-flex h-7 items-center gap-1.5 rounded-4 border border-outline-gray-2 bg-surface-white px-2.5 text-base font-medium text-ink-gray-8 hover:bg-surface-gray-1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-fp-accent"
				>
					<span class="lucide-external-link size-3.5" aria-hidden="true" />Open in LMS
				</a>
				<Button v-if="session.menu.marks" icon-left="lucide-graduation-cap" label="Enter grades" :route="{ name: 'marks', query: { course: course?.course, academic_term: course?.academic_term } }" />
				<Button variant="solid" class="fp-btn-brand" icon-left="lucide-user-check" label="Take attendance" :route="{ name: 'attendance', query: { class_name: course?.name } }" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, watch } from "vue";
import { Alert, Button, Dialog, ErrorMessage, Skeleton } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import { facultyPortalApi } from "../../services/facultyPortal";
import { session } from "../../stores/session";
import { errorMessage } from "../../utils/notify";

const props = defineProps({
	course: { type: Object, default: null }, // a row of get_my_courses().classes, or null (closed)
});
defineEmits(["close"]);

const facts = computed(() => {
	const c = props.course || {};
	const n = c.next_session;
	return [
		{ label: "Academic year", icon: "lucide-calendar", value: c.academic_year || "—" },
		{ label: "Term", icon: "lucide-calendar-range", value: c.academic_term || "—" },
		{ label: "Students", icon: "lucide-users", value: c.student_count ?? "—" },
		{ label: "Credits", icon: "lucide-award", value: c.credits || "—" },
		{ label: "Sessions held", icon: "lucide-calendar-check", value: c.total_sessions ?? "—" },
		{ label: "Next session", icon: "lucide-calendar-clock", value: n ? `${n.date_fmt} · ${n.from_time}${n.room ? " · " + n.room : ""}` : "None scheduled" },
	];
});

// The student list of the class being shown; a reply for a class no longer shown is ignored
const students = reactive({ data: null, loading: false, error: null });
let seq = 0;
watch(
	() => props.course?.name,
	async (name) => {
		const mine = ++seq;
		Object.assign(students, { data: null, error: null, loading: !!name });
		if (!name) return;
		try {
			const rows = await facultyPortalApi.classStudents(name);
			if (mine === seq) students.data = rows;
		} catch (err) {
			if (mine === seq) students.error = err;
		} finally {
			if (mine === seq) students.loading = false;
		}
	},
);
</script>
