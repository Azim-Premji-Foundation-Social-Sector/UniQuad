<template>
	<div class="pp-stack">
		<PageTitle title="Fees & Payments">
			<template v-if="data && !data.portal_error" #actions>
				<span class="text-xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Academic year</span>
				<Select v-if="years.length > 1" v-model="year" class="w-52" :options="yearOptions" aria-label="Academic year" />
				<span v-else class="text-sm-semibold text-ink-gray-9">{{ years.length ? academicYear(years[0]) : "—" }}</span>
			</template>
		</PageTitle>
		<p v-if="years.length > 1 && year !== 'all'" class="-mt-2 text-xs text-ink-gray-5" aria-live="polite">
			Summary figures and outstanding dues cover all academic years; the list below is filtered.
		</p>

		<PageSkeleton v-if="page.loading && !data" />
		<LoadError v-else-if="(page.error && !data) || data?.portal_error" what="fee information" :error="page.error" :loading="page.loading" hint="Please try again, or contact the Finance Office." @retry="page.reload()" />

		<template v-else-if="data">
			<WardBanner :extra-facts="[{ label: 'Enrolment no.', value: data.enrolment_no }]">
				<template v-if="data.has_fee_data && !errors.summary" #extra>
					<div class="flex flex-col items-start gap-2 sm:items-end">
						<StatusBadge :status="data.has_any_dues ? 'Pending' : 'Paid'" :label="data.has_any_dues ? 'Pending' : 'No dues'" size="md" />
						<Button
							v-if="data.has_any_dues && data.payment_enabled && data.payable_invoices.length === 1"
							variant="solid"
							class="pp-btn-brand"
							icon-left="lucide-lock"
							:label="`Pay now · ${data.payable_invoices[0].outstanding_fmt}`"
							:loading="pay.state.busy === data.payable_invoices[0].name"
							:disabled="!!pay.state.busy"
							@click="payInvoice(data.payable_invoices[0].name)"
						/>
					</div>
				</template>
			</WardBanner>

			<div v-if="data.notices.scholarship_pending" class="pp-card flex items-start gap-2.5 border-pp-success px-4 py-3 text-sm text-pp-success">
				<span class="lucide-award mt-0.5 size-4 shrink-0" aria-hidden="true" />
				<div>
					<strong>Scholarship of {{ data.notices.scholarship_diff }} approved but not yet applied to the invoice.</strong>
					The effective outstanding is <strong>{{ data.notices.effective_outstanding }}</strong> ({{ data.notices.invoice_outstanding }} invoice balance). The Finance Office will update the invoice shortly.
				</div>
			</div>
			<div v-if="data.notices.overpaid" class="pp-card flex items-start gap-2.5 border-pp-warning px-4 py-3 text-sm text-pp-warning">
				<span class="lucide-info mt-0.5 size-4 shrink-0" aria-hidden="true" />
				The recorded paid amount is more than the net payable. Please contact the Finance Office to verify the payment records.
			</div>

			<div v-if="!data.has_any_fee_records" class="pp-card">
				<EmptyState icon="lucide-receipt" title="No fee details yet" description="Your ward's fees will appear here once the Finance Office has set up their record." />
			</div>

			<SectionCard v-else title="Summary" icon="lucide-list" flush>
				<template v-if="data.rows.length" #actions>
					<span class="text-xs text-ink-gray-6">
						<span :class="data.counts.pending ? 'text-pp-danger' : ''">{{ data.counts.pending }} pending</span> ·
						<span :class="data.counts.overdue ? 'text-pp-danger' : ''">{{ data.counts.overdue }} overdue</span>
						<template v-if="data.counts.settled_pct != null"> · {{ data.counts.settled_pct }}% settled</template>
					</span>
				</template>
				<div v-if="data.cards.length" class="pp-card-pad">
					<FeeCards :cards="data.cards" :rows="data.rows" :pay-all="data.pay_all" :paying="pay.state.busy === 'demands'" @pay-all="startPayAll" />
				</div>
				<p v-if="errors.invoices || errors.re_exams" class="mx-4 mb-3 flex items-start gap-2 rounded-4 bg-pp-danger-soft px-3 py-2 text-sm text-pp-danger sm:mx-5" role="alert">
					<span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true" />Some fee records could not be loaded, so this list may be incomplete. Please retry later.
				</p>
				<LoadError v-if="errors.demands" compact what="additional charges" @retry="page.reload()" />
				<ChargesTable
					v-if="data.rows.length"
					:rows="data.rows"
					:student="data.student"
					:academic-year="year === 'all' ? '' : year"
					:payment-enabled="data.payment_enabled && !session.isPreview"
					:busy="pay.state.busy"
					@pay-invoice="payInvoice"
				/>
				<EmptyState v-else-if="!errors.demands" compact ok icon="lucide-circle-check" title="No outstanding fees" description="Your ward has no pending or overdue payments." />
			</SectionCard>
		</template>

		<PayAllDialog
			:open="payAllOpen"
			:items="data?.pay_all?.items || []"
			:total-fmt="data?.pay_all?.total_fmt || ''"
			@close="payAllOpen = false"
			@confirm="confirmPayAll"
		/>

		<!-- Blocking while a payment is prepared or confirmed -->
		<div v-if="pay.state.overlay" class="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 p-4" role="dialog" aria-modal="true" aria-label="Payment in progress">
			<div class="flex items-center gap-3 rounded-6 bg-surface-elevation-2 px-5 py-4 shadow-xl">
				<span class="lucide-loader-circle size-5 animate-spin text-pp-accent" aria-hidden="true" />
				<span class="text-base-medium text-ink-gray-8" role="status">{{ pay.state.overlay }}</span>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Select } from "frappe-ui";
