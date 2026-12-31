<template>
	<!-- A CLAT mail template the office can change without knowing the template syntax: plain-word
	     "Insert field" at the cursor, and a live preview with a real candidate (office.preview_mail_template) -->
	<div class="space-y-4">
		<!-- after the template loads: until then the access isn't known (no "View only" flash) -->
		<Alert v-if="doc && canWrite === true" theme="blue" title="Change the words freely. Keep the parts in {{ }} and {% %}: they fill in each candidate's details. Use “Insert field” to add one." />
		<Alert v-else-if="doc && canWrite === false" theme="amber" title="View only: mail templates are changed by a System Manager or NLSIU Admin." />
		<ErrorMessage v-if="loadError" :message="loadError" />
		<!-- loading: the Edit and Preview cards in grey -->
		<div v-if="!doc && !loadError" class="grid gap-4 xl:grid-cols-2" role="status" aria-busy="true">
			<span class="sr-only">Loading the mail template…</span>
			<div v-for="i in 2" :key="i" class="space-y-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm sm:p-5">
				<Skeleton class="h-5 w-24" />
				<Skeleton class="h-8 w-full" />
				<Skeleton class="h-72 w-full" />
			</div>
		</div>
		<div v-if="doc" class="grid gap-4 xl:grid-cols-2">
			<SectionCard title="Edit" icon="lucide-pencil">
				<div class="space-y-3">
					<FormControl v-model="doc.enabled" type="checkbox" label="Enabled" :disabled="!canWrite" />
					<div>
						<div class="mb-1 text-xs text-ink-gray-5">Subject</div>
						<input ref="subjectEl" v-model="doc.subject" :readonly="!canWrite" class="w-full rounded-4 border border-outline-gray-2 bg-surface-gray-2 px-2 py-1.5 text-base" @focus="target = 'subject'" />
					</div>
					<div>
						<div class="mb-1 flex flex-wrap items-end justify-between gap-2">
							<div class="text-xs text-ink-gray-5">Mail text</div>
							<FormControl v-if="canWrite" type="select" :model-value="''" :options="insertOptions" placeholder="Insert field…" class="w-64" @update:model-value="insert" />
						</div>
						<CodeArea ref="bodyArea" v-model="doc.response_html" :readonly="!canWrite" @focus="target = 'body'" />
						<div class="mt-1 flex flex-wrap gap-3 text-xs text-ink-gray-5">
							<span><b class="text-[#a1182f]">&lt;p&gt;</b> layout</span>
							<span><b class="text-[#b25d00]">&#123;&#123; field &#125;&#125;</b> filled in per candidate</span>
							<span><b class="text-[#6d3bbf]">&#123;% if %&#125;</b> shown only when…</span>
							<span><b class="text-[#1d7a3a]">"…"</b> link / style</span>
						</div>
						<p v-if="canWrite" class="mt-1 text-xs text-ink-gray-5">Insert field adds at the cursor of the subject or the mail text, whichever you clicked last.</p>
					</div>
					<div v-if="canWrite" class="flex flex-wrap items-center gap-2">
						<Button variant="solid" icon-left="lucide-save" label="Save" :loading="saving" :disabled="!dirty" @click="save" />
						<Button icon-left="lucide-undo-2" label="Undo" :disabled="!past.length" title="Undo (Ctrl+Z in the preview)" @click="undo" />
						<Button icon-left="lucide-redo-2" label="Redo" :disabled="!future.length" title="Redo (Ctrl+Shift+Z or Ctrl+Y in the preview)" @click="redo" />
						<Button icon-left="lucide-rotate-ccw" label="Discard changes" :disabled="!dirty" @click="load" />
						<span v-if="dirty" class="text-sm text-ink-amber-7">Not saved</span>
					</div>
				</div>
			</SectionCard>
			<SectionCard title="Preview" icon="lucide-eye" :description="preview.data ? `As ${preview.data.candidate_name} (${preview.data.candidate}) would get it` : ''">
				<div class="space-y-3">
					<LinkInput v-model="previewCandidate" doctype="CLAT Admission Candidate" placeholder="Preview with another candidate…" />
					<ErrorMessage v-if="preview.error || preview.data?.error" :message="preview.error || preview.data?.error" />
					<template v-if="preview.data && !preview.data.error">
						<div class="rounded-4 bg-surface-gray-1 px-3 py-2 text-sm"><span class="text-ink-gray-5">Subject: </span><b>{{ preview.data.subject }}</b></div>
						<!-- the rendered mail in a frame without scripts; its wording can be changed in place -->
						<p v-if="canWrite" class="text-xs text-ink-gray-5">You can also click into the mail below and change the wording there (Enter adds a new line). Names, dates and links filled in per candidate change only on the left.</p>
						<Alert v-if="previewNote" theme="amber" :title="previewNote" />
						<EditablePreview :html="preview.data.html" :editable="canWrite" @edit="previewEdit" @newline="previewNewline" @undo="undo" @redo="redo" @focus="typingInPreview = true" @blur="previewBlur" />
					</template>
				</div>
			</SectionCard>
		</div>
	</div>
</template>

