<template>
	<!-- Document check: each document with its original file and the re-upload side by side.
	     View opens a file in the preview, Compare shows both, Verify / Return act on the current file. -->
	<SectionCard title="Documents" icon="lucide-folder-check" :description="summary">
		<template #header-right>
			<div class="flex flex-wrap gap-1.5 text-xs">
				<Badge theme="green" :label="`${counts.verified} verified`" />
				<Badge theme="blue" :label="`${counts.pending} to verify`" />
				<Badge v-if="counts.returned" theme="red" :label="`${counts.returned} to correct`" />
				<Badge v-if="counts.missing" theme="orange" :label="`${counts.missing} missing`" />
			</div>
		</template>

		<!-- Verify several at once: tick the documents you have checked, then Verify selected -->
		<div v-if="selectableRows.length" class="mb-3 flex flex-wrap items-center gap-2 rounded-lg bg-surface-gray-1 px-3 py-2 text-sm">
			<span class="text-ink-gray-7">{{ picked.length ? `${picked.length} of ${selectableRows.length} to verify ticked` : `Tick the documents you have checked to verify them together (${selectableRows.length} to verify)` }}</span>
			<div class="flex-1" />
			<Button v-if="picked.length" size="sm" variant="ghost" label="Clear" @click="selected = []" />
			<Button size="sm" variant="solid" theme="green" icon-left="lucide-check-check" :label="picked.length ? `Verify selected (${picked.length})` : 'Verify selected'" :disabled="!picked.length" :loading="busy === 'bulk'" @click="verifySelected" />
		</div>

		<div class="-mx-4 overflow-x-auto sm:-mx-5">
			<table class="w-full min-w-[860px] text-sm">
				<thead class="bg-surface-gray-1 text-left text-xs">
					<tr>
						<th v-if="selectableRows.length" class="w-8 py-2.5 pl-4 sm:pl-5">
							<input type="checkbox" :checked="allPicked" :indeterminate="picked.length > 0 && !allPicked" aria-label="Tick every document to verify" @change="toggleAll" />
						</th>
						<th class="px-4 py-2.5 sm:pl-5">Document</th>
						<th class="px-3 py-2.5">Status</th>
						<th class="px-3 py-2.5">Original file</th>
						<th class="px-3 py-2.5">Re-uploaded file</th>
						<th class="px-4 py-2.5 text-right sm:pr-5">Actions</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="d in rows" :key="d.name" class="align-top" :class="d.reuploaded ? 'bg-surface-amber-1/40' : ''">
						<td v-if="selectableRows.length" class="py-3 pl-4 sm:pl-5">
							<input v-if="selectable(d)" v-model="selected" type="checkbox" :value="d.name" :aria-label="`Tick ${d.document_type} to verify`" />
						</td>
						<td class="max-w-[260px] px-4 py-3 sm:pl-5">
							<div class="font-medium text-ink-gray-9">
								{{ d.document_type }}<span v-if="d.is_mandatory" class="text-ink-red-4" aria-label="required"> *</span>
							</div>
							<p v-if="d.remarks" class="mt-1 rounded-md bg-surface-red-1 px-2 py-1 text-xs text-ink-red-4">{{ d.remarks }}</p>
							<p v-if="why(d)" class="mt-1 text-xs text-ink-gray-5">{{ why(d) }}</p>
						</td>
						<td class="whitespace-nowrap px-3 py-3">
							<Badge :label="label(d)" :theme="theme(d)" />
						</td>
						<td class="px-3 py-3">
							<div v-if="d.original" class="flex flex-col items-start gap-1">
								<FileChip :href="d.original.href" :version="d.original.version" :date="d.original.date" :label="`${d.document_type} v${d.original.version}`" @view="view(d, [d.original])" />
								<span v-if="d.reupload && d.original.status" class="text-[11px] text-ink-gray-5">Was: {{ d.original.status }}</span>
								<FileChip v-for="v in d.between" :key="v.href" :href="v.href" :version="v.version" :date="v.date" :label="`${d.document_type} v${v.version}`" @view="view(d, [v])" />
							</div>
							<span v-else class="text-ink-gray-4">—</span>
						</td>
						<td class="px-3 py-3">
							<FileChip v-if="d.reupload" :href="d.reupload.href" :version="d.reupload.version" :date="d.reupload.date" :label="`${d.document_type} v${d.reupload.version}`" current @view="view(d, [d.reupload])" />
							<span v-else class="text-xs text-ink-gray-4">{{ d.original ? "Not re-uploaded" : "—" }}</span>
						</td>
						<td class="px-4 py-3 sm:pr-5">
							<div class="flex flex-wrap justify-end gap-1.5">
								<!-- the filled form the candidate signs (as on the portal), e.g. to send it by mail -->
								<Button v-if="formKind(d)" size="sm" variant="outline" icon-left="lucide-file-down" label="Download form" :title="`The ${d.document_type} form, filled with the candidate's name and admit card number`" :href="officeLinks.candidateForm(doc.name, formKind(d))" />
								<Button v-if="d.reupload && d.original" size="sm" variant="outline" icon-left="lucide-columns-2" label="Compare" @click="view(d, [d.original, d.reupload])" />
								<span v-if="frozen(d)" class="text-xs text-ink-gray-5">With the reviewer</span>
								<template v-else-if="canWrite && d.file">
									<!-- Still to check: Verify / Not verified. Once decided (Status shows which): Undo, back to To verify. -->
									<template v-if="decided(d)">
										<Button size="sm" variant="outline" icon-left="lucide-rotate-ccw" label="Undo" :title="`Undo: set ${d.document_type} back to To verify`" :loading="row === d.name && busy === 'u'" @click="undo(d)" />
										<!-- a verified document found wrong later (e.g. at reporting) can still be returned -->
										<Button v-if="askable && d.verification_status === 'Verified'" size="sm" variant="subtle" theme="red" icon-left="lucide-undo-2" label="Return for correction" @click="ask(d)" />
									</template>
									<template v-else>
										<Button size="sm" variant="solid" theme="green" icon-left="lucide-check" label="Verify" :loading="row === d.name && busy === 'v'" @click="verify(d)" />
										<Button v-if="askable" size="sm" variant="subtle" theme="red" icon-left="lucide-undo-2" label="Return for correction" @click="ask(d)" />
									</template>
								</template>
							</div>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<p v-if="!rows.length" class="px-3 py-10 text-center text-p-sm text-ink-gray-4">No documents yet.</p>

		<DocPreviewDialog v-model:open="previewOpen" :title="preview.title" :panes="preview.panes" :can-write="canWrite && !!preview.doc?.file && !frozen(preview.doc) && !decided(preview.doc)" @verify="verifyFromPreview" @return="returnFromPreview" />
		<FormDialog v-model:open="returning" :title="`Return ${current?.document_type || 'document'} for correction`" confirm-label="Return for correction" theme="red"
			message="A CLAT Correction Reviewer checks the request first; the candidate gets the correction mail only after approval."
			:fields="[
				{ name: 'remarks', label: 'What is wrong (the candidate sees this once approved)', type: 'textarea', required: true, default: current?.remarks || '' },
				{ name: 'send_now', label: 'Send to the reviewer now (untick to return more documents first; the last one sends them all)', type: 'checkbox', default: true },
			]"
			:submit="(v) => record.run('action_return_document', { row: current.name, remarks: v.remarks, send_now: v.send_now ? 1 : 0 }, v.send_now ? 'Sent to the reviewer.' : 'Marked for correction.')" />
	</SectionCard>
