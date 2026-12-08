<template>
	<!-- Who the fees are for, and whether anything is due -->
	<section class="sp-card flex flex-wrap items-center gap-4 px-4 py-4 sm:px-5" aria-label="Student">
		<span class="flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-full bg-sp-accent-soft text-sp-accent">
			<img v-if="student.photo && !broken" :src="student.photo" alt="" class="size-full object-cover" @error="broken = true" />
			<span v-else class="lucide-user size-7" aria-hidden="true" />
		</span>
		<div class="min-w-0 flex-[1_1_220px]">
			<div class="flex flex-wrap items-center gap-2">
				<h2 class="break-words text-xl-semibold text-ink-gray-9">{{ student.full_name || "—" }}</h2>
				<span v-if="student.status" class="inline-flex items-center gap-1 text-xs font-medium" :class="statusClass">
					<span class="size-1.5 rounded-full bg-current" aria-hidden="true" />{{ student.status }}
				</span>
			</div>
			<p v-if="meta.length" class="mt-0.5 text-sm text-ink-gray-6">{{ meta.join(" | ") }}</p>
		</div>
		<dl class="grid flex-[1_1_100%] grid-cols-2 gap-x-6 gap-y-2 text-sm sm:flex-[0_1_auto] sm:grid-cols-3">
			<div v-for="f in facts" :key="f.label" class="min-w-0">
				<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ f.label }}</dt>
				<dd class="break-words text-ink-gray-9">{{ f.value || "—" }}</dd>
			</div>
		</dl>
		<StatusBadge v-if="showDues" :status="hasDues ? 'Pending' : 'Paid'" :label="hasDues ? 'Pending' : 'No Dues'" size="md" />
	</section>
</template>

<script setup>
import { computed, ref } from "vue";
import StatusBadge from "../common/StatusBadge.vue";
import { academicYear } from "../../utils/format";

const props = defineProps({
	// { full_name, student_id, photo, status, programme, term, batch, academic_year }
	student: { type: Object, required: true },
	showDues: { type: Boolean, default: false },
	hasDues: { type: Boolean, default: false },
});

const broken = ref(false);
const meta = computed(() => [props.student.programme, props.student.term, props.student.batch ? `Batch ${props.student.batch}` : ""].filter(Boolean));
const facts = computed(() => [
	{ label: "Enrolment No.", value: props.student.student_id },
	{ label: "Academic Year", value: academicYear(props.student.academic_year) },
	{ label: "Programme", value: props.student.programme },
]);
const statusClass = computed(() =>
	props.student.status === "Active" ? "text-sp-success" : ["Graduated", "Alumni"].includes(props.student.status) ? "text-ink-gray-5" : "text-sp-warning",
);
</script>
