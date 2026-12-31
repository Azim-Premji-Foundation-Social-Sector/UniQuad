<template>
	<!-- Above the sheet: why it is read-only / masked, the course facts, statistics -->
	<div class="fp-stack">
		<div v-if="banners.length" class="space-y-2">
			<div
				v-for="b in banners"
				:key="b.text"
				class="flex items-start gap-2.5 rounded-5 border px-4 py-3 text-sm"
				:class="b.tone === 'danger' ? 'border-fp-danger bg-fp-danger-soft text-ink-gray-8' : 'border-fp-info bg-fp-info-soft text-ink-gray-8'"
				role="status"
			>
				<span :class="[b.icon, 'mt-0.5 size-4 shrink-0', b.tone === 'danger' ? 'text-fp-danger' : 'text-fp-info']" aria-hidden="true" />
				<span><strong v-if="b.lead" class="font-semibold">{{ b.lead }} </strong>{{ b.text }}</span>
			</div>
		</div>

		<dl v-if="facts.length" class="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
			<div v-for="f in facts" :key="f.label" class="fp-card min-w-0 px-4 py-3">
				<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ f.label }}</dt>
				<dd class="mt-1 break-words text-sm-semibold text-ink-gray-9">
					<span v-if="f.on !== undefined" :class="f.on ? 'text-fp-success' : 'text-ink-gray-5'">{{ f.value }}</span>
					<template v-else>{{ f.value }}</template>
				</dd>
				<dd v-if="f.sub" class="text-xs text-ink-gray-5">{{ f.sub }}</dd>
			</div>
		</dl>

		<template v-if="stats">
			<div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
				<KpiTile label="Students" icon="lucide-users" :value="stats.total" />
				<KpiTile label="Graded" icon="lucide-clipboard-check" :value="stats.graded" :sub="`${stats.not_graded} not graded`" />
				<KpiTile label="Passed" icon="lucide-circle-check" :value="stats.passed" />
				<KpiTile label="Failed" icon="lucide-circle-x" :value="stats.failed" :tone="stats.failed ? 'danger' : ''" />
				<KpiTile label="Submitted" icon="lucide-send" :value="stats.submitted" />
			</div>
			<div v-if="stats.grade_dist?.length" class="fp-card px-4 py-3">
				<div class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">
					Grade distribution<template v-if="stats.avg_marks !== null"> · Avg {{ fmtMark(stats.avg_marks) }}</template>
				</div>
				<div class="mt-2 flex flex-wrap gap-2">
					<span v-for="g in stats.grade_dist" :key="g.grade" class="inline-flex items-center gap-1.5">
						<GradeChip :grade="g.grade" :is-fail="failed.has(g.grade)" :sr-label="false" />
						<span class="text-sm tabular-nums text-ink-gray-7">× {{ g.count }}</span>
					</span>
				</div>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed } from "vue";
import KpiTile from "../common/KpiTile.vue";
import GradeChip from "../common/GradeChip.vue";
import { fmtMark } from "../../composables/useGradeCells";

const props = defineProps({
	info: { type: Object, required: true },
	studentCount: { type: Number, default: 0 },
	stats: { type: Object, default: null },
});

const failed = computed(() => new Set(props.info.failed_grades || []));

const banners = computed(() => {
	const i = props.info;
	const out = [];
	if (!i.exam_plan)
		out.push({ tone: "danger", icon: "lucide-lock", text: "No assessment (exam plan) is set up for this course yet. Please contact the examination office." });
	if (i.view_block) out.push({ tone: "danger", icon: "lucide-lock", text: i.view_block });
	else if (i.edit_block) out.push({ tone: "danger", icon: "lucide-lock", lead: "Read only.", text: i.edit_block });
	if (i.masked) out.push({ tone: "info", icon: "lucide-eye-off", lead: "Student identity is masked", text: "for this assessment." });
	return out;
});

const facts = computed(() => {
	const i = props.info;
	if (i.view_block || !i.exam_plan) return [];
	return [
		{ label: "Course", value: i.course_name, sub: i.term },
		{ label: "Students", value: String(props.studentCount) },
		{ label: "Evaluation Schema", value: i.evaluation_schema || "—" },
		{ label: "Grade Schema", value: i.grade_schema || "—" },
		{ label: "Edit Deadline", value: i.edit_deadline || "None" },
		{ label: "Grade Override", value: i.can_override_grade ? "Allowed" : "Off", on: !!i.can_override_grade },
	];
});
</script>
