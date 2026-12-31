<template>
	<!-- Per-course detail: hours attended of hours conducted, percentage, status label, exam eligibility.
	     A table from 768px; cards on phones (no sideways scrolling). -->
	<div>
		<table class="hidden w-full text-sm md:table">
			<caption class="sr-only">Attendance by course</caption>
			<thead>
				<tr class="bg-surface-gray-1 text-left text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-5">
					<th scope="col" class="px-5 py-2.5">Course</th>
					<th scope="col" class="px-3 py-2.5 text-right">Attended</th>
					<th scope="col" class="px-3 py-2.5 text-right">Attendance</th>
					<th scope="col" class="px-3 py-2.5">Status</th>
					<th scope="col" class="px-5 py-2.5">Exam</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="c in courses" :key="c.course_name + c.term" class="border-t border-pp-border hover:bg-surface-gray-1">
					<td class="px-5 py-3">
						<div class="font-semibold text-ink-gray-9">{{ c.course_name }}</div>
						<div class="mt-0.5 text-xs text-ink-gray-5">{{ [c.faculty, c.term].filter(Boolean).join(" · ") }}</div>
					</td>
					<td class="px-3 py-3 text-right tabular-nums text-ink-gray-7">{{ duration(c.attended) }} <span class="text-ink-gray-5">of {{ duration(c.total) }}</span></td>
					<td class="px-3 py-3 text-right">
						<span class="font-bold tabular-nums" :class="TEXT[c.band]">{{ percent(c.pct) }}</span>
						<div v-if="c.shortfall > 0" class="text-xs text-ink-gray-5">{{ c.shortfall }}% short of {{ num(c.required) }}%</div>
					</td>
					<td class="px-3 py-3"><StatusBadge v-if="c.status_label" :status="c.status_label" :tone="TONE[c.band]" :icon="false" /></td>
					<td class="px-5 py-3">
						<StatusBadge :status="c.eligible ? 'Eligible' : 'Not Eligible'" />
					</td>
				</tr>
			</tbody>
		</table>

		<ul class="divide-y divide-pp-border md:hidden">
			<li v-for="c in courses" :key="c.course_name + c.term" class="px-4 py-3.5">
				<div class="flex items-start justify-between gap-3">
					<div class="min-w-0">
						<div class="text-base-semibold text-ink-gray-9">{{ c.course_name }}</div>
						<div class="mt-0.5 text-xs text-ink-gray-5">{{ [c.faculty, c.term].filter(Boolean).join(" · ") }}</div>
					</div>
					<span class="shrink-0 text-lg-bold tabular-nums" :class="TEXT[c.band]">{{ percent(c.pct) }}</span>
				</div>
				<div class="mt-2 flex flex-wrap items-center gap-2 text-xs text-ink-gray-6">
					<span>{{ duration(c.attended) }} of {{ duration(c.total) }} attended</span>
					<StatusBadge v-if="c.status_label" :status="c.status_label" :tone="TONE[c.band]" :icon="false" />
					<StatusBadge :status="c.eligible ? 'Eligible' : 'Not Eligible'" />
				</div>
				<div v-if="c.shortfall > 0" class="mt-1.5 text-xs text-ink-gray-5">{{ c.shortfall }}% short of the required {{ num(c.required) }}%</div>
			</li>
		</ul>
	</div>
</template>

<script setup>
import StatusBadge from "../common/StatusBadge.vue";
import { duration, percent } from "../../utils/format";

defineProps({
	// [{ course_name, faculty, term, pct, band, status_label, attended, total, required, shortfall, eligible }]
	// attended = hours counted (incl. office hours / condonation), total = hours conducted
	courses: { type: Array, default: () => [] },
});

const TONE = { good: "success", warn: "warning", danger: "danger" };
const TEXT = { good: "text-pp-success", warn: "text-pp-warning", danger: "text-pp-danger" };
const num = (v) => (v == null ? "—" : Number(v) % 1 === 0 ? Number(v) : Number(v).toFixed(1));
</script>
