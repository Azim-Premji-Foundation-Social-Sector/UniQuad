<template>
	<!-- Attendance list: one row per student with a Present / Absent switch -->
	<ul class="divide-y divide-fp-border" aria-label="Students">
		<li v-for="s in students" :key="s.student" class="flex items-center gap-3 py-2.5">
			<StudentAvatar :student="s" />
			<div class="min-w-0 flex-1">
				<div class="truncate text-sm-semibold text-ink-gray-9">{{ s.student_name }}</div>
				<div class="truncate font-mono text-xs text-ink-gray-5">{{ s.reg_id }}</div>
			</div>
			<button
				v-if="s.attendance_record"
				type="button"
				class="shrink-0 rounded-3 p-1.5 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-gray-8"
				:aria-label="`Attendance history of ${s.student_name}`"
				title="Attendance history"
				@click="$emit('history', s)"
			>
				<span class="lucide-history size-4" aria-hidden="true" />
			</button>
			<span class="w-16 shrink-0 text-right text-xs font-bold tracking-wide max-[359px]:hidden" :class="s.present ? 'text-fp-success' : 'text-fp-danger'">
				{{ s.present ? "PRESENT" : "ABSENT" }}
			</span>
			<Switch
				:model-value="s.present"
				:disabled="readOnly"
				:aria-label="`${s.student_name}: ${s.present ? 'Present' : 'Absent'}`"
				@update:model-value="(v) => (s.present = v)"
			/>
		</li>
	</ul>
</template>

<script setup>
import { Switch } from "frappe-ui";
import StudentAvatar from "./StudentAvatar.vue";

defineProps({
	// [{ student, student_name, reg_id, student_image, present, attendance_record }] (rows are edited in place)
	students: { type: Array, default: () => [] },
	readOnly: { type: Boolean, default: false },
});
defineEmits(["history"]);
</script>
