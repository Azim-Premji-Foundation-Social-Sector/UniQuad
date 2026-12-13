<template>
	<!-- Course grades as cards (grid) or rows (list); phones always get cards -->
	<div v-if="view === 'grid' || isPhone" class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
		<article v-for="row in rows" :key="row.key" class="pp-card flex flex-col p-4">
			<div class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ row.c.course_code || row.c.course }}</div>
			<h3 class="mt-0.5 line-clamp-2 text-base-semibold text-ink-gray-9" :title="row.c.course_name">{{ row.c.course_name }}</h3>
			<div class="mt-2 flex flex-wrap items-center gap-1.5">
				<StatusBadge :status="row.status" />
				<span class="truncate rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-6" :title="row.r.exam_name">{{ row.r.exam_name }}</span>
			</div>
			<div class="mt-3 grid grid-cols-2 gap-2">
				<div class="rounded-5 bg-surface-gray-1 px-3 py-2">
					<div class="text-2xs uppercase tracking-[0.04em] text-ink-gray-5">Grade</div>
					<GradeChip class="mt-1" :grade="gradeText(row.c)" :is-fail="row.c.is_fail" :marker="marker(row.c)" empty-text="—" size="lg" />
				</div>
				<div class="rounded-5 bg-surface-gray-1 px-3 py-2">
					<div class="text-2xs uppercase tracking-[0.04em] text-ink-gray-5">Total marks</div>
					<div class="mt-1 text-xl-bold text-ink-gray-9">{{ totalText(row.c) }}</div>
				</div>
			</div>
			<div v-if="row.c.re_exam_grade || row.c.remark" class="mt-2.5 space-y-1 text-xs text-ink-gray-6">
				<div v-if="row.c.re_exam_grade">Re-exam: <strong class="text-ink-gray-8">{{ row.c.re_exam_grade }}</strong></div>
				<div v-if="row.c.remark" class="line-clamp-2" :title="row.c.remark">{{ row.c.remark }}</div>
			</div>
			<Button class="mt-3" icon-left="lucide-file-text" label="View marks" @click="$emit('marks', row)" />
		</article>
	</div>

	<div v-else class="pp-card overflow-x-auto">
		<table class="w-full min-w-[720px] text-sm">
			<caption class="sr-only">Course grades</caption>
			<thead>
				<tr class="bg-surface-gray-1 text-left text-xs font-bold uppercase tracking-[0.06em] text-ink-gray-5">
					<th scope="col" class="px-5 py-2.5">Course</th>
					<th scope="col" class="px-3 py-2.5">Assessment</th>
					<th scope="col" class="px-3 py-2.5 text-center">Grade</th>
					<th scope="col" class="px-3 py-2.5 text-right">Total</th>
					<th scope="col" class="px-3 py-2.5 text-center">Status</th>
					<th scope="col" class="px-5 py-2.5 text-right"><span class="sr-only">Action</span></th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="row in rows" :key="row.key" class="border-t border-pp-border hover:bg-surface-gray-1">
					<td class="px-5 py-3">
						<div class="font-semibold text-ink-gray-9">{{ row.c.course_name }}</div>
						<div class="text-xs text-ink-gray-5">{{ row.c.course_code || row.c.course }}</div>
					</td>
					<td class="px-3 py-3 text-ink-gray-7">{{ row.r.exam_name }}<div v-if="row.r.term && row.r.term !== row.r.exam_name" class="text-xs text-ink-gray-5">{{ row.r.term }}</div></td>
					<td class="px-3 py-3 text-center"><GradeChip :grade="gradeText(row.c)" :is-fail="row.c.is_fail" :marker="marker(row.c)" empty-text="—" /></td>
					<td class="px-3 py-3 text-right tabular-nums text-ink-gray-8">{{ totalText(row.c) }}</td>
					<td class="px-3 py-3 text-center"><StatusBadge :status="row.status" /></td>
					<td class="px-5 py-3 text-right"><Button icon-left="lucide-file-text" label="View marks" @click="$emit('marks', row)" /></td>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref } from "vue";
import { Button } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import GradeChip from "../common/GradeChip.vue";
import { gradeText, marker, totalText } from "../../utils/results";

defineProps({
	// [{ key, r (assessment), c (course), status }]
	rows: { type: Array, default: () => [] },
	// grid | list
	view: { type: String, default: "grid" },
});
defineEmits(["marks"]);

const phoneQuery = window.matchMedia("(max-width: 767px)");
const isPhone = ref(phoneQuery.matches);
const onChange = (e) => (isPhone.value = e.matches);
phoneQuery.addEventListener("change", onChange);
onBeforeUnmount(() => phoneQuery.removeEventListener("change", onChange));
</script>
