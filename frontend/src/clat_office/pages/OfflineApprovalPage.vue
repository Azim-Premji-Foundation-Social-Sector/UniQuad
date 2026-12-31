<template>
	<!-- /clat-office/offline-approval: bank transfers awaiting approval. Finance ticks the ones found in the
	     bank statement and approves (or rejects) them together. Each runs the payment's own Accept / Reject
	     on the server (slcm.admission.clat.offline_bulk.decide_selected), which checks permission again. -->
	<div>
		<PageHeader title="Offline payment approval" subtitle="Bank transfers awaiting approval: check them against the bank statement, tick and approve or reject them together">
			<template #actions>
				<Button theme="green" icon-left="lucide-file-spreadsheet" label="Approve from Excel" @click="excelOpen = true" />
				<Button icon-left="lucide-refresh-cw" label="Refresh" :loading="list.loading" @click="list.reload()" />
			</template>
		</PageHeader>

		<!-- the same search card as the other office lists -->
		<div class="mb-4 flex flex-wrap items-end gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 shadow-sm">
			<FormControl v-model="search" type="search" placeholder="Name, admit card, UTR or bank" class="w-full sm:w-72" aria-label="Search">
				<template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
			</FormControl>
		</div>

		<ErrorMessage v-if="list.error" :message="list.error" />
		<div v-else-if="!list.data" class="space-y-2"><Skeleton v-for="i in 5" :key="i" class="h-12 w-full" /></div>
		<template v-else>
			<div class="mb-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
				<KpiCard label="Awaiting approval" :value="rows.length" />
				<KpiCard label="Total amount" :value="money(sum(rows))" />
				<KpiCard label="Would complete the fee" :value="rows.filter((r) => r.fee?.completes && !r.fee?.already_paid).length" />
				<KpiCard label="Fee already paid" :value="rows.filter((r) => r.fee?.already_paid).length" />
			</div>
			<p v-if="list.data.more" class="mb-2 text-p-sm text-ink-amber-8">Showing the oldest 500. Decide these first, then refresh for the rest.</p>

			<div v-if="!rows.length" class="rounded-xl border border-dashed border-outline-gray-2 bg-surface-base px-4 py-12 text-center">
				<span class="lucide-circle-check mx-auto mb-2 block size-8 text-ink-gray-4" aria-hidden="true" />
				<p class="text-p-sm text-ink-gray-5">{{ search ? "No transfers match your search." : "No bank transfers waiting for approval." }}</p>
			</div>
			<!-- bulk actions above the table, as on the other office lists: what is ticked and the two decisions -->
			<!-- always shown (buttons off until something is ticked), so the table does not jump on the first tick -->
			<div v-if="rows.length" class="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-xl px-3 py-2" :class="selected.length ? 'bg-clat-accent-soft' : 'bg-surface-gray-2'">
				<span class="text-sm-medium text-ink-gray-8" aria-live="polite">
					<b v-if="selected.length" class="text-clat-accent">{{ selected.length }} selected · {{ money(sum(selected)) }}</b>
					<span v-else class="font-normal text-ink-gray-6">Tick the transfers you found in the bank statement</span>
				</span>
				<div class="flex flex-wrap gap-2">
					<Button v-if="selected.length" variant="ghost" label="Clear selection" @click="ticked = new Set()" />
					<Button theme="red" variant="subtle" icon-left="lucide-x" :label="selected.length ? `Reject ${selected.length}` : 'Reject'" :disabled="!selected.length" @click="ask('Reject')" />
					<Button variant="solid" theme="green" icon-left="lucide-check" :label="selected.length ? `Approve ${selected.length}` : 'Approve'" :disabled="!selected.length" @click="ask('Accept')" />
				</div>
			</div>
			<div v-if="rows.length" class="relative overflow-x-auto rounded-xl border border-outline-gray-2 bg-surface-base shadow-sm">
				<table class="w-full min-w-[980px] text-sm">
					<thead class="bg-surface-gray-1 text-left text-xs text-ink-gray-5">
						<tr>
							<th class="w-10 px-3 py-2.5">
								<Checkbox :model-value="allTicked" aria-label="Tick all shown" @update:model-value="tickAll" />
							</th>
							<th class="px-3 py-2.5 font-normal">Candidate</th>
							<th class="px-3 py-2.5 font-normal">Paid on</th>
							<th class="px-3 py-2.5 font-normal">UTR</th>
							<th class="px-3 py-2.5 text-right font-normal">Amount</th>
							<th class="px-3 py-2.5 font-normal">Paid by</th>
							<th class="px-3 py-2.5 font-normal">If approved</th>
							<th class="px-3 py-2.5 font-normal"><span class="sr-only">Proof and details</span></th>
						</tr>
					</thead>
					<tbody>
						<!-- a click anywhere on the row ticks it, except on its links and buttons -->
						<tr
							v-for="r in rows"
							:key="r.name"
							class="cursor-pointer border-t border-outline-gray-1 align-top"
							:class="ticked.has(r.name) ? 'bg-clat-accent-soft' : 'hover:bg-surface-gray-1'"
							@click="rowClick($event, r.name)"
						>
							<td class="px-3 py-2.5">
								<Checkbox :model-value="ticked.has(r.name)" :aria-label="`Tick ${r.candidate_name} ${r.utr}`" @update:model-value="(on) => tick(r.name, on)" />
							</td>
							<td class="px-3 py-2.5">
								<RouterLink :to="{ name: 'candidate', params: { name: r.candidate } }" class="font-bold text-ink-gray-9 hover:text-clat-accent">{{ r.candidate_name }}</RouterLink>
								<p class="text-xs text-ink-gray-5">{{ r.admit_card_number }} · {{ r.admission_round }}</p>
							</td>
							<td class="whitespace-nowrap px-3 py-2.5 text-ink-gray-8">
								{{ fmtDate(r.payment_date) }}
								<p class="text-xs text-ink-gray-5">sent {{ fmtShort(r.submitted_on) }}</p>
							</td>
							<!-- the UTR is what Finance looks up in the bank statement: readable, and one click selects it -->
							<td class="cursor-text select-all px-3 py-2.5 font-mono text-sm text-ink-gray-9" data-no-tick>{{ r.utr }}</td>
							<td class="whitespace-nowrap px-3 py-2.5 text-right font-medium tabular-nums text-ink-gray-9">{{ money(r.amount) }}</td>
							<td class="px-3 py-2.5 text-ink-gray-8">
								{{ r.account_holder_name }}
								<p class="text-xs text-ink-gray-5">{{ r.bank_name }} · {{ r.ifsc }}</p>
							</td>
							<td class="px-3 py-2.5">
								<template v-if="r.fee">
									<span v-if="r.fee.already_paid" class="inline-flex rounded-full bg-surface-red-2 px-2 py-0.5 text-xs font-medium text-ink-red-8">Fee already paid: reject</span>
									<span v-else-if="r.fee.completes" class="inline-flex rounded-full bg-surface-green-2 px-2 py-0.5 text-xs font-medium text-ink-green-8">Fee paid in full</span>
									<template v-else>
										<span class="inline-flex rounded-full bg-surface-amber-2 px-2 py-0.5 text-xs font-medium text-ink-amber-8">Part payment</span>
										<p class="mt-0.5 text-xs text-ink-gray-5">balance {{ money(r.fee.balance_after) }} of {{ money(r.fee.net_fee_payable) }}</p>
									</template>
								</template>
								<span v-else class="text-xs text-ink-gray-4">-</span>
							</td>
							<td class="whitespace-nowrap px-3 py-2.5 text-right">
								<Button v-if="r.proof" size="sm" variant="ghost" icon-left="lucide-file-search" label="Proof" :href="officeLinks.file(r.proof)" target="_blank" />
								<Button size="sm" variant="ghost" icon="lucide-arrow-up-right" :aria-label="`Open ${r.name}`" :route="{ name: 'record', params: { recordKey: 'offline-payments', name: r.name } }" />
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</template>

		<FormDialog
			v-model:open="dialogOpen"
			:title="action === 'Accept' ? `Approve ${selected.length} bank transfer${selected.length === 1 ? '' : 's'}?` : `Reject ${selected.length} bank transfer${selected.length === 1 ? '' : 's'}?`"
			:message="dialogMessage"
			:fields="dialogFields"
			:confirm-label="action === 'Accept' ? 'Approve' : 'Reject'"
			:theme="action === 'Accept' ? 'green' : 'red'"
			:submit="decide"
		/>
		<OfflineBulkReviewDialog v-model:open="excelOpen" @done="list.reload()" />

		<Dialog v-model:open="resultOpen" title="Done" size="lg">
			<div v-if="result" class="space-y-3 text-p-sm text-ink-gray-8">
				<p v-if="result.queued">{{ result.count }} transfers are being processed in the background. You get a notification when they are done.</p>
				<template v-else>
					<p><b>{{ result.approved }}</b> approved ({{ result.fee_paid }} completed the fee) · <b>{{ result.rejected }}</b> rejected<template v-if="result.skipped"> · {{ result.skipped }} already decided</template></p>
					<div v-if="result.failed.length" class="rounded-lg bg-surface-red-1 p-3">
						<p class="mb-1 font-medium text-ink-red-8">{{ result.failed.length }} could not be done:</p>
						<ul class="list-disc space-y-0.5 pl-5">
							<li v-for="f in result.failed" :key="f.payment">{{ nameOf(f.payment) }}: {{ f.error }}</li>
						</ul>
					</div>
				</template>
			</div>
			<template #actions><div class="flex justify-end"><Button variant="solid" label="OK" @click="resultOpen = false" /></div></template>
		</Dialog>
	</div>
