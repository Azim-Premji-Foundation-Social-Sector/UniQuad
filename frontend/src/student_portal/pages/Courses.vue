<template>
	<div class="space-y-4">
		<PageHeader title="Courses">
			<template v-if="allCourses.length" #actions>
				<span class="rounded-full bg-surface-gray-2 px-3 py-1 text-xs font-semibold text-ink-gray-7">
					{{ plural(allCourses.length, "course") }}
				</span>
			</template>
		</PageHeader>
		<PageSkeleton v-if="page.loading && !data" :blocks="['cards-6']" what="your courses" />
		<LoadError v-else-if="page.error && !data" what="your courses" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<div v-if="!allCourses.length" class="sp-card">
				<EmptyState
					icon="lucide-book-open"
					title="No courses found"
					description="No classes are linked to your cohort yet. Please contact the Registrar's Office if this seems incorrect."
				/>
			</div>

			<template v-else>
				<!-- All enrolled courses flow in one responsive grid across terms/years so single-course sections don't leave empty row gaps -->
				<ul class="grid grid-cols-[repeat(auto-fill,minmax(min(100%,18rem),1fr))] gap-4" role="list" aria-label="Enrolled courses">
					<li v-for="entry in visibleCourses" :key="entry.key" class="min-w-0">
						<CourseCard :course="entry.course" />
					</li>
				</ul>

				<nav
					v-if="totalPages > 1"
					class="sp-card flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm text-ink-gray-6 sm:px-5"
					aria-label="Courses pagination"
				>
					<span class="text-xs sm:text-sm" aria-live="polite">
						Showing <strong class="text-ink-gray-9">{{ rangeStart }}–{{ rangeEnd }}</strong> of
						<strong class="text-ink-gray-9">{{ allCourses.length }}</strong> courses
					</span>
					<div class="flex flex-wrap items-center gap-1">
						<Button
							size="sm"
							variant="ghost"
							icon="lucide-chevron-left"
							aria-label="Previous page"
							:disabled="pageNo <= 1"
							@click="goToPage(pageNo - 1)"
						/>
						<template v-for="p in pageList" :key="p.key">
							<span v-if="!p.n" class="select-none px-1.5 text-xs text-ink-gray-5" aria-hidden="true">{{ p.label }}</span>
							<Button
								v-else
								size="sm"
								:variant="p.n === pageNo ? 'solid' : 'ghost'"
								:class="p.n === pageNo ? 'sp-btn-brand' : ''"
								:aria-label="`Page ${p.label}`"
								:aria-current="p.n === pageNo ? 'page' : undefined"
								@click="goToPage(p.n)"
							>
								{{ p.label }}
							</Button>
						</template>
						<Button
							size="sm"
							variant="ghost"
							icon="lucide-chevron-right"
							aria-label="Next page"
							:disabled="pageNo >= totalPages"
							@click="goToPage(pageNo + 1)"
						/>
					</div>
				</nav>

				<div class="sp-card flex flex-wrap items-center justify-between gap-4 p-5">
					<div class="flex items-start gap-4">
						<span class="flex size-12 shrink-0 items-center justify-center rounded-4 bg-sp-accent-soft text-sp-accent">
							<span class="lucide-calendar size-6" aria-hidden="true" />
						</span>
						<div>
							<h3 class="text-lg-semibold text-ink-gray-9">Want to see your full schedule?</h3>
							<p class="text-p-sm text-ink-gray-5">View your complete timetable with all courses and sessions.</p>
						</div>
					</div>
					<Button variant="solid" class="sp-btn-brand" size="md" icon-left="lucide-calendar" label="View Timetable" :route="{ name: 'timetable' }" />
				</div>
			</template>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import CourseCard from "../components/courses/CourseCard.vue";
import { academicsApi } from "../services/academics";
import { plural } from "../utils/format";

const PAGE_SIZE = 6;

const route = useRoute();
const router = useRouter();
const page = academicsApi.courses();
const data = computed(() => page.data);

const allCourses = computed(() =>
	(data.value?.sections || []).flatMap((s) =>
		(s.courses || []).map((c, idx) => ({
			key: `${s.key}:${c.class_name || c.course || c.course_name}:${idx}`,
			course: c,
		})),
	),
);

const totalPages = computed(() => Math.max(1, Math.ceil(allCourses.value.length / PAGE_SIZE)));
const pageNo = computed(() => {
	const raw = Number.parseInt(route.query.page, 10);
	if (!Number.isFinite(raw) || raw < 1) return 1;
	return Math.min(raw, totalPages.value);
});

const visibleCourses = computed(() => {
	const start = (pageNo.value - 1) * PAGE_SIZE;
	return allCourses.value.slice(start, start + PAGE_SIZE);
});
const rangeStart = computed(() => (allCourses.value.length ? (pageNo.value - 1) * PAGE_SIZE + 1 : 0));
const rangeEnd = computed(() => Math.min(pageNo.value * PAGE_SIZE, allCourses.value.length));

const pageList = computed(() => {
	const n = totalPages.value;
	const cur = pageNo.value;
	const want = new Set([1, n, cur - 1, cur, cur + 1].filter((p) => p >= 1 && p <= n));
	const out = [];
	let prev = 0;
	for (const p of [...want].sort((a, b) => a - b)) {
		if (p - prev > 1) out.push({ key: `gap${p}`, label: "…", n: 0 });
		out.push({ key: p, label: String(p), n: p });
		prev = p;
	}
	return out;
});

function goToPage(n) {
	const target = Math.min(Math.max(1, n), totalPages.value);
	if (target === pageNo.value) return;
	const query = { ...route.query };
	if (target <= 1) delete query.page;
	else query.page = String(target);
	router.push({ query });
	if (typeof window !== "undefined") {
		const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
		window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
	}
}
</script>
