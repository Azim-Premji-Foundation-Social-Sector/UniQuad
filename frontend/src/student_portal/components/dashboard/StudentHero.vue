<template>
	<!-- Who is signed in: photo, name, status, programme | term | batch, Student ID, academic year -->
	<section class="sp-card sp-fade flex flex-wrap items-center gap-4 px-4 py-4 sm:px-5" aria-label="Student">
		<div class="flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-full border border-sp-border bg-sp-accent-soft text-sp-accent">
			<img v-if="student.photo && !photoFailed" :src="student.photo" alt="" class="size-full object-cover" @error="photoFailed = true" />
			<span v-else class="lucide-user size-7" aria-hidden="true" />
		</div>
		<div class="min-w-0 flex-[1_1_14rem]">
			<div class="flex flex-wrap items-center gap-2">
				<h1 class="break-words text-xl-bold text-ink-gray-9">{{ student.full_name || "—" }}</h1>
				<StatusBadge v-if="status" :status="status" :tone="tone" :icon="false" />
			</div>
			<p v-if="meta.length" class="mt-0.5 break-words text-p-sm text-ink-gray-6">
				<template v-for="(m, i) in meta" :key="i"><span v-if="i" class="mx-1.5 text-ink-gray-4" aria-hidden="true">|</span>{{ m }}</template>
			</p>
		</div>
		<dl class="grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-3">
			<div v-for="f in facts" :key="f.label" class="min-w-0">
				<dt class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">{{ f.label }}</dt>
				<dd class="mt-0.5 truncate text-sm-semibold text-ink-gray-9">{{ f.value || "—" }}</dd>
			</div>
		</dl>
	</section>
</template>

<script setup>
import { computed, ref } from "vue";
import StatusBadge from "../common/StatusBadge.vue";

const props = defineProps({
	// session.student: { full_name, photo, student_id, programme, batch, … }
	student: { type: Object, default: () => ({}) },
	// dashboard.student: { status, current_term, year_of_study, academic_year }
	info: { type: Object, default: () => ({}) },
});

const photoFailed = ref(false);
const status = computed(() => props.info.status || props.student.status || "");
// Active = success; Graduated / Alumni = muted; anything else = warning (as before)
const tone = computed(() => (status.value === "Active" ? "success" : ["Graduated", "Alumni"].includes(status.value) ? "neutral" : "warning"));
const meta = computed(() =>
	[props.student.programme, props.info.current_term, props.student.batch ? `Batch ${props.student.batch}` : ""].filter(Boolean),
);
const facts = computed(() => [
	{ label: "Student ID", value: props.student.student_id },
	{ label: "Academic Year", value: props.info.academic_year || props.student.academic_year },
	...(props.info.year_of_study ? [{ label: "Year", value: props.info.year_of_study }] : []),
]);
</script>
