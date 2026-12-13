<template>
	<div class="space-y-4">
		<PageHeader title="Fees & Payments">
			<template v-if="data && !data.portal_error" #actions>
				<span class="text-xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Academic Year</span>
				<Select v-if="years.length > 1" v-model="year" class="w-52 max-w-full" :options="yearOptions" aria-label="Academic Year" aria-describedby="fee-ay-hint" />
				<span v-else class="text-sm-semibold text-ink-gray-9">{{ years.length ? academicYear(years[0]) : "—" }}</span>
			</template>
		</PageHeader>
		<p v-if="years.length > 1" id="fee-ay-hint" class="-mt-2 text-xs text-ink-gray-5" aria-live="polite">
			Summary figures and outstanding dues cover all academic years; invoice, payment and charge lists are filtered.
		</p>

		<PageSkeleton v-if="page.loading && !data" :blocks="['hero', 'table-6']" what="your fees" />
		<LoadError
			v-else-if="(page.error && !data) || data?.portal_error"
			what="fee data"
			:error="page.error"
			:loading="page.loading"
			hint="Please retry, or contact support."
			@retry="page.reload()"
		/>

		<template v-else-if="data">
			<p class="hidden print:block">Fee summary for {{ data.student.full_name }} ({{ data.student.student_id }}) · printed {{ data.printed_on }}</p>
			<StudentFeeCard :student="data.student" :show-dues="data.summary_ok" :has-dues="data.has_any_dues" />
			<FeeNotices :notices="data.notices" />

			<div v-if="!data.has_any_fee_records" class="sp-card">
				<EmptyState icon="lucide-receipt" title="No fee details yet" description="Your programme fee will appear here once the Finance Office has set up your record." />
			</div>

			<template v-else>
				<SectionCard title="Summary" icon="lucide-list" flush>
					<template v-if="data.counts.show" #actions>
						<span class="text-xs text-ink-gray-6">
							<span :class="data.counts.pending ? 'text-sp-warning' : 'text-sp-success'">{{ data.counts.pending }} pending</span> |
							<span :class="data.counts.overdue ? 'text-sp-danger' : 'text-sp-success'">{{ data.counts.overdue }} overdue</span>
							<template v-if="data.counts.settled_pct != null"> | {{ data.counts.settled_pct }}% settled</template>
							<template v-if="data.counts.credit_fmt"> | {{ data.counts.credit_fmt }} credit available</template>
						</span>
					</template>
					<div v-if="data.cards.length" class="sp-card-pad">
						<FeeSummaryCards :cards="data.cards" :rows="data.rows" :pay-all="data.pay_all" :paying="pay.state.busy === 'demands'" :busy="!!pay.state.busy" @pay-all="startPayAll" />
					</div>
					<p v-if="data.rows_incomplete" class="mx-4 mb-3 flex items-start gap-2 rounded-4 bg-sp-danger-soft px-3 py-2 text-sm text-sp-danger sm:mx-5" role="alert">
						<span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true" />Some fee records could not be loaded, so this list may be incomplete.
						<button type="button" class="underline" @click="page.reload()">Retry</button>
					</p>
					<ChargesTable v-if="data.rows.length" :rows="data.rows" :academic-year="year === 'all' ? '' : year" :payment-enabled="data.payment_enabled" :busy="pay.state.busy" @pay-invoice="startInvoice" />
					<div v-if="data.programme_due" class="sp-card-pad">
						<ProgrammeDueBar
							:due="data.programme_due"
							:payment-enabled="data.payment_enabled"
							:counter="!!session.settings.enable_counter_payment_fees"
							:paying="pay.state.busy === 'outstanding'"
							:busy="!!pay.state.busy"
							@pay="secure = { amount: data.programme_due.amount_fmt, invoice: '' }"
							@counter="counterOpen = true"
						/>
					</div>
					<LoadError v-if="errors.demands" compact what="additional charges" hint="The rest of the page is unaffected." @retry="page.reload()" />
					<EmptyState v-else-if="data.show_no_outstanding" compact ok icon="lucide-circle-check" title="No outstanding fees" description="You have no pending or overdue payments." />
				</SectionCard>

				<div class="grid gap-3 sm:grid-cols-2 print:hidden">
					<button type="button" class="sp-card flex min-h-[56px] items-center gap-3 px-4 py-3 text-left" @click="printPage">
						<span class="lucide-printer size-5 shrink-0 text-sp-accent" aria-hidden="true" />
						<span class="min-w-0 flex-1"><span class="block text-base-semibold text-ink-gray-9">Print Summary</span><span class="block text-xs text-ink-gray-5">Save or print as a payment record</span></span>
						<span class="lucide-chevron-right size-4 text-ink-gray-4" aria-hidden="true" />
					</button>
					<RouterLink :to="{ name: 'support' }" class="sp-card flex min-h-[56px] items-center gap-3 px-4 py-3">
						<span class="lucide-headset size-5 shrink-0 text-sp-accent" aria-hidden="true" />
						<span class="min-w-0 flex-1"><span class="block text-base-semibold text-ink-gray-9">Help &amp; Support</span><span class="block text-xs text-ink-gray-5">Submit a payment query or ticket</span></span>
						<span class="lucide-chevron-right size-4 text-ink-gray-4" aria-hidden="true" />
					</RouterLink>
				</div>
			</template>
		</template>

		<PayAllDialog :open="payAllOpen" :items="data?.pay_all?.items || []" :total-fmt="data?.pay_all?.total_fmt || ''" @close="payAllOpen = false" @confirm="confirmPayAll" />
		<SecurePayDialog :open="!!secure" :amount="secure?.amount || ''" @close="secure = null" @confirm="confirmSecure" />
		<CounterDialog :open="counterOpen" :amount="data?.programme_due?.amount_fmt || ''" @close="counterOpen = false" />

		<!-- Blocking while a payment is prepared or confirmed -->
		<div v-if="pay.state.overlay" class="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 p-4" role="dialog" aria-modal="true" aria-label="Payment in progress">
			<div class="flex items-center gap-3 rounded-6 bg-surface-elevation-2 px-5 py-4 shadow-xl">
				<span class="lucide-loader-circle size-5 animate-spin text-sp-accent" aria-hidden="true" />
				<span class="text-base-medium text-ink-gray-8" role="status">{{ pay.state.overlay }}</span>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { Select } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import SectionCard from "../components/common/SectionCard.vue";
