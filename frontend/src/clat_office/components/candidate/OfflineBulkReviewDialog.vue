<template>
	<!-- Finance: approve / reject bank transfers in bulk from a sheet (offline_bulk.review_offline_sheet).
	     Download the transfers awaiting approval, fill Action (Approve / Reject) and Reason, upload, check
	     the preview, then apply. Each row runs the same Accept / Reject as the payment's own buttons. -->
	<Dialog v-model:open="open" title="Approve bank transfers from Excel" size="3xl">
		<div class="space-y-4">
			<ol class="list-decimal space-y-1 pl-5 text-p-sm text-ink-gray-7">
				<li>Download the sheet of transfers awaiting approval.</li>
				<li>Check each against the bank statement. In <b>Action</b> write <b>Approve</b> or <b>Reject</b>; for a rejection, write the <b>Reason</b> (the candidate sees it). Leave Action empty to skip a row.</li>
				<li>Upload it, check the preview, then apply.</li>
			</ol>
			<Button icon-left="lucide-download" label="Download transfers awaiting approval" :href="recordLinks.offlineReviewSheet" />
			<div>
				<input ref="pick" type="file" accept=".csv,.xlsx" class="hidden" @change="choose" />
				<Button icon-left="lucide-paperclip" :label="file ? 'Change file' : 'Choose filled sheet'" @click="pick?.click()" />
				<span v-if="file" class="ml-2 text-sm text-ink-gray-7">{{ file.name }}</span>
			</div>
			<FormControl v-model="sendMail" type="checkbox" label="Send the candidates the usual mails (fee received / not accepted)" />
			<ErrorMessage v-if="error" :message="error" />

			<template v-if="preview">
				<p class="text-p-sm text-ink-gray-8">
					<b>{{ preview.summary.approve }}</b> to approve · <b>{{ preview.summary.reject }}</b> to reject ·
					{{ preview.summary.skipped }} skipped · <span :class="preview.summary.errors ? 'text-ink-red-4' : ''">{{ preview.summary.errors }} with a problem</span>
				</p>
				<div class="max-h-80 overflow-auto rounded-5 border border-outline-gray-2">
					<table class="w-full text-sm">
						<thead class="sticky top-0 bg-surface-gray-1 text-left text-xs text-ink-gray-5">
							<tr>
								<th class="px-2 py-1.5 font-normal">Row</th>
								<th class="px-2 py-1.5 font-normal">Payment</th>
								<th class="px-2 py-1.5 font-normal">Candidate</th>
								<th class="px-2 py-1.5 font-normal">UTR</th>
								<th class="px-2 py-1.5 text-right font-normal">Amount</th>
								<th class="px-2 py-1.5 font-normal">Action</th>
								<th class="px-2 py-1.5 font-normal">Result</th>
							</tr>
						</thead>
						<tbody>
							<tr v-for="r in preview.rows" :key="r.row" class="border-t border-outline-gray-1">
								<td class="px-2 py-1.5 text-ink-gray-5">{{ r.row }}</td>
								<td class="px-2 py-1.5">{{ r.payment || "-" }}</td>
								<td class="px-2 py-1.5">{{ r.candidate_name || "-" }}</td>
								<td class="px-2 py-1.5 tabular-nums">{{ r.utr || "-" }}</td>
								<td class="px-2 py-1.5 text-right tabular-nums">{{ r.amount ? money(r.amount) : "-" }}</td>
								<td class="px-2 py-1.5">{{ r.skip ? "-" : r.action === "Accept" ? "Approve" : r.action || "?" }}</td>
								<td class="px-2 py-1.5" :class="r.error ? 'text-ink-red-4' : r.skip ? 'text-ink-gray-5' : 'text-ink-green-7'">
									{{ r.error || (r.skip ? "Skipped (no action)" : "Ready") }}
								</td>
							</tr>
						</tbody>
					</table>
				</div>
			</template>

			<div v-if="result" class="rounded-5 border border-outline-gray-2 p-3 text-p-sm">
				<p v-if="result.queued">{{ result.rows }} decisions are running in the background. You'll get a notification when they're done.</p>
				<template v-else>
					<p class="text-ink-gray-9">
						Approved {{ result.approved || 0 }} (fee now paid for {{ result.fee_paid || 0 }}), rejected {{ result.rejected || 0 }}, failed {{ (result.failed || []).length }}.
					</p>
					<ul v-if="result.failed?.length" class="mt-2 space-y-1 text-ink-red-4">
						<li v-for="e in result.failed" :key="e.row">Row {{ e.row }}: {{ e.error }}</li>
					</ul>
				</template>
			</div>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Close" @click="open = false" />
				<Button v-if="!preview || result" icon-left="lucide-eye" label="Preview" :loading="busy" :disabled="!file" @click="check" />
				<Button v-else variant="solid" icon-left="lucide-check-check" :label="`Apply ${ready} decision${ready === 1 ? '' : 's'}`" :loading="busy" :disabled="!ready" @click="apply" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { money } from "../../../shared/clat/format";
import { errorMessage } from "../../../shared/clat/notify";
import { recordLinks, recordsApi } from "../../services/records";

const emit = defineEmits(["done"]);
const open = defineModel("open", { type: Boolean, default: false });
const pick = ref(null);
const file = ref(null);
const fileUrl = ref("");
const sendMail = ref(true);
const busy = ref(false);
const error = ref("");
const preview = ref(null);
const result = ref(null);
const ready = computed(() => (preview.value ? preview.value.summary.approve + preview.value.summary.reject : 0));

function reset() {
	file.value = null;
	fileUrl.value = "";
	error.value = "";
	preview.value = null;
	result.value = null;
}
watch(open, (o) => o && reset());

function choose(e) {
	reset();
	file.value = e.target.files?.[0] || null;
	e.target.value = ""; // the same file can be chosen again after editing it
}

async function check() {
	busy.value = true;
	error.value = "";
	result.value = null;
	try {
		fileUrl.value = fileUrl.value || (await recordsApi.uploadFile(file.value));
		preview.value = await recordsApi.reviewOfflineSheet(fileUrl.value, false);
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}

async function apply() {
	busy.value = true;
	error.value = "";
	try {
		// the server reads the sheet again and checks every row again before acting
		result.value = await recordsApi.reviewOfflineSheet(fileUrl.value, true, sendMail.value);
		preview.value = null; // the result replaces the preview; a new sheet starts with Preview again
		file.value = null;
		fileUrl.value = "";
		emit("done");
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}
</script>