<script setup>
import { Alert, Button, ErrorMessage, FormControl, Skeleton, toast } from "frappe-ui";
import { computed, nextTick, ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import SectionCard from "../common/SectionCard.vue";
import LinkInput from "../records/LinkInput.vue";
import CodeArea from "./CodeArea.vue";
import EditablePreview from "./EditablePreview.vue";
import { applyPreviewEdit, insertLineBreak } from "../../utils/templateSyntax";
import { MAIL_FIELDS } from "../../config/mailFields";
import { useAsync } from "../../composables/useAsync";
import { officeApi } from "../../services/office";
import { loadMeta } from "../../stores/meta";

const props = defineProps({ name: { type: String, required: true } });
const doc = ref(null);
const saved = ref("");
const loadError = ref("");
const saving = ref(false);
const target = ref("body");
const subjectEl = ref(null);
const bodyArea = ref(null);
const typingInPreview = ref(false);
const previewNote = ref("");
// the editor's own undo history of subject + mail text (preview edits, Enter, Insert field, typing)
const past = ref([]);
const future = ref([]);
let lastPush = 0;
let restoring = false;
const state = () => ({ subject: doc.value?.subject || "", body: doc.value?.response_html || "" });
const previewCandidate = ref("");
const canWrite = ref(null); // null until known: read-only meanwhile, and neither notice shows
loadMeta("mail-templates").then((m) => (canWrite.value = !!m?.can?.write)).catch(() => (canWrite.value = false));

const insertOptions = MAIL_FIELDS.flatMap((g) => g.items.map(([label, code]) => ({ label: `${g.group} · ${label}`, value: code })));
const snapshot = (d) => JSON.stringify([d.subject, d.response_html, !!d.enabled]);
const dirty = computed(() => doc.value && snapshot(doc.value) !== saved.value);

async function load() {
	loadError.value = "";
	try {
		const d = await officeApi.mailTemplate(props.name);
		d.enabled = !!d.enabled;
		doc.value = d;
		saved.value = snapshot(d);
		past.value = [];
		future.value = [];
	} catch (e) {
		loadError.value = errorMessage(e);
	}
}
load();

async function insert(code) {
	if (!code || !doc.value) return;
	const field = target.value === "subject" ? "subject" : "response_html";
	const el = target.value === "subject" ? subjectEl.value : bodyArea.value?.el;
	const text = doc.value[field] || "";
	const at = el && el.selectionStart != null ? el.selectionStart : text.length;
	const end = el && el.selectionEnd != null ? el.selectionEnd : at;
	doc.value[field] = text.slice(0, at) + code + text.slice(end);
	await nextTick();
	if (el) {
		el.focus();
		el.selectionStart = el.selectionEnd = at + code.length;
	}
}

const preview = useAsync(() =>
	officeApi.previewMail(doc.value?.subject || "", doc.value?.response_html || "", previewCandidate.value),
{ immediate: false });
let timer;
watch(() => doc.value && [doc.value.subject, doc.value.response_html, previewCandidate.value], () => {
	clearTimeout(timer);
	// not while typing in the preview itself (a reload would move the cursor); it refreshes on leaving it
	timer = setTimeout(() => doc.value && !typingInPreview.value && preview.reload(), 500);
}, { deep: true, immediate: true });
// remember the text before each change; quick typing (under a second apart) is one undo step
watch(() => doc.value && [doc.value.subject, doc.value.response_html], (now, before) => {
	if (!before || !now || restoring) return;
	const t = Date.now();
	if (t - lastPush > 1000) past.value.push({ subject: before[0] || "", body: before[1] || "" });
	lastPush = t;
	future.value = [];
});
function restore(to) {
	restoring = true;
	doc.value.subject = to.subject;
	doc.value.response_html = to.body;
	lastPush = 0;
	typingInPreview.value = false;
	preview.reload();
	nextTick(() => (restoring = false));
}
function undo() {
	if (!past.value.length) return;
	future.value.push(state());
	restore(past.value.pop());
}
function redo() {
	if (!future.value.length) return;
	past.value.push(state());
	restore(future.value.pop());
}

/** A change typed in the preview, written into the template (or undone when it cannot be placed). */
function previewEdit({ before, after, revert }) {
	const next = applyPreviewEdit(doc.value.response_html || "", before, after);
	if (next === null) {
		revert();
		previewNote.value = "That part is filled in for each candidate (or appears more than once): change it on the left.";
		return;
	}
	previewNote.value = "";
	doc.value.response_html = next;
}
/** Enter in the preview: a line break in the template at that point; the preview shows it at once. */
function previewNewline(at) {
	const next = at && insertLineBreak(doc.value.response_html || "", at.text, at.offset);
	if (!next) {
		previewNote.value = "A new line can be added inside the wording only (not in a name, date or link): or add it on the left.";
		return;
	}
	previewNote.value = "";
	doc.value.response_html = next;
	typingInPreview.value = false;
	preview.reload();
}
function previewBlur() {
	typingInPreview.value = false;
	preview.reload();
}

async function save() {
	saving.value = true;
	try {
		await officeApi.saveMailTemplate(props.name, { subject: doc.value.subject, response_html: doc.value.response_html, enabled: doc.value.enabled ? 1 : 0, use_html: 1 });
		saved.value = snapshot(doc.value);
		toast.success("Mail template saved.");
	} catch (e) {
		toast.error(errorMessage(e));
	} finally {
		saving.value = false;
	}
}
</script>
