<template>
	<!-- One exam plan of the Assessment Schedule: its courses, each opening its assessments -->
	<SectionCard :title="plan.exam_name" :description="meta" icon="lucide-calendar-range" flush>
		<template #actions>
			<StatusBadge :status="plan.status" tone="info" :icon="false" />
			<Button v-if="plan.is_published" icon-left="lucide-clipboard-check" label="View grades" :route="{ name: 'results' }" />
		</template>

		<div v-if="plan.courses.length" class="border-b border-sp-border px-4 py-3 sm:px-5">
			<TextInput v-model="query" type="search" placeholder="Search by course code or title…" :aria-label="`Search courses of ${plan.exam_name}`">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</TextInput>
		</div>

		<EmptyState v-if="!plan.courses.length" compact icon="lucide-list-todo" title="Course papers for this assessment plan have not been mapped yet." />
		<EmptyState v-else-if="!shown.length" compact icon="lucide-search-x" title="No courses match your search" />

		<ul v-else class="divide-y divide-sp-border">
			<li v-for="c in shown" :key="c.course">
				<component
					:is="c.assessments.length ? 'button' : 'div'"
					:type="c.assessments.length ? 'button' : undefined"
					class="flex min-h-[56px] w-full flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 text-left sm:px-5"
					:class="c.assessments.length ? 'cursor-pointer active:bg-surface-gray-2' : ''"
					:aria-expanded="c.assessments.length ? String(!!open[c.course]) : undefined"
					@click="c.assessments.length && toggle(c.course)"
				>
					<div class="min-w-0 flex-[1_1_220px]">
						<div class="font-semibold text-ink-gray-9">{{ c.course_name }}</div>
						<div class="text-xs text-ink-gray-5">{{ c.course_code }}</div>
					</div>
					<div class="min-w-[150px] flex-[1_1_180px] text-sm">
						<div class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Assessment date</div>
						<template v-if="c.next_assessment">
							<div class="font-semibold text-ink-gray-8">{{ c.next_assessment.date }}</div>
							<div class="text-xs text-ink-gray-5">Next: {{ c.next_assessment.label }}</div>
						</template>
						<div v-else class="text-ink-gray-5">To be announced</div>
					</div>
					<div class="flex items-center gap-2">
						<StatusBadge v-bind="attendance(c.attendance_status)" />
						<span v-if="c.assessments.length" class="inline-flex items-center gap-1 rounded-full bg-sp-accent-soft px-2.5 py-1 text-xs font-semibold text-sp-accent">
							{{ c.assessments.length }} assessment{{ c.assessments.length === 1 ? "" : "s" }}
							<span class="lucide-chevron-down size-3.5 transition-transform" :class="open[c.course] ? 'rotate-180' : ''" aria-hidden="true" />
						</span>
						<span v-else class="text-xs text-ink-gray-5">To be announced</span>
					</div>
				</component>

				<div v-if="open[c.course]" class="bg-surface-gray-1 px-4 pb-3 pt-1 sm:px-5">
					<ul class="space-y-2">
						<li v-for="(a, i) in c.assessments" :key="i" class="sp-card grid gap-2 p-3 text-sm sm:grid-cols-[1.4fr_1fr_1fr_1fr_auto] sm:items-start">
							<div>
								<div class="font-semibold text-ink-gray-9">{{ a.label }}</div>
								<div v-if="a.remarks" class="text-xs text-ink-gray-5">{{ a.remarks }}</div>
							</div>
							<Field label="Assessment date" :value="a.assessment_date" />
							<Field label="1st submission deadline" :value="a.first_deadline" strong />
							<Field label="2nd submission deadline" :value="a.second_deadline" strong />
							<div><StatusBadge :status="a.status" :tone="ASSESSMENT_TONE[a.tone] || 'neutral'" :icon="false" /></div>
						</li>
					</ul>
				</div>
			</li>
		</ul>
	</SectionCard>
</template>

<script setup>
import { computed, h, reactive, ref } from "vue";
import { Button, TextInput } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";
import { formatDate } from "../../utils/format";
import { ASSESSMENT_TONE } from "../../utils/exams";

const props = defineProps({
	// { exam_name, term, status, is_published, published_on, course_count,
	//   courses: [{course, course_code, course_name, attendance_status, next_assessment, assessments: [...]}] }
	plan: { type: Object, required: true },
});

const meta = computed(() => {
	const n = props.plan.course_count;
	return [
		props.plan.term,
		`${n} course paper${n === 1 ? "" : "s"}`,
		props.plan.published_on ? `Grades published ${formatDate(props.plan.published_on)}` : "",
	]
		.filter(Boolean)
		.join(" · ");
});

const query = ref("");
const shown = computed(() => {
	const q = query.value.trim().toLowerCase();
	return q ? props.plan.courses.filter((c) => `${c.course_name} ${c.course_code}`.toLowerCase().includes(q)) : props.plan.courses;
});

const open = reactive({});
const toggle = (course) => (open[course] = !open[course]);

function attendance(status) {
	if (["Present", "Eligible"].includes(status)) return { status, tone: "success" };
	if (["Detained", "Absent", "Low Attendance"].includes(status)) return { status, tone: "danger" };
	return { status: "Pending", tone: "neutral" };
}

// A labelled value inside an assessment row ("—" when empty)
const Field = (p) =>
	h("div", [
		h("div", { class: "text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5" }, p.label),
		h("div", { class: p.value ? (p.strong ? "font-semibold text-ink-gray-8" : "text-ink-gray-8") : "text-ink-gray-4" }, p.value || "—"),
	]);
Field.props = ["label", "value", "strong"];
</script>
