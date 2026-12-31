<template>
	<!-- One course as a card. Every block keeps the same height whatever the data
	     (2-line title, 1-line faculty, 3-line next session, 2 upcoming rows), so cards
	     in a row line up and long text is cut with an ellipsis instead of growing the card -->
	<article class="sp-card flex h-full flex-col gap-4 p-5">
		<header class="flex flex-col gap-2">
			<div class="flex min-w-0 items-center gap-1.5">
				<span v-if="course.course_code" class="max-w-[50%] shrink-0 truncate rounded-full bg-sp-accent-soft px-2.5 py-0.5 text-xs font-semibold text-sp-accent">{{ course.course_code }}</span>
				<span v-if="course.credits" class="shrink-0 rounded-full bg-surface-gray-2 px-2.5 py-0.5 text-xs font-semibold text-ink-gray-7">{{ plural(course.credits, "Credit") }}</span>
				<span v-if="hasType" class="min-w-0 truncate rounded-full bg-surface-gray-2 px-2.5 py-0.5 text-xs font-semibold text-ink-gray-7" :title="course.course_type">{{ course.course_type }}</span>
			</div>
			<!-- Two lines are reserved even for a short title -->
			<h3 class="line-clamp-2 min-h-[2lh] break-words text-lg-semibold leading-snug text-ink-gray-9" :title="course.course_name">{{ course.course_name }}</h3>
			<p class="flex min-w-0 items-center gap-1.5 text-sm text-ink-gray-6">
				<span class="lucide-user size-4 shrink-0" aria-hidden="true" />
				<span class="sr-only">Faculty:</span>
				<span class="truncate" :title="faculty || undefined">{{ faculty || "Faculty not assigned" }}</span>
			</p>
		</header>

		<!-- Next session -->
		<div class="flex gap-3 rounded-5 bg-surface-gray-1 p-3.5">
			<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent">
				<span class="lucide-calendar size-4" aria-hidden="true" />
			</span>
			<dl class="flex min-h-[5.25rem] min-w-0 flex-1 flex-col gap-0.5">
				<dt class="text-[11px] font-semibold uppercase tracking-wide text-ink-gray-5">Next session</dt>
				<template v-if="course.next_class">
					<dd class="truncate text-sm font-semibold text-ink-gray-9">{{ course.next_class.date }}</dd>
					<dd class="truncate text-[13px] tabular-nums text-ink-gray-7">{{ course.next_class.time }}</dd>
					<dd class="flex min-w-0 items-center gap-1 text-[13px] text-ink-gray-7">
						<span class="lucide-map-pin size-3.5 shrink-0 text-ink-gray-5" aria-hidden="true" />
						<span class="sr-only">Venue:</span>
						<span class="truncate" :title="course.next_class.room || undefined">{{ course.next_class.room || "Venue not set" }}</span>
					</dd>
				</template>
				<dd v-else class="flex flex-1 items-center text-[13px] text-ink-gray-6">No upcoming sessions</dd>
			</dl>
		</div>

		<!-- The sessions after the next one; room for two rows is always kept -->
		<div class="flex flex-col gap-1.5">
			<h4 class="text-[11px] font-semibold uppercase tracking-wide text-ink-gray-5">Upcoming sessions</h4>
			<ul v-if="course.upcoming_classes.length" class="flex min-h-11 flex-col gap-1">
				<li v-for="(u, i) in course.upcoming_classes" :key="i" class="flex items-center justify-between gap-3 text-[13px]">
					<span class="shrink-0 font-semibold text-ink-gray-8">{{ u.date }}</span>
					<span class="truncate tabular-nums text-ink-gray-6">{{ u.time }}</span>
				</li>
			</ul>
			<p v-else class="min-h-11 text-[13px] text-ink-gray-5">Nothing else scheduled yet</p>
		</div>

		<footer v-if="timetableOn || lmsUrl" class="-mx-1 mt-auto flex items-center justify-between gap-2 border-t border-sp-border pt-3">
			<a
				v-if="lmsUrl"
				:href="lmsUrl"
				target="_blank"
				rel="noopener noreferrer"
				class="inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-full px-3 text-sm font-semibold text-sp-accent hover:bg-sp-accent-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-sp-accent"
				title="Open in LMS"
				:aria-label="`Open ${course.course_name} in LMS`"
			>
				<span class="lucide-external-link size-4 shrink-0" aria-hidden="true" />
				LMS
			</a>
			<RouterLink
				v-if="timetableOn"
				:to="{ name: 'timetable', query: { course: course.class_name || undefined } }"
				class="ml-auto inline-flex min-h-9 shrink-0 items-center gap-1 rounded-full px-3 text-sm font-semibold text-sp-accent hover:bg-sp-accent-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-sp-accent"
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

// "—" is the API's placeholder for an unassigned faculty
const faculty = computed(() => {
	const name = props.course.next_class?.instructor || props.course.faculty;
	return name && name !== "—" ? name : "";
});
const hasType = computed(() => props.course.course_type && props.course.course_type !== "—");
const timetableOn = computed(() => session.menu?.timetable !== false);
const lmsUrl = computed(() => props.course.lms_url || "");
</script>
