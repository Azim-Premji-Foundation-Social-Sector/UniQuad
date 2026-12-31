<template>
	<!-- Fees tab: the University Fee receipts and the fee structure as PDFs (Finance's print formats) -->
	<SectionCard title="Receipts and fee structure" icon="lucide-receipt-text" :description="receiptNo ? `Receipt No. ${receiptNo}` : ''">
		<div class="flex flex-wrap gap-2">
			<template v-for="p in docs" :key="p.kind">
				<Button v-if="p.show" :href="officeLinks.feePdf(doc.name, p.kind)" target="_blank" icon-left="lucide-file-down" :label="p.label" />
			</template>
		</div>
		<p v-if="!docs.some((p) => p.show)" class="text-p-sm text-ink-gray-5">The receipts appear once the University Fee is paid; the fee structure once a fee is set.</p>
		<!-- every bank transfer the candidate sent, highlighted: the amount or "Open" goes to its own record -->
		<div v-if="offline.length" class="mt-4 overflow-hidden rounded-lg border border-outline-gray-2">
			<div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b border-outline-gray-2 bg-clat-accent-soft px-4 py-2.5">
				<h3 class="flex items-center gap-2 text-base-semibold text-clat-accent">
					<span class="lucide-landmark size-4 shrink-0" aria-hidden="true" />
					Offline payments from the candidate ({{ offline.length }})
				</h3>
				<!-- paid in parts: accepted transfers so far against the fee -->
				<p v-if="!paid && doc.offline_received" class="text-p-sm text-ink-gray-7" title="Booked as paid when the accepted transfers reach the fee">
					Received {{ money(doc.offline_received) }} of {{ money(doc.net_fee_payable) }} ·
					<b>balance {{ money(Math.max((doc.net_fee_payable || 0) - doc.offline_received, 0)) }}</b>
				</p>
			</div>
			<ul class="divide-y divide-outline-gray-1" aria-label="Offline payments">
				<li v-for="p in offline" :key="p.name" class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3" :class="p.status === 'Pending Verification' ? 'bg-surface-amber-1' : 'hover:bg-surface-gray-1'">
					<div class="flex min-w-0 flex-wrap items-baseline gap-x-6 gap-y-1">
						<RouterLink :to="record(p)" class="whitespace-nowrap text-lg-semibold tabular-nums text-clat-accent hover:underline sm:w-28" :aria-label="`Open ${money(p.amount)}, UTR ${p.utr}`">{{ money(p.amount) }}</RouterLink>
						<div class="min-w-0">
							<div class="break-all text-base-medium text-ink-gray-9">UTR {{ p.utr }}</div>
							<div class="mt-0.5 text-p-sm text-ink-gray-6">{{ fmtDate(p.payment_date) }} · {{ p.bank_name }}<template v-if="p.status === 'Accepted' && p.receipt_number"> · Receipt No. {{ p.receipt_number }}</template></div>
						</div>
					</div>
					<div class="flex flex-wrap items-center gap-2">
						<Badge size="lg" :theme="offlineTheme(p.status)" :label="offlineLabel(p.status)" />
						<!-- each approved transfer has its own Electronic Fee Receipt, part payments included -->
						<Button v-if="p.status === 'Accepted' && p.receipt_number" icon-left="lucide-file-down" label="E-Receipt" :href="officeLinks.paymentReceipt(p.name)" target="_blank" />
						<Button variant="solid" icon-right="lucide-arrow-right" :label="p.status === 'Pending Verification' ? 'Check' : 'Open'" :route="record(p)" />
					</div>
				</li>
			</ul>
		</div>
	</SectionCard>
</template>

<script setup>
import { Badge, Button } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { fmtDate, money } from "../../../shared/clat/format";
import { offlineLabel, offlineTheme } from "../../config/statuses";
import { recordsApi } from "../../services/records";
import { officeLinks } from "../../services/office";
import SectionCard from "../common/SectionCard.vue";

const props = defineProps({ doc: { type: Object, required: true } }); // the candidate
const offline = ref([]);
watch(
	() => [props.doc.name, props.doc.modified],
	async () => {
		try {
			offline.value = (await recordsApi.candidateOfflinePayments(props.doc.name)).rows;
		} catch {
			offline.value = []; // no read access to offline payments: nothing to show
		}
	},
	{ immediate: true },
);
const record = (p) => ({ name: "record", params: { recordKey: "offline-payments", name: p.name } });
const paid = computed(() => props.doc.university_fee_status === "Paid");
const receiptNo = computed(() => props.doc.receipt_number || "");
// a fee paid by bank transfers alone: its receipt number is the first transfer's and each transfer has its
// own Electronic Fee Receipt (listed below), so there is none for the fee as a whole
const byTransfers = computed(() => paid.value && !!receiptNo.value && offline.value.some((p) => p.status === "Accepted" && p.receipt_number === receiptNo.value));
// same conditions as the desk form's Fee menu (clat_admission_candidate.js add_fee_buttons)
const docs = computed(() => [
	{ kind: "e_receipt", label: "Electronic Fee Receipt", show: paid.value && !byTransfers.value },
	{ kind: "receipt", label: "Fee Receipt", show: paid.value },
	{ kind: "certificate", label: "Fee Structure", show: !!props.doc.total_fee },
]);
</script>
