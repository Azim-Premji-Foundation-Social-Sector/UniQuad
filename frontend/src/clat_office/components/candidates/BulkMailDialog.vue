<template>
	<!-- Candidates → Send mail: a CLAT template (or a mail written here), changed for this send only,
	     with files attached; one personal mail per candidate (bulk_mail.send_bulk_mail). The ticked
	     candidates come in as recipients; more are added or removed here. -->
	<Dialog v-model:open="open" :title="count ? `Send mail to ${count} candidate${count === 1 ? '' : 's'}` : 'Send mail'" size="5xl">
		<div v-if="result" class="space-y-3">
			<Alert v-if="result.queued" theme="blue" :title="`Sending to ${result.count} candidates in the background. You will get a notification when it is done.`" />
			<template v-else>
				<Alert :theme="result.failed.length ? 'amber' : 'green'" :title="`Sent to ${result.done} candidate${result.done === 1 ? '' : 's'}${result.failed.length ? `, not sent to ${result.failed.length}` : ''}.`" />
				<ul v-if="result.failed.length" class="max-h-64 space-y-1 overflow-y-auto rounded-4 bg-surface-gray-1 p-3 text-p-sm">
					<li v-for="f in result.failed" :key="f.name"><b>{{ label(f.name) }}</b>: {{ f.error }}</li>
				</ul>
			</template>
		</div>
		<RecipientPicker v-if="!result" v-model="recipients" v-model:labels="names" :max="options.data?.max_candidates || 1000" :disabled="sending || confirming" class="mb-4" />
		<div v-if="!result" class="grid gap-5 lg:grid-cols-2">
			<div class="min-w-0 space-y-3">
				<ErrorMessage v-if="options.error" :message="options.error" />
				<FormControl v-model="template" type="select" label="Mail template" :options="templateOptions" :disabled="sending" />
				<div>
					<div class="mb-1 text-xs text-ink-gray-5">Subject</div>
					<input ref="subjectEl" v-model="subject" :readonly="sending" maxlength="300" class="w-full rounded-4 border border-outline-gray-2 bg-surface-gray-2 px-2 py-1.5 text-base" aria-label="Subject" @focus="target = 'subject'" />
				</div>
				<div>
					<div class="mb-1 flex items-end justify-between gap-2">
						<div class="text-xs text-ink-gray-5">Mail text</div>
						<!-- adds at the cursor of the subject or the mail text, whichever was clicked last -->
						<div class="w-56 shrink-0">
							<FormControl type="select" :model-value="''" :options="insertOptions" placeholder="Insert field…" :disabled="sending" @update:model-value="insert" />
						</div>
					</div>
					<CodeArea ref="bodyArea" v-model="body" :readonly="sending" height="300px" @focus="target = 'body'" />
					<p class="mt-1 text-xs text-ink-gray-5">Changes here are for this mail only; the saved template stays as it is. Parts in &#123;&#123; &#125;&#125; are filled in for each candidate.</p>
				</div>
				<AttachmentPicker v-model="files" :max-files="options.data?.max_attachments || 5" :max-mb="options.data?.max_attachment_mb || 10" :disabled="sending" />
			</div>
			<div class="min-w-0 space-y-3">
				<FormControl v-model="previewName" type="select" label="Preview as" :options="previewOptions" />
				<ErrorMessage v-if="preview.error || preview.data?.error" :message="preview.error || preview.data?.error" />
				<template v-if="preview.data && !preview.data.error">
					<div class="rounded-4 bg-surface-gray-1 px-3 py-2 text-sm"><span class="text-ink-gray-5">Subject: </span><b>{{ preview.data.subject }}</b></div>
					<EditablePreview :html="preview.data.html" class="!h-[380px]" />
				</template>
				<p v-else-if="!count" class="py-10 text-center text-p-sm text-ink-gray-4">Add candidates to see the mail as they get it.</p>
				<p v-else-if="!body.trim()" class="py-10 text-center text-p-sm text-ink-gray-4">Choose a template or write the mail to see it here.</p>
			</div>
		</div>
		<ErrorMessage v-if="error" class="mt-3" :message="error" />
		<template #actions>
			<div v-if="result" class="flex justify-end">
				<Button label="Close" @click="open = false" />
			</div>
			<div v-else-if="confirming" class="flex flex-wrap items-center justify-end gap-2">
				<span class="text-p-sm text-ink-gray-8">Send this mail{{ files.length ? ` with ${files.length} attachment${files.length === 1 ? "" : "s"}` : "" }} to {{ count }} candidate{{ count === 1 ? "" : "s" }}? This cannot be undone.</span>
				<Button label="Back" :disabled="sending" @click="confirming = false" />
				<Button variant="solid" icon-left="lucide-send" label="Send now" :loading="sending" @click="send" />
			</div>
			<div v-else class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" icon-left="lucide-send" :label="`Send to ${count}`" :disabled="!canSend" @click="review" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Alert, Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import { computed, nextTick, ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { MAIL_FIELDS } from "../../config/mailFields";
