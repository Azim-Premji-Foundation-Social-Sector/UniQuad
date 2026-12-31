<template>
	<!-- Upload a filled-in template: Check File (nothing saved) → Save Marks. Problems are listed
	     per row and can be downloaded as a CSV. -->
	<Dialog v-model:open="open" :title="title" size="3xl">
		<template #default>
			<p v-if="subtitle" class="-mt-2 mb-3 text-p-sm text-ink-gray-5">{{ subtitle }}</p>
			<ol class="mb-4 list-decimal space-y-1 pl-5 text-p-sm text-ink-gray-7">
				<li>Download the template from this page and fill in the marks. Don't change the column headings.</li>
				<li>A blank cell keeps the value already saved.</li>
				<li>Upload it and click <strong class="font-semibold">Check File</strong>. Nothing is saved unless every row is valid.</li>
			</ol>
			<label class="flex cursor-pointer items-center gap-3 rounded-5 border border-dashed border-outline-gray-3 px-4 py-4 hover:bg-surface-gray-1">
				<span class="lucide-file-spreadsheet size-6 shrink-0 text-fp-accent" aria-hidden="true" />
				<span class="min-w-0 flex-1 text-sm">
					<span class="block truncate font-medium text-ink-gray-9">{{ file ? file.name : "Choose the .xlsx file" }}</span>
					<span class="block text-xs text-ink-gray-5">Excel workbook (.xlsx)</span>
				</span>
				<input type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" class="sr-only" @change="pick" />
			</label>

			<div v-if="result?.ok" class="mt-4 flex items-start gap-2.5 rounded-5 border border-fp-success bg-fp-success-soft px-4 py-3 text-sm text-ink-gray-8" role="status">
				<span class="lucide-circle-check mt-0.5 size-4 shrink-0 text-fp-success" aria-hidden="true" />
				<span>File is valid: {{ okText }} Click <strong class="font-semibold">Save Marks</strong> to apply.</span>
			</div>
			<div v-else-if="result" class="mt-4 space-y-3" role="alert">
				<div class="flex flex-wrap items-center gap-2 rounded-5 border border-fp-danger bg-fp-danger-soft px-4 py-3 text-sm text-ink-gray-8">
					<span class="lucide-circle-alert size-4 shrink-0 text-fp-danger" aria-hidden="true" />
					<span class="flex-1"><strong class="font-semibold">{{ result.errors.length }} problem(s) found — nothing was saved.</strong> Fix them in the file and check it again.</span>
					<Button size="sm" icon-left="lucide-download" label="Download error report" @click="downloadErrors" />
				</div>
				<div class="fp-scroll-x max-h-64 overflow-y-auto rounded-5 border border-fp-border">
					<table class="w-full text-sm">
						<thead class="sticky top-0 bg-surface-gray-1 text-left text-xs text-ink-gray-6">
							<tr><th class="px-3 py-2">Row</th><th class="px-3 py-2">Student</th><th class="px-3 py-2">Column</th><th class="px-3 py-2">Problem</th></tr>
						</thead>
						<tbody>
							<tr v-for="(e, i) in result.errors" :key="i" class="border-t border-fp-border">
								<td class="px-3 py-1.5 tabular-nums">{{ e.row }}</td>
								<td class="px-3 py-1.5">{{ e.student }}</td>
								<td class="px-3 py-1.5">{{ e.column }}</td>
								<td class="px-3 py-1.5 text-fp-danger">{{ e.message }}</td>
							</tr>
						</tbody>
					</table>
				</div>
			</div>
			<p v-if="failure" class="mt-3 text-sm text-fp-danger" role="alert">{{ failure }}</p>
		</template>
		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button v-if="result?.ok" variant="solid" class="fp-btn-brand" icon-left="lucide-save" label="Save Marks" :loading="busy" @click="run(true)" />
				<Button v-else variant="solid" class="fp-btn-brand" icon-left="lucide-file-check" label="Check File" :loading="busy" :disabled="!file" @click="run(false)" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import { errorMessage } from "../../utils/notify";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({
	title: { type: String, default: "Upload Marks" },
	subtitle: { type: String, default: "" },
	// (filedata, filename, apply) => Promise<{ ok, errors, summary, applied }>
	submit: { type: Function, required: true },
	errorFile: { type: String, default: "marks_upload_errors.csv" },
});
const emit = defineEmits(["saved"]);

const file = ref(null);
const dataUrl = ref("");
const result = ref(null);
const busy = ref(false);
const failure = ref("");

const okText = computed(() => {
	const s = result.value?.summary || {};
	return s.values !== undefined ? `${s.values} mark(s) for ${s.students} student(s).` : `${s.students} student(s) to update.`;
});

watch(open, (v) => !v && reset());

function reset() {
	file.value = null;
	dataUrl.value = "";
	result.value = null;
	failure.value = "";
}

function pick(e) {
	const f = e.target.files?.[0];
	result.value = null;
	failure.value = "";
	file.value = f || null;
	if (!f) return;
	const reader = new FileReader();
	reader.onload = () => (dataUrl.value = reader.result);
	reader.onerror = () => (failure.value = "The file could not be read.");
	reader.readAsDataURL(f);
}

async function run(apply) {
	if (!dataUrl.value) return;
	busy.value = true;
	failure.value = "";
	try {
		const r = await props.submit(dataUrl.value, file.value.name, apply);
		result.value = r;
		if (r.applied) {
			toast.success(`Marks saved for ${r.summary?.students || 0} student(s).`);
			open.value = false;
			emit("saved");
		}
	} catch (e) {
		failure.value = errorMessage(e, "The file couldn't be checked. Please try again.");
	} finally {
		busy.value = false;
	}
}

// Cells starting with = + - @ would run as formulas in a spreadsheet: prefix them with '
const csvCell = (v) => {
	let s = String(v ?? "");
	if (/^[=+\-@]/.test(s)) s = "'" + s;
	return `"${s.replace(/"/g, '""')}"`;
};
function downloadErrors() {
	const lines = [["Row", "Student", "Column", "Problem"], ...result.value.errors.map((e) => [e.row, e.student, e.column, e.message])];
	const blob = new Blob([lines.map((l) => l.map(csvCell).join(",")).join("\n")], { type: "text/csv" });
	const a = document.createElement("a");
	a.href = URL.createObjectURL(blob);
	a.download = props.errorFile;
	a.click();
	setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
</script>