</template>

<script setup>
import { Badge, Button, dialog } from "frappe-ui";
import { computed, ref } from "vue";
import { fmtDT, fmtShort } from "../../../shared/clat/format";
import { officeLinks } from "../../services/office";
import FormDialog from "../common/FormDialog.vue";
import SectionCard from "../common/SectionCard.vue";
import DocPreviewDialog from "./DocPreviewDialog.vue";
import FileChip from "./FileChip.vue";
import { CORRECTION_STAGES, inCorrectionReview } from "../../utils/correction";

const props = defineProps({
	record: { type: Object, required: true }, // useCandidate()
	canWrite: { type: Boolean, default: false },
});
const doc = computed(() => props.record.doc);
const row = ref("");
const busy = ref("");
const returning = ref(false);
const current = ref(null);

const label = (d) =>
	!d.file ? (d.is_mandatory ? "Missing" : "Not uploaded")
	: d.verification_status === "Pending" ? "To verify"
	: d.verification_status === "Not Verified" ? (locked.value ? "With the reviewer" : "To return (not sent yet)")
	: d.verification_status;
const theme = (d) => ({ Verified: "green", "Not Verified": "orange", "Returned for Correction": "red", "Not Applicable": "gray" })[d.verification_status] || (d.file ? "blue" : d.is_mandatory ? "amber" : "gray");

// Original = the first upload (v1). Re-uploaded = the file in use now, when an earlier one was replaced.
// Versions in between (v2 … when replaced more than once) are listed under the original.
const rows = computed(() =>
	(doc.value.documents || []).map((d) => {
		const history = (doc.value.document_history || [])
			.filter((h) => h.document_type === d.document_type && officeLinks.file(h.file))
			.sort((a, b) => a.version - b.version)
			.map((h) => ({ href: officeLinks.file(h.file), version: h.version, date: fmtShort(h.uploaded_on), at: h.uploaded_on, status: h.verification_status, remarks: h.remarks }));
		const now = officeLinks.file(d.file)
			? { href: officeLinks.file(d.file), version: (history.at(-1)?.version || 0) + 1, date: fmtShort(d.uploaded_on), at: d.uploaded_on, status: d.verification_status, remarks: d.remarks }
			: null;
		const original = history[0] || now;
		const reupload = history.length && now ? now : null;
		return { ...d, original, reupload, between: history.slice(1), reuploaded: !!reupload && d.verification_status === "Pending" };
	}),
);
// rows with a form the candidate downloads, signs and uploads
const formKind = (d) =>
	/Annexure-I/.test(d.document_type) ? "annexure" : /^Undertaking: CLAT Admit Card/.test(d.document_type) ? "admit_card_undertaking" : "";
