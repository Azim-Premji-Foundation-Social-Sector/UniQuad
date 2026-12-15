<template>
	<!-- One course as a card: badges, title, faculty, the next session, the sessions after it,
	     and a link to the course's timetable pinned to the bottom so cards in a row line up -->
	<article class="sp-card flex h-full flex-col gap-4 p-4 sm:p-5">
		<header class="flex flex-col gap-2">
			<div class="flex flex-wrap items-center gap-1.5">
				<span v-if="course.course_code" class="rounded-full bg-sp-accent-soft px-2.5 py-0.5 text-xs font-semibold text-sp-accent">{{ course.course_code }}</span>
				<span v-if="course.credits" class="rounded-full bg-surface-gray-2 px-2.5 py-0.5 text-xs font-semibold text-ink-gray-7">{{ plural(course.credits, "Credit") }}</span>
				<span v-if="course.course_type && course.course_type !== '—'" class="rounded-full bg-surface-gray-2 px-2.5 py-0.5 text-xs font-semibold text-ink-gray-7">{{ course.course_type }}</span>
			</div>
			<h3 class="line-clamp-2 break-words text-lg-semibold text-ink-gray-9" :title="course.course_name">{{ course.course_name }}</h3>
			<p v-if="faculty" class="flex min-w-0 items-center gap-1.5 text-sm text-ink-gray-6">
				<span class="lucide-user size-4 shrink-0" aria-hidden="true" />
				<span class="sr-only">Faculty:</span>
				<span class="truncate">{{ faculty }}</span>
			</p>
		</header>

		<!-- Next session -->
		<div class="flex gap-3 rounded-5 bg-surface-gray-1 p-3">
			<span class="flex size-9 shrink-0 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent">
				<span class="lucide-calendar size-4" aria-hidden="true" />
			</span>
			<dl class="min-w-0">
				<dt class="text-xs font-semibold uppercase tracking-wide text-ink-gray-5">Next session</dt>
				<template v-if="course.next_class">
					<dd class="text-base-semibold text-ink-gray-9">{{ course.next_class.date }}</dd>
					<dd class="flex flex-wrap items-center gap-x-2 text-sm text-ink-gray-7">
						<span class="tabular-nums">{{ course.next_class.time }}</span>
						<span v-if="course.next_class.room" class="inline-flex min-w-0 items-center gap-1">
							<span class="lucide-map-pin size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" />
							<span class="sr-only">Venue:</span>{{ course.next_class.room }}
						</span>
					</dd>
				</template>
				<dd v-else class="text-sm text-ink-gray-6">No upcoming sessions</dd>
			</dl>
		</div>

		<!-- The sessions after the next one -->
		<div v-if="course.upcoming_classes.length" class="flex flex-col gap-1.5">
			<h4 class="text-xs font-semibold uppercase tracking-wide text-ink-gray-5">Upcoming sessions</h4>
			<ul class="flex flex-col gap-1">
				<li v-for="(u, i) in course.upcoming_classes" :key="i" class="flex items-center justify-between gap-3 text-sm">
					<span class="font-semibold text-ink-gray-8">{{ u.date }}</span>
					<span class="tabular-nums text-ink-gray-6">{{ u.time }}</span>
				</li>
			</ul>
		</div>

		<footer v-if="timetableOn" class="mt-auto flex justify-end border-t border-sp-border pt-3">
			<RouterLink
				:to="{ name: 'timetable', query: { course: course.class_name || undefined } }"
				class="inline-flex min-h-10 items-center gap-1 rounded-full px-3 text-sm font-semibold text-sp-accent hover:bg-sp-accent-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-sp-accent"
				:aria-label="`View timetable for ${course.course_name}`"
			>
				View Timetable <span class="lucide-chevron-right size-4" aria-hidden="true" />
			</RouterLink>
		</footer>
	</article>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { session } from "../../stores/session";
import { plural } from "../../utils/format";

const props = defineProps({
	// { class_name, course_code, course_name, credits, course_type, faculty,
	//   next_class: { date, time, room, instructor } | null, upcoming_classes: [{ date, time }] }
	course: { type: Object, required: true },
});

const faculty = computed(() => (props.course.next_class ? props.course.next_class.instructor : props.course.faculty));
const timetableOn = computed(() => session.menu?.timetable !== false);
</script>
