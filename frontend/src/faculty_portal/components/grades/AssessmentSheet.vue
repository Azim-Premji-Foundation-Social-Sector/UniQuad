<template>
	<!-- 1st / 2nd submission marks of one assessment: table on wider screens, cards on phones -->
	<SectionCard :title="info?.label || 'Assessment'" icon="lucide-clipboard-pen-line" :description="sub" flush>
		<template #actions>
			<Button icon-left="lucide-download" label="Download Sheet" :disabled="!info" @click="$emit('download')" />
			<Button v-if="info?.editable" icon-left="lucide-upload" label="Upload Marks" @click="$emit('upload')" />
			<WindowPill v-if="info" :window="info.window" :locked="info.locked" />
		</template>
		<div v-if="a.sheetLoading.value" class="space-y-2 p-4"><Skeleton v-for="i in 5" :key="i" class="h-10 w-full rounded-4" /></div>
		<LoadError v-else-if="a.sheetError.value" compact what="the marks sheet" :error="a.sheetError.value" @retry="$emit('retry')" />
		<template v-else-if="info">
			<div v-if="info.window_message" class="flex items-start gap-2 border-b border-fp-border bg-fp-warning-soft px-4 py-2.5 text-sm text-ink-gray-8" role="status">
				<span class="lucide-info mt-0.5 size-4 shrink-0 text-fp-warning" aria-hidden="true" />{{ info.window_message }}
			</div>
			<div class="flex flex-wrap items-center gap-2 border-b border-fp-border px-4 py-3">
				<TextInput v-model="search" class="w-full sm:w-60" type="search" placeholder="Search student…" aria-label="Search student">
					<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
				</TextInput>
			</div>
			<SaveBar v-if="info.editable" :count="a.dirtyStudents.value.length" :saving="a.saving.value" :status="a.status.value" @save="$emit('save')" @discard="a.clearEdits()" />
			<EmptyState v-if="!students.length" compact icon="lucide-users" title="No enrolled students" />
			<template v-else>
				<AssessmentTable class="hidden md:block" :a="a" :rows="rows" :info="info" />
				<AssessmentCardsList class="md:hidden" :a="a" :rows="rows" :info="info" />
			</template>
		</template>
	</SectionCard>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, Skeleton, TextInput } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import EmptyState from "../common/EmptyState.vue";
import LoadError from "../common/LoadError.vue";
import SaveBar from "./SaveBar.vue";
import WindowPill from "./WindowPill.vue";
import AssessmentTable from "./AssessmentTable.vue";
import AssessmentCardsList from "./AssessmentCardsList.vue";
import { fmtMark } from "../../composables/useGradeCells";

const props = defineProps({ a: { type: Object, required: true } });
defineEmits(["download", "upload", "save", "retry"]);

const info = computed(() => props.a.sheet.value?.info || null);
const students = computed(() => props.a.sheet.value?.students || []);
const search = ref("");
const rows = computed(() => {
	const q = search.value.trim().toLowerCase();
	return q ? students.value.filter((s) => `${s.student_name} ${s.reg_id}`.toLowerCase().includes(q)) : students.value;
});
const sub = computed(() => {
	const i = info.value;
	if (!i) return "";
	return [
		i.max_marks ? `Max marks ${fmtMark(i.max_marks)} per submission` : "",
		i.marks_deadline ? `Marks entry by ${i.marks_deadline}` : "",
		`${students.value.length} students`,
	]
		.filter(Boolean)
		.join(" · ");
});
</script>