import PageTitle from "../components/common/PageTitle.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import WardBanner from "../components/common/WardBanner.vue";
import SectionCard from "../components/common/SectionCard.vue";
import EmptyState from "../components/common/EmptyState.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import FeeCards from "../components/fees/FeeCards.vue";
import ChargesTable from "../components/fees/ChargesTable.vue";
import PayAllDialog from "../components/fees/PayAllDialog.vue";
import { parentPortalApi } from "../services/parentPortal";
import { usePayment } from "../composables/usePayment";
import { session } from "../stores/session";
import { academicYear } from "../utils/format";
import { notify } from "../utils/notify";

const route = useRoute();
const router = useRouter();

const page = parentPortalApi.fees(() => session.activeWard);
const data = computed(() => page.data);
const errors = computed(() => data.value?.load_errors || {});
const pay = usePayment(() => data.value || {}, () => page.reload());

const years = computed(() => data.value?.academic_years || []);
const year = ref("all");
const yearOptions = computed(() => [{ label: "All academic years", value: "all" }, ...years.value.map((y) => ({ label: academicYear(y), value: y }))]);

function blocked() {
	if (session.isPreview) {
		notify.info("Payments are turned off in preview mode.");
		return true;
	}
	if (!data.value?.payment_enabled) {
		notify.info("Online payment is not set up yet. Please contact the Finance Office.");
		return true;
	}
	return false;
}

function payInvoice(invoice) {
	if (!blocked()) pay.payInvoice(invoice);
}

const payAllOpen = ref(false);
function startPayAll() {
	if (!blocked() && !pay.state.busy) payAllOpen.value = true;
}
function confirmPayAll() {
	payAllOpen.value = false;
	pay.payDemands(data.value.pay_all.names);
}

// Back from the Easebuzz hosted checkout: report the outcome, then drop ?payment_ref from the address
onMounted(() => {
	const ref_ = route.query.payment_ref;
	if (!ref_) return;
	const query = { ...route.query };
	delete query.payment_ref;
	router.replace({ query });
	pay.reportReturn(String(ref_));
});
</script>