import { useAsync } from "../../composables/useAsync";
import { officeApi } from "../../services/office";
import CodeArea from "../mail/CodeArea.vue";
import EditablePreview from "../mail/EditablePreview.vue";
import AttachmentPicker from "./AttachmentPicker.vue";
import RecipientPicker from "./RecipientPicker.vue";

const props = defineProps({
	names: { type: Array, required: true }, // candidate IDs
	labels: { type: Object, default: () => ({}) }, // ID -> "Name (admit card)" for the rows on screen
});
const emit = defineEmits(["done"]);
const open = defineModel("open", { type: Boolean, default: false });

const BLANK = "__blank__";
const recipients = ref([]); // the ticked rows when the dialog opens; edited in the dialog only
const names = ref({}); // ID -> "Name (admit card)": the list's rows plus candidates added here
const count = computed(() => recipients.value.length);
const template = ref(BLANK);
const subject = ref("");
const body = ref("");
const files = ref([]);
const target = ref("body");
const subjectEl = ref(null);
const bodyArea = ref(null);
const previewName = ref("");
const confirming = ref(false);
const sending = ref(false);
const error = ref("");
const result = ref(null);

const options = useAsync(() => officeApi.bulkMailOptions(), { immediate: false });
const templateOptions = computed(() => [
	{ label: "Write my own mail", value: BLANK },
	...(options.data?.templates || []).map((t) => ({ label: t.name.replace(/^CLAT - /, ""), value: t.name })),
]);
const insertOptions = MAIL_FIELDS.flatMap((g) => g.items.map(([l, code]) => ({ label: `${g.group} · ${l}`, value: code })));
const label = (n) => names.value[n] || n;
const previewOptions = computed(() => recipients.value.slice(0, 200).map((n) => ({ label: label(n), value: n })));
const canSend = computed(() => count.value > 0 && subject.value.trim() && body.value.trim() && !preview.data?.error);

watch(open, (o) => {
	if (!o) return;
	recipients.value = [...props.names];
	names.value = { ...props.labels };
	template.value = BLANK;
	subject.value = "";
	body.value = "";
	files.value = [];
	previewName.value = recipients.value[0] || "";
	confirming.value = false;
	error.value = "";
	result.value = null;
	preview.data = null;
	if (!options.data) options.reload();
});

watch(recipients, (list) => {
	confirming.value = false;
	if (!list.includes(previewName.value)) previewName.value = list[0] || "";
});

let loadSeq = 0;
watch(template, async (name) => {
	error.value = "";
	confirming.value = false;
	if (!open.value || name === BLANK) return;
	const mine = ++loadSeq;
	try {
		const t = await officeApi.bulkMailTemplate(name);
		if (mine !== loadSeq) return; // another template was picked meanwhile
		subject.value = t.subject;
		body.value = t.body;
	} catch (err) {
		error.value = errorMessage(err);
	}
});

async function insert(code) {
	if (!code) return;
	const isSubject = target.value === "subject";
	const el = isSubject ? subjectEl.value : bodyArea.value?.el;
	const text = isSubject ? subject.value : body.value;
	const at = el?.selectionStart ?? text.length;
	const end = el?.selectionEnd ?? at;
	const next = text.slice(0, at) + code + text.slice(end);
	if (isSubject) subject.value = next;
	else body.value = next;
	await nextTick();
	if (el) {
		el.focus();
		el.selectionStart = el.selectionEnd = at + code.length;
	}
}

// the mail as the chosen candidate would get it (rendered on the server, not sent)
const preview = useAsync(() => officeApi.previewMail(subject.value, body.value, previewName.value), { immediate: false });
let timer;
watch([subject, body, previewName], () => {
	clearTimeout(timer);
	confirming.value = false;
	if (!open.value || !body.value.trim() || !previewName.value) {
		preview.data = null;
		return;
	}
	timer = setTimeout(() => preview.reload(), 500);
});

function review() {
	error.value = "";
	confirming.value = true;
}
async function send() {
	sending.value = true;
	error.value = "";
	try {
		result.value = await officeApi.sendBulkMail(recipients.value, {
			subject: subject.value,
			body: body.value,
			attachments: files.value.map((f) => f.file_url),
			template: template.value === BLANK ? "" : template.value,
		});
		emit("done");
	} catch (err) {
		error.value = errorMessage(err);
		confirming.value = false;
	} finally {
		sending.value = false;
	}
}
</script>
