<template>
	<!-- One course: badges, next session (date, time, venue, faculty), the two sessions after it -->
	<article class="sp-card p-4 sm:p-5">
		<div class="flex flex-wrap items-center gap-2 border-b border-sp-border pb-3">
			<h3 class="mr-1 min-w-0 break-words text-lg-semibold text-ink-gray-9">{{ course.course_name }}</h3>
			<span v-if="course.course_code" class="rounded-full bg-sp-accent-soft px-2.5 py-0.5 text-xs font-semibold text-sp-accent">{{ course.course_code }}</span>
			<span v-if="course.credits" class="rounded-full bg-sp-success-soft px-2.5 py-0.5 text-xs font-semibold text-sp-success">{{ plural(course.credits, "Credit") }}</span>
			<span v-if="course.course_type && course.course_type !== '—'" class="rounded-full bg-surface-gray-2 px-2.5 py-0.5 text-xs font-semibold text-ink-gray-7">{{ course.course_type }}</span>
		</div>

		<dl class="grid gap-3 pt-3 sm:grid-cols-3 sm:gap-5">
			<div class="flex gap-2.5">
				<span class="lucide-calendar mt-0.5 size-5 shrink-0 text-ink-gray-5" aria-hidden="true" />
				<div class="min-w-0">
					<dt class="text-xs text-ink-gray-5">Next session</dt>
					<dd v-if="course.next_class" class="text-base-semibold text-ink-gray-9">
						{{ course.next_class.date }}
						<span class="block text-sm font-normal text-ink-gray-6">{{ course.next_class.time }}</span>
					</dd>
					<dd v-else class="text-base-semibold text-ink-gray-9">No upcoming sessions</dd>
				</div>
			</div>
			<div class="flex gap-2.5 sm:border-l sm:border-sp-border sm:pl-5">
				<span class="lucide-map-pin mt-0.5 size-5 shrink-0 text-ink-gray-5" aria-hidden="true" />
				<div class="min-w-0">
					<dt class="text-xs text-ink-gray-5">Venue</dt>
					<dd class="break-words text-base-semibold text-ink-gray-9">{{ course.next_class ? course.next_class.room : "—" }}</dd>
				</div>
			</div>
			<div class="flex gap-2.5 sm:border-l sm:border-sp-border sm:pl-5">
				<span class="lucide-user mt-0.5 size-5 shrink-0 text-ink-gray-5" aria-hidden="true" />
				<div class="min-w-0">
					<dt class="text-xs text-ink-gray-5">Faculty</dt>
					<dd class="break-words text-base-semibold text-ink-gray-9">{{ course.next_class ? course.next_class.instructor : course.faculty }}</dd>
				</div>
			</div>
		</dl>

		<div v-if="course.upcoming_classes.length" class="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-5 border border-sp-border px-3 py-2.5">
			<div class="flex min-w-0 flex-wrap items-center gap-2">
				<span class="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-ink-gray-5">
					<span class="lucide-calendar-clock size-4 text-sp-accent" aria-hidden="true" />Upcoming sessions
				</span>
				<span
					v-for="(u, i) in course.upcoming_classes"
					:key="i"
					class="inline-flex items-center gap-1.5 rounded-full border border-sp-border px-2.5 py-1 text-sm font-semibold text-ink-gray-8"
				>
					<span class="lucide-clock size-3.5 text-sp-accent" aria-hidden="true" />{{ u.date }}
					<span class="font-normal text-ink-gray-5">{{ u.time }}</span>
				</span>
			</div>
			<RouterLink
				:to="{ name: 'timetable', query: { course: course.class_name || undefined } }"
				class="inline-flex min-h-10 items-center gap-1 rounded-full border border-sp-accent-mid px-3 text-sm font-semibold text-sp-accent hover:bg-sp-accent-soft"
			>
				View Timetable <span class="lucide-chevron-right size-4" aria-hidden="true" />
			</RouterLink>
		</div>
	</article>
</template>

<script setup>
import { RouterLink } from "vue-router";
import { plural } from "../../utils/format";

defineProps({
	// { class_name, course_code, course_name, credits, course_type, faculty,
	//   next_class: { date, time, room, instructor } | null, upcoming_classes: [{ date, time }] }
	course: { type: Object, required: true },
});
</script>