import EmptyState from "../components/common/EmptyState.vue";
import StudentFeeCard from "../components/fees/StudentFeeCard.vue";
import FeeNotices from "../components/fees/FeeNotices.vue";
import FeeSummaryCards from "../components/fees/FeeSummaryCards.vue";
import ChargesTable from "../components/fees/ChargesTable.vue";
import ProgrammeDueBar from "../components/fees/ProgrammeDueBar.vue";
import PayAllDialog from "../components/fees/PayAllDialog.vue";
import SecurePayDialog from "../components/fees/SecurePayDialog.vue";
import CounterDialog from "../components/fees/CounterDialog.vue";
import { feesApi } from "../services/fees";
import { useFeePayments } from "../composables/useFeePayments";
import { reportPaymentReturn } from "../composables/useCheckout";
import { session } from "../stores/session";
import { academicYear } from "../utils/format";
import { notify } from "../utils/notify";

const route = useRoute();
const router = useRouter();

const page = feesApi.page();
const data = computed(() => page.data);
const errors = computed(() => data.value?.load_errors || {});
const pay = useFeePayments(() => page.reload());

const years = computed(() => data.value?.academic_years || []);
const year = ref("all");
const yearOptions = computed(() => [{ label: "All academic years", value: "all" }, ...years.value.map((y) => ({ label: academicYear(y), value: y }))]);

function unavailable() {
	if (data.value?.payment_enabled) return false;
	notify.info("Online payment is not set up yet. Please contact the Finance Office.");
	return true;
}

// "Pay All": summary first, then one order for every unpaid Fee Demand
const payAllOpen = ref(false);
function startPayAll() {
	if (!unavailable() && !pay.state.busy) payAllOpen.value = true;
}
function confirmPayAll() {
	payAllOpen.value = false;
	pay.payDemands(data.value.pay_all.names);
}

// "Pay Outstanding" / one invoice: the Secure Payment notice first
const secure = ref(null);
function startInvoice(invoice) {
	const row = data.value.rows.find((r) => r.invoice === invoice);
	if (!unavailable() && !pay.state.busy) secure.value = { amount: row?.outstanding_fmt || "", invoice };
}
function confirmSecure() {
	const s = secure.value;
	secure.value = null;
	if (s?.invoice) pay.payInvoice(s.invoice);
	else pay.payOutstanding();
}

const counterOpen = ref(false);

function printPage() {
	year.value = "all";
	setTimeout(() => window.print(), 50);
}

// Back from the Easebuzz hosted checkout: report the outcome, then drop ?payment_ref from the address
onMounted(() => {
	const ref_ = route.query.payment_ref;
	if (!ref_) return;
	const query = { ...route.query };
	delete query.payment_ref;
	router.replace({ query });
	reportPaymentReturn(String(ref_), () => page.reload());
});
</script>