</template>

<script setup>
import { Button, Checkbox, Dialog, ErrorMessage, FormControl, Skeleton } from "frappe-ui";
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import OfflineBulkReviewDialog from "../components/candidate/OfflineBulkReviewDialog.vue";
import FormDialog from "../components/common/FormDialog.vue";
import KpiCard from "../components/common/KpiCard.vue";
import PageHeader from "../components/layout/PageHeader.vue";
import { useAsync } from "../composables/useAsync";
import { officeLinks } from "../services/office";
import { recordsApi } from "../services/records";
import { fmtDate, fmtShort, money } from "../../shared/clat/format";

const search = ref("");
const list = useAsync(() => recordsApi.offlineAwaiting(), { cacheKey: () => "offline-awaiting" });

const rows = computed(() => {
	const all = list.data?.rows || [];
	const q = search.value.trim().toLowerCase();
	if (!q) return all;
	return all.filter((r) => [r.candidate_name, r.admit_card_number, r.utr, r.bank_name, r.account_holder_name].some((v) => String(v || "").toLowerCase().includes(q)));
});
const sum = (list) => list.reduce((t, r) => t + Number(r.amount || 0), 0);

// ticked payments, kept across searches (only rows still awaiting approval count)
// ?tick=a,b: the ones ticked on Offline Payments; read once, so a refresh or Back does not tick them again
const route = useRoute();
const ticked = ref(new Set(String(route.query.tick || "").split(",").filter(Boolean)));
if (route.query.tick) useRouter().replace({ query: { ...route.query, tick: undefined } });
const selected = computed(() => (list.data?.rows || []).filter((r) => ticked.value.has(r.name)));
const allTicked = computed(() => rows.value.length > 0 && rows.value.every((r) => ticked.value.has(r.name)));
function tick(name, on) {
	const s = new Set(ticked.value);
	on ? s.add(name) : s.delete(name);
	ticked.value = s;
}
function rowClick(e, name) {
	// links, buttons, the checkbox itself and the UTR (selected to copy) keep their own click
	if (e.target.closest("a, button, input, label, [data-no-tick]")) return;
	if (window.getSelection()?.toString()) return; // selecting text is not a tick
	tick(name, !ticked.value.has(name));
}
function tickAll(on) {
	const s = new Set(ticked.value);
	for (const r of rows.value) on ? s.add(r.name) : s.delete(r.name);
	ticked.value = s;
}
const nameOf = (payment) => {
	const r = (list.data?.rows || []).find((x) => x.name === payment);
	return r ? `${r.candidate_name} (${r.utr})` : payment;
};

