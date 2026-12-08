<template>
	<!-- Active enrollment: programme, year chips, status, facts, Core / Elective credit split -->
	<section class="sp-card p-4 sm:p-5" aria-label="Active enrolment">
		<div class="flex flex-wrap items-start justify-between gap-3">
			<div class="min-w-0">
				<div class="text-xs font-bold uppercase tracking-wide text-sp-accent">Active Enrolment</div>
				<h2 class="mt-0.5 break-words text-xl-bold text-ink-gray-9">{{ student.programme || active.program || "Programme" }}</h2>
				<div class="mt-2 flex flex-wrap gap-1.5">
					<span v-if="active.year_no" :class="CHIP"><span class="lucide-calendar size-3.5" aria-hidden="true" />Year {{ active.year_no }}</span>
					<span v-if="active.academic_year" :class="CHIP"><span class="lucide-calendar-range size-3.5" aria-hidden="true" />{{ active.academic_year }}</span>
					<span :class="CHIP"><span class="lucide-hash size-3.5" aria-hidden="true" />{{ active.name }}</span>
				</div>
			</div>
			<div class="flex flex-col items-start gap-1 sm:items-end">
				<StatusBadge :status="active.status" size="md" />
				<span v-if="active.enrollment_date" class="text-xs text-ink-gray-5">Enrolled {{ formatDate(active.enrollment_date) }}</span>
			</div>
		</div>

		<dl class="mt-4 grid grid-cols-2 gap-3 border-t border-sp-border pt-4 text-sm lg:grid-cols-4">
			<div><dt class="text-xs text-ink-gray-5">Registration No.</dt><dd class="break-words font-semibold text-ink-gray-8">{{ student.student_id || "—" }}</dd></div>
			<div v-if="student.department"><dt class="text-xs text-ink-gray-5">Department</dt><dd class="break-words font-semibold text-ink-gray-8">{{ student.department }}</dd></div>
			<div v-if="student.batch"><dt class="text-xs text-ink-gray-5">Batch</dt><dd class="font-semibold text-ink-gray-8">{{ student.batch }}</dd></div>
			<div><dt class="text-xs text-ink-gray-5">Faculty Adviser</dt><dd class="break-words font-semibold text-ink-gray-8">{{ active.faculty_advisor_name || "Not assigned" }}</dd></div>
		</dl>

		<div v-if="credits.total > 0" class="mt-4" :aria-label="`Credit split: ${credits.core} core, ${credits.elective} elective of ${credits.total}`">
			<div class="flex h-2.5 overflow-hidden rounded-full bg-surface-gray-3">
				<div class="bg-sp-accent" :style="{ width: share(credits.core) }" />
				<div class="bg-sp-accent-mid" :style="{ width: share(credits.elective) }" />
			</div>
			<div class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-gray-6">
				<span class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full bg-sp-accent" />Core · {{ credits.core }} credits</span>
				<span class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full bg-sp-accent-mid" />Elective · {{ credits.elective }} credits</span>
				<span v-if="credits.other > 0" class="inline-flex items-center gap-1.5"><span class="size-2 rounded-full bg-surface-gray-3" />Other · {{ credits.other }} credits</span>
				<span class="sm:ml-auto">Total · <strong class="text-ink-gray-9">{{ credits.total }}</strong> credits</span>
			</div>
		</div>
	</section>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import { formatDate } from "../../utils/format";

const props = defineProps({
	// { name, program, status, year_no, academic_year, enrollment_date, faculty_advisor_name }
	active: { type: Object, required: true },
	// session.student: { programme, student_id, department, batch }
	student: { type: Object, default: () => ({}) },
	// { total, core, elective, other }
	credits: { type: Object, required: true },
});

const CHIP = "inline-flex items-center gap-1 rounded-full border border-sp-border px-2.5 py-0.5 text-xs font-semibold text-ink-gray-7";
const share = (n) => `${((Number(n) || 0) / props.credits.total) * 100}%`;
</script>
