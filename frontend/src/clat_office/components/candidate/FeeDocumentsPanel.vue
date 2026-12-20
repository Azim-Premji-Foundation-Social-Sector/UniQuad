<template>
	<!-- Fees tab: the University Fee receipts and the fee structure as PDFs (Finance's print formats) -->
	<SectionCard title="Receipts and fee structure" icon="lucide-receipt-text" :description="receiptNo ? `Receipt No. ${receiptNo}` : ''">
		<div class="flex flex-wrap gap-2">
			<template v-for="p in docs" :key="p.format">
				<Button v-if="p.show" :href="officeLinks.pdf(doc.name, p.format)" target="_blank" icon-left="lucide-file-down" :label="p.label" />
			</template>
		</div>
		<p v-if="!docs.some((p) => p.show)" class="text-p-sm text-ink-gray-5">The receipts appear once the University Fee is paid; the fee structure once a fee is set.</p>
		<div v-if="offline.length" class="mt-4 border-t border-outline-gray-1 pt-3">
			<div class="mb-2 text-sm-medium text-ink-gray-8">Offline payment details from the candidate</div>
			<!-- paid in parts: accepted transfers so far against the fee -->
			<p v-if="!paid && doc.offline_received" class="mb-2 text-p-sm text-ink-gray-7">
				Received by bank transfer {{ money(doc.offline_received) }} of {{ money(doc.net_fee_payable) }} ·
				<b>balance {{ money(Math.max((doc.net_fee_payable || 0) - doc.offline_received, 0)) }}</b> (booked as paid when the accepted transfers reach the fee)
			</p>
			<ul class="divide-y divide-outline-gray-1">
				<li v-for="p in offline" :key="p.name" class="flex flex-wrap items-center justify-between gap-2 py-2 text-p-sm">
					<span class="text-ink-gray-8">{{ money(p.amount) }} · UTR {{ p.utr }} · {{ fmtDate(p.payment_date) }} · {{ p.bank_name }}<template v-if="p.status === 'Accepted' && p.receipt_number"> · Receipt No. {{ p.receipt_number }}</template></span>
					<span class="flex items-center gap-2">
						<!-- each approved transfer has its own Electronic Fee Receipt, part payments included -->
						<Button v-if="p.status === 'Accepted' && p.receipt_number" size="sm" icon-left="lucide-file-down" label="E-Receipt" :href="officeLinks.paymentReceipt(p.name)" target="_blank" />
						<Badge :theme="offlineTheme(p.status)" :label="offlineLabel(p.status)" />
						<Button size="sm" :label="p.status === 'Pending Verification' ? 'Check' : 'Open'" :route="{ name: 'record', params: { recordKey: 'offline-payments', name: p.name } }" />
					</span>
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
const paid = computed(() => props.doc.university_fee_status === "Paid");
const receiptNo = computed(() => props.doc.receipt_number || "");
// a fee paid by bank transfers alone: its receipt number is the first transfer's and each transfer has its
// own Electronic Fee Receipt (listed below), so there is none for the fee as a whole
const byTransfers = computed(() => paid.value && !!receiptNo.value && offline.value.some((p) => p.status === "Accepted" && p.receipt_number === receiptNo.value));
// same conditions as the desk form's Fee menu (clat_admission_candidate.js add_fee_buttons)
const docs = computed(() => [
	{ format: "CLAT Electronic Fee Receipt", label: "Electronic Fee Receipt", show: paid.value && !byTransfers.value },
	{ format: "CLAT Fee Receipt", label: "Fee Receipt", show: paid.value },
	{ format: "CLAT Fee Certificate", label: "Fee Structure", show: !!props.doc.total_fee },
]);
</script>
