<template>
	<!-- Grade Sheet tab: search, template / upload, Calculate, Submit / Draft, Save bar, the sheet -->
	<div>
		<div class="flex flex-wrap items-center gap-2 border-b border-fp-border px-4 py-3">
			<TextInput v-model="search" class="w-full sm:w-60" type="search" placeholder="Search student…" aria-label="Search student">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</TextInput>
			<Button icon-left="lucide-download" label="Download Template" @click="$emit('download')" />
			<template v-if="canEdit">
				<Button icon-left="lucide-upload" label="Upload Marks" @click="$emit('upload')" />
				<Button v-if="info.can_auto_generate" icon-left="lucide-calculator" label="Calculate Grades" @click="calculate" />
				<Button variant="solid" class="fp-btn-brand" icon-left="lucide-send" label="Mark as Submitted" @click="setStatus('Submitted')" />
				<Button v-if="info.can_reopen" icon-left="lucide-undo-2" label="Mark as Draft" @click="setStatus('Draft')" />
			</template>
			<span class="text-sm text-ink-gray-5" aria-live="polite">{{ selection ? `${selection} selected` : canEdit ? "Tick students to submit them" : "" }}</span>
		</div>
		<SaveBar v-if="canEdit" :count="g.sheetCells.dirty.value.length" :saving="g.saving.sheet" :status="g.status.sheet" @save="$emit('save')" @discard="$emit('discard')" />

		<EmptyState v-if="!students.length" compact icon="lucide-users" title="No students are enrolled in your classes of this course." />
		<EmptyState v-else-if="!rows.length" compact icon="lucide-search-x" title="No students match your search." />
		<template v-else>
			<GradeSheetTable class="hidden md:block" :g="g" :rows="rows" :selected="selected" @toggle="toggle" @select-all="selectAll" />
			<GradeSheetCards class="md:hidden" :g="g" :rows="rows" :selected="selected" @toggle="toggle" />
		</template>
		<datalist id="fg-grade-list"><option v-for="gr in info.grades || []" :key="gr" :value="gr" /></datalist>
	</div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { Button, TextInput, dialog, toast } from "frappe-ui";
import EmptyState from "../common/EmptyState.vue";
import SaveBar from "./SaveBar.vue";
import GradeSheetTable from "./GradeSheetTable.vue";
import GradeSheetCards from "./GradeSheetCards.vue";
import { notify } from "../../utils/notify";

const props = defineProps({ g: { type: Object, required: true } });
const emit = defineEmits(["save", "discard", "download", "upload", "reload"]);

const info = computed(() => props.g.info.value || {});
const canEdit = computed(() => props.g.canEdit.value);
const students = computed(() => props.g.data.value?.students || []);
const search = ref("");
const rows = computed(() => {
	const q = search.value.trim().toLowerCase();
	return q ? students.value.filter((s) => `${s.student_name} ${s.reg_id}`.toLowerCase().includes(q)) : students.value;
});

// Ticked students; actions use only the ticked students still shown (search hides the rest)
const selected = reactive(new Set());
const visibleSelected = computed(() => rows.value.filter((s) => selected.has(s.student)).map((s) => s.student));
const selection = computed(() => visibleSelected.value.length);
const toggle = (sid) => (selected.has(sid) ? selected.delete(sid) : selected.add(sid));
function selectAll(on) {
	for (const s of rows.value) on ? selected.add(s.student) : selected.delete(s.student);
}

function blockedByUnsaved() {
	if (!props.g.sheetCells.dirty.value.length) return false;
	dialog.confirm({ title: "Save your changes first", message: "Save or discard the marks you changed before doing this.", icon: "lucide-save", confirmLabel: "OK" });
	return true;
}

function setStatus(status) {
	if (blockedByUnsaved()) return;
	const list = visibleSelected.value;
	if (!list.length) return notify.warning("Tick the students first.");
	const submit = status === "Submitted";
	dialog.confirm({
		title: submit ? "Submit marks?" : "Move back to Draft?",
		message: submit
			? `Marks for ${list.length} student(s) will be submitted. Submitted marks are read-only for you until they are set back to Draft.`
			: `${list.length} student(s) will be set back to Draft so their marks can be changed again.`,
		confirmLabel: submit ? "Submit" : "Set to Draft",
		icon: submit ? "lucide-send" : "lucide-undo-2",
		onConfirm: async () => {
			const r = await props.g.setStatus(status, list);
			toast.success(
				`${r.updated} student(s) set to ${r.status}` + (r.skipped_locked ? ` · ${r.skipped_locked} locked by the examination office` : ""),
			);
			selected.clear();
			emit("reload");
		},
	});
}

function calculate() {
	if (blockedByUnsaved()) return;
	dialog.confirm({
		title: "Calculate grades?",
		message: "Total and grade will be recalculated from the entered marks for every student still in Draft. Grades you overrode by hand are replaced.",
		confirmLabel: "Calculate",
		icon: "lucide-calculator",
		onConfirm: async () => {
			const r = await props.g.autoGenerate();
			toast.success(`Grades calculated for ${r.updated} student(s).`);
			emit("reload");
		},
	});
}
</script>