const dialogOpen = ref(false);
const action = ref("Accept");
const dialogMessage = computed(() => {
	if (action.value === "Reject") return "The candidates see your reason on the portal and can send the details again.";
	const paidAlready = selected.value.filter((r) => r.fee?.already_paid).length;
	const full = selected.value.filter((r) => r.fee?.completes && !r.fee?.already_paid).length;
	let msg = `Only approve transfers you found in the bank statement. ${full} will complete the University Fee (receipt and fee received mail); the rest count as part payments.`;
	if (paidAlready) msg += ` ${paidAlready} belong${paidAlready === 1 ? "s" : ""} to candidates whose fee is already paid: they will fail, reject them instead.`;
	return msg;
});
const dialogFields = computed(() => [
	...(action.value === "Reject" ? [{ name: "reason", label: "Reason (shown to the candidates)", type: "textarea", rows: 3, required: true }] : []),
	{ name: "send_mail", label: action.value === "Accept" ? "Send the fee received mails" : "Send the payment not accepted mails", type: "checkbox", default: true },
]);
function ask(a) {
	action.value = a;
	dialogOpen.value = true;
}

const result = ref(null);
const resultOpen = ref(false);
const excelOpen = ref(false);
async function decide({ reason, send_mail }) {
	const names = selected.value.map((r) => r.name);
	result.value = await recordsApi.offlineDecideSelected(names, action.value, reason, send_mail);
	resultOpen.value = true;
	const failed = new Set((result.value.failed || []).map((f) => f.payment));
	ticked.value = new Set(names.filter((n) => failed.has(n)));
	await list.reload();
}
</script>
