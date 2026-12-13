<template>
	<!-- Current enrolment (Student Portal Settings > Enrollment Info Panel) -->
	<SectionCard title="Enrolment" icon="lucide-clipboard-list">
		<template v-if="enrollment && enrollmentOn" #actions>
			<Button variant="ghost" size="sm" icon-right="lucide-chevron-right" label="Details" :route="{ name: 'enrollment' }" />
		</template>
		<dl v-if="enrollment" class="grid grid-cols-1 gap-x-6 gap-y-3 min-[420px]:grid-cols-2">
			<div v-for="f in fields" :key="f.label" class="min-w-0">
				<dt class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">{{ f.label }}</dt>
				<dd class="mt-0.5 break-words text-sm text-ink-gray-9">
					<StatusBadge v-if="f.badge && f.value" :status="f.value" />
					<template v-else>{{ f.value || "—" }}</template>
				</dd>
			</div>
		</dl>
		<EmptyState v-else compact icon="lucide-clipboard-x" title="No enrolment found" description="Please contact the Registrar's Office if you think this is wrong." />
	</SectionCard>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { formatDate } from "../../utils/format";

const props = defineProps({
	// { name, program, batch, status, faculty_advisor, enrollment_date, academic_year, year_no } or null
	enrollment: { type: Object, default: null },
	enrollmentOn: { type: Boolean, default: false },
});

const fields = computed(() => {
	const e = props.enrollment || {};
	return [
		{ label: "Programme", value: e.program },
		{ label: "Status", value: e.status, badge: true },
		{ label: "Batch", value: e.batch },
		{ label: "Academic Year", value: e.academic_year },
		{ label: "Year of Study", value: e.year_no ? `Year ${e.year_no}` : "" },
		{ label: "Enrolled On", value: e.enrollment_date ? formatDate(e.enrollment_date) : "" },
		...(e.faculty_advisor ? [{ label: "Faculty Advisor", value: e.faculty_advisor }] : []),
	];
});
</script>
