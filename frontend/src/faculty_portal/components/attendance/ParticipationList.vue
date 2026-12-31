<template>
	<!-- Class / OH participants of the session's week: participated + mark (0 – max) -->
	<div>
		<div v-if="ctx?.available" class="fp-radius-sm mb-3 flex flex-wrap items-center gap-x-4 gap-y-1 border border-fp-border bg-surface-gray-1 px-3 py-2.5 text-xs text-ink-gray-7">
			<span class="flex items-center gap-1.5 font-semibold text-ink-gray-9">
				<span :class="[isOh ? 'lucide-clock' : 'lucide-calendar-range', 'size-4 text-fp-accent']" aria-hidden="true" />
				{{ ctx.week_name || ctx.group }}<template v-if="!isOh && ctx.start_date_fmt"> · {{ ctx.start_date_fmt }} – {{ ctx.end_date_fmt }}</template>
			</span>
			<span>
				{{ isOh ? "Office Hours session" : "Session" }} {{ ctx.slot }}<template v-if="ctx.classes_in_week"> of {{ ctx.classes_in_week }}{{ isOh ? "" : " this week" }}</template>
				· recorded as <strong class="font-semibold">{{ ctx.slot_label }}</strong>
			</span>
			<span class="sm:ml-auto">{{ summary }}</span>
		</div>
		<EmptyState v-else compact icon="lucide-calendar-off" title="Participation can't be recorded" :description="ctx?.reason || ''" />

		<ul v-if="ctx?.available" class="divide-y divide-fp-border" aria-label="Participants">
			<li
				v-for="s in students"
				:key="s.student"
				class="flex flex-wrap items-center gap-x-3 gap-y-2 py-2.5"
				:class="blocked(s) ? 'opacity-55' : ''"
				:title="blocked(s) ? 'Only students marked Present can be given class participation.' : undefined"
			>
				<StudentAvatar :student="s" />
				<div class="min-w-0 flex-1 basis-40">
					<div class="truncate text-sm-semibold text-ink-gray-9">{{ s.student_name }}</div>
					<div class="truncate font-mono text-xs text-ink-gray-5">{{ s.reg_id }}</div>
				</div>
				<span v-if="!isOh" class="w-24 text-xs font-bold tracking-wide" :class="attTone(s)">{{ attLabel(s) }}</span>
				<Switch
					:model-value="s.participated"
					:disabled="readOnly || blocked(s)"
					:aria-label="`${s.student_name} participated`"
					@update:model-value="(v) => toggle(s, v)"
				/>
				<div class="w-24">
					<TextInput
						v-model="s.grade"
						type="number"
						size="sm"
						min="0"
						:max="ctx.max_grade"
						step="0.01"
						placeholder="Mark"
						:disabled="readOnly || blocked(s) || !s.participated"
						:aria-label="`Mark for ${s.student_name} (0 to ${ctx.max_grade})`"
						:aria-invalid="!!gradeError(s)"
						:class="gradeError(s) ? 'rounded ring-2 ring-fp-danger' : ''"
						:title="gradeError(s) || undefined"
						@update:model-value="(v) => v !== '' && (s.participated = true)"
					/>
				</div>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Switch, TextInput } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import StudentAvatar from "./StudentAvatar.vue";

const props = defineProps({
	ctx: { type: Object, default: null }, // participation context (week, slot, max_grade, reason)
	students: { type: Array, default: () => [] }, // [{ student, student_name, reg_id, participated, grade }] edited in place
	rosterStatus: { type: Function, required: true }, // student → "Present" | "Absent" | ""
	gradeError: { type: Function, required: true },
	readOnly: { type: Boolean, default: false },
});

const isOh = computed(() => props.ctx?.kind === "oh");
// Class participation needs the student Present in attendance (OH participation is the attendance)
const blocked = (s) => !isOh.value && props.rosterStatus(s.student) !== "Present";
const attLabel = (s) => ({ Present: "PRESENT", Absent: "ABSENT" })[props.rosterStatus(s.student)] || "NOT ON ROSTER";
const attTone = (s) => ({ Present: "text-fp-success", Absent: "text-fp-danger" })[props.rosterStatus(s.student)] || "text-ink-gray-5";

function toggle(s, value) {
	s.participated = value;
	if (!value) s.grade = "";
}

const summary = computed(() => {
	const participating = props.students.filter((s) => s.participated).length;
	const marked = props.students.filter((s) => s.participated && s.grade !== "").length;
	if (isOh.value) return `Attended: ${participating} / ${props.students.length} · Marked: ${marked} / ${participating}`;
	const present = props.students.filter((s) => props.rosterStatus(s.student) === "Present").length;
	return `Participating: ${participating} / ${present} present · Marked: ${marked} / ${participating}`;
});
</script>
