<template>
	<!-- One exam plan of the Exam Timetable: papers (table on wide screens, cards on phones) -->
	<SectionCard :title="plan.exam_name" :description="meta" icon="lucide-calendar-days" flush>
		<template #actions>
			<StatusBadge :status="plan.published ? 'Published' : 'Not published yet'" :tone="plan.published ? 'success' : 'neutral'" />
		</template>

		<EmptyState
			v-if="!plan.published"
			compact
			icon="lucide-clock"
			title="Timetable not published yet"
			description="The Examinations Office will publish the dates, times and rooms when they are final."
		/>

		<template v-else-if="plan.rows.length">
			<div class="hidden md:block">
				<table class="w-full text-sm">
					<caption class="sr-only">Exam papers of {{ plan.exam_name }}</caption>
					<thead>
						<tr class="bg-surface-gray-1 text-left text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-6">
							<th scope="col" class="px-5 py-2.5">Date</th>
							<th scope="col" class="px-3 py-2.5">Session &amp; time</th>
							<th scope="col" class="px-3 py-2.5">Course / paper</th>
							<th scope="col" class="px-3 py-2.5">Room</th>
							<th v-if="plan.show_invigilator" scope="col" class="px-3 py-2.5">Invigilator</th>
							<th scope="col" class="px-5 py-2.5">Status</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="(r, i) in plan.rows" :key="i" class="border-t border-sp-border align-top" :class="r.is_past ? 'text-ink-gray-5' : 'text-ink-gray-8'">
							<td class="whitespace-nowrap px-5 py-3 font-semibold">{{ r.date || TBA }}</td>
							<td class="px-3 py-3">
								<div>{{ r.time || TBA }}</div>
								<div v-if="r.session" class="text-xs text-ink-gray-5">{{ r.session }}</div>
							</td>
							<td class="px-3 py-3">
								<div class="font-semibold">{{ r.course_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ r.course_code }}<template v-if="r.paper"> · {{ r.paper }}</template></div>
							</td>
							<td class="px-3 py-3">{{ r.room || TBA }}</td>
							<td v-if="plan.show_invigilator" class="px-3 py-3">{{ r.invigilator || "–" }}</td>
							<td class="px-5 py-3"><StatusBadge v-bind="rowStatus(r)" /></td>
						</tr>
					</tbody>
				</table>
			</div>

			<ul class="divide-y divide-sp-border md:hidden">
				<li v-for="(r, i) in plan.rows" :key="i" class="space-y-1.5 px-4 py-3" :class="r.is_past ? 'opacity-70' : ''">
					<div class="flex items-start justify-between gap-2">
						<div class="min-w-0">
							<div class="font-semibold text-ink-gray-9">{{ r.course_name }}</div>
							<div class="text-xs text-ink-gray-5">{{ r.course_code }}<template v-if="r.paper"> · {{ r.paper }}</template></div>
						</div>
						<StatusBadge v-bind="rowStatus(r)" />
					</div>
					<dl class="grid grid-cols-[88px_1fr] gap-x-2 gap-y-1 text-sm">
						<dt class="text-xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Date</dt>
						<dd class="font-semibold text-ink-gray-8">{{ r.date || TBA }}</dd>
						<dt class="text-xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Time</dt>
						<dd class="text-ink-gray-8">{{ r.time || TBA }}<span v-if="r.session" class="text-ink-gray-5"> · {{ r.session }}</span></dd>
						<dt class="text-xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Room</dt>
						<dd class="break-words text-ink-gray-8">{{ r.room || TBA }}</dd>
						<template v-if="plan.show_invigilator">
							<dt class="text-xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Invigilator</dt>
							<dd class="text-ink-gray-8">{{ r.invigilator || "–" }}</dd>
						</template>
					</dl>
				</li>
			</ul>
		</template>

		<p v-if="plan.pending.length" class="flex items-start gap-2 border-t border-sp-border px-4 py-3 text-sm text-ink-gray-6 sm:px-5">
			<span class="lucide-info mt-0.5 size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
			<span>Not in the timetable yet: {{ plan.pending.join(", ") }}. The date will show here once it is added.</span>
		</p>
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";

const props = defineProps({
	// { exam_name, term, published, rows: [{date, time, session, course_name, course_code, paper, room,
	//   invigilator, detained, is_reexam, is_past}], pending: [course names], show_invigilator }
	plan: { type: Object, required: true },
});

const TBA = "To be announced";
const meta = computed(() => {
	const n = props.plan.rows.length;
	return [props.plan.term, n ? `${n} paper${n === 1 ? "" : "s"}` : ""].filter(Boolean).join(" · ");
});

function rowStatus(r) {
	if (r.detained) return { status: "Detained" };
	if (r.is_reexam) return { status: "Re-exam", tone: "warning", icon: false };
	if (r.is_past) return { status: "Done", tone: "neutral" };
	return { status: "Scheduled", tone: "success" };
}
</script>