// why a conditional document is asked for, from the candidate's own answer
const why = (d) =>
	d.document_type === "Birth Certificate" && doc.value.dob_on_class_x_marksheet === "No"
		? "Asked because the candidate said the Class X marks card does not show the date of birth."
		: "";
const counts = computed(() => ({
	verified: rows.value.filter((d) => d.verification_status === "Verified").length,
	pending: rows.value.filter((d) => d.file && d.verification_status === "Pending").length,
	returned: rows.value.filter((d) => ["Not Verified", "Returned for Correction"].includes(d.verification_status)).length,
	missing: rows.value.filter((d) => d.is_mandatory && !d.file).length,
}));
const summary = computed(() => {
	const req = rows.value.filter((d) => d.is_mandatory);
	return `${req.filter((d) => d.verification_status === "Verified").length} of ${req.length} required documents verified`;
});

const previewOpen = ref(false);
const preview = ref({ title: "", panes: [], doc: null });
function view(d, files) {
	const pane = (f) => ({
		href: f.href,
		current: f === d.reupload || (!d.reupload && f === d.original),
		title: f === d.reupload ? `Re-uploaded file (v${f.version})` : f === d.original ? `Original file (v${f.version})` : `Earlier file (v${f.version})`,
		meta: [f.at ? `Uploaded ${fmtDT(f.at)}` : "", f.status && f !== d.reupload ? f.status : ""].filter(Boolean).join(" · "),
		remarks: f !== d.reupload ? f.remarks : "",
	});
	preview.value = { title: files.length > 1 ? `${d.document_type}: original and re-upload` : d.document_type, panes: files.map(pane), doc: d };
	previewOpen.value = true;
}

async function verify(d) {
	row.value = d.name;
	busy.value = "v";
	await props.record.tap("action_set_document_status", { row: d.name, status: "Verified" }, `${d.document_type} verified.`);
	busy.value = "";
}
const decided = (d) => ["Verified", "Not Verified", "Returned for Correction"].includes(d.verification_status);
// a correction request is with the reviewer: nothing changes until the review is done
const locked = computed(() => inCorrectionReview(doc.value));
// while a request is with the reviewer only its own documents are frozen; the rest can still be verified
const frozen = (d) => locked.value && !!d.file && ["Not Verified", "Returned for Correction"].includes(d.verification_status);
// a document can be returned at these stages (ALLOWED_FROM["request_documents"]), also after verification
const askable = computed(() => CORRECTION_STAGES.includes(doc.value.status) && !locked.value);
async function undo(d) {
	row.value = d.name;
	busy.value = "u";
	await props.record.tap("action_set_document_status", { row: d.name, status: "Pending" }, `${d.document_type} is back to To verify.`);
	busy.value = "";
}
// ticked rows: only documents still To verify that this user may decide (not frozen with the reviewer)
const selected = ref([]);
const selectable = (d) => props.canWrite && !!d.file && d.verification_status === "Pending" && !frozen(d);
const selectableRows = computed(() => rows.value.filter(selectable));
// a reload (another action, someone else's change) drops ticks on rows that are no longer To verify
const picked = computed(() => selectableRows.value.filter((d) => selected.value.includes(d.name)));
const allPicked = computed(() => selectableRows.value.length > 0 && picked.value.length === selectableRows.value.length);
function toggleAll() {
	selected.value = allPicked.value ? [] : selectableRows.value.map((d) => d.name);
}
function verifySelected() {
	const docs = picked.value;
	if (!docs.length) return;
	dialog.confirm({
		title: `Verify ${docs.length} ${docs.length === 1 ? "document" : "documents"}?`,
		message: `${docs.map((d) => d.document_type).join(", ")}. Verify only documents you have opened and checked.`,
		confirmLabel: "Verify",
		theme: "green",
		onConfirm: async () => {
			busy.value = "bulk";
			try {
				await props.record.run("action_verify_documents", { rows: docs.map((d) => d.name) }, `${docs.length} ${docs.length === 1 ? "document" : "documents"} verified.`);
				selected.value = [];
			} finally {
				busy.value = "";
			}
		},
	});
}
function ask(d) {
	current.value = d;
	returning.value = true;
}
async function verifyFromPreview() {
	previewOpen.value = false;
	await verify(preview.value.doc);
}
function returnFromPreview() {
	previewOpen.value = false;
	ask(preview.value.doc);
}
</script>
