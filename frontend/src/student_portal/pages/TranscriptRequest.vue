<template>
	<div class="space-y-4">
		<PageHeader title="Transcript Request" description="Request official academic transcripts from the university" />

		<PageSkeleton v-if="page.loading && !data" :blocks="['kpi-3', 'toolbar', 'grid2', 'list-3']" what="transcript requests" />
		<LoadError v-else-if="page.error && !data" what="your transcript requests" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<dl class="sp-card grid grid-cols-3 divide-x divide-sp-border">
				<div v-for="k in kpis" :key="k.label" class="min-w-0 px-3 py-3 sm:px-5">
					<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">{{ k.label }}</dt>
					<dd class="mt-1 text-2xl-bold" :class="k.cls">{{ k.value }}</dd>
				</div>
			</dl>

			<div v-if="!data.has_published_results" class="sp-card flex items-start gap-2.5 border-sp-warning px-4 py-3 text-sm text-ink-gray-8" role="status">
				<span class="lucide-triangle-alert mt-0.5 size-4 shrink-0 text-sp-warning" aria-hidden="true" />
				<div><strong>No published results found.</strong> Transcripts can only be generated after results are published. Please contact the Academic Office.</div>
			</div>

			<TranscriptForm
				ref="formRef"
				:types="data.types"
				:delivery-modes="data.delivery_modes"
				:payment-enabled="data.payment_enabled"
				:disabled="!data.has_published_results"
				:busy="creating"
				@submit="submit"
			/>

			<SectionCard title="My Transcript Requests" description="Track status and download transcripts" icon="lucide-history">
				<template #actions>
					<StatusBadge v-if="data.pending_count" status="Pending" :label="`${data.pending_count} pending`" :icon="false" />
					<span class="text-xs text-ink-gray-5">{{ data.requests.length }} total</span>
				</template>
				<div v-if="data.requests.length" class="space-y-3">
					<TranscriptRequestCard v-for="r in data.requests" :key="r.name" :r="r" :busy="!!checkout.state.busy" @pay="openPay" @cancel="cancelRequest" />
				</div>
				<EmptyState
					v-else
					compact
					icon="lucide-file-text"
					title="No Transcript Requests Yet"
					description="You haven't submitted any transcript requests yet. Use the form above to get started — it only takes a minute."
				/>
			</SectionCard>

			<SectionCard title="Help & Support" icon="lucide-circle-help">
				<ul class="grid gap-4 sm:grid-cols-3">
					<li v-for="h in help" :key="h.title" class="flex items-start gap-2.5">
						<span :class="[h.icon, 'mt-0.5 size-5 shrink-0 text-sp-accent']" aria-hidden="true" />
						<span><span class="block text-base-semibold text-ink-gray-9">{{ h.title }}</span><span class="text-p-sm text-ink-gray-6">{{ h.text }}</span></span>
					</li>
				</ul>
			</SectionCard>
		</template>

		<TranscriptPayDialog :state="payState" :req="payReq" :result="payResult" @close="closePay" @proceed="proceed" @retry="payState = 'summary'" />

		<div v-if="checkout.state.overlay" class="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 p-4" role="dialog" aria-modal="true" aria-label="Payment in progress">
			<div class="flex items-center gap-3 rounded-6 bg-surface-elevation-2 px-5 py-4 shadow-xl">
				<span class="lucide-loader-circle size-5 animate-spin text-sp-accent" aria-hidden="true" />
				<span class="text-base-medium text-ink-gray-8" role="status">{{ checkout.state.overlay }}</span>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { dialog } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import SectionCard from "../components/common/SectionCard.vue";
import EmptyState from "../components/common/EmptyState.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import TranscriptForm from "../components/transcript/TranscriptForm.vue";
import TranscriptRequestCard from "../components/transcript/TranscriptRequestCard.vue";
import TranscriptPayDialog from "../components/transcript/TranscriptPayDialog.vue";
import { feesApi, transcriptApi } from "../services/fees";
import { reportPaymentReturn, useCheckout } from "../composables/useCheckout";
import { errorMessage, notify } from "../utils/notify";

const route = useRoute();
const router = useRouter();
const page = feesApi.transcriptPage();
const data = computed(() => page.data);
const checkout = useCheckout();

const kpis = computed(() => [
	{ label: "Total Requests", value: data.value.requests.length, cls: "text-ink-gray-9" },
	{ label: "Pending", value: data.value.pending_count, cls: "text-sp-warning" },
	{ label: "Ready to Download", value: data.value.ready_count, cls: "text-sp-success" },
]);
const help = computed(() => [
	{ icon: "lucide-clock", title: "Processing Time", text: `Requests are processed within ${data.value?.max_processing_days || 5} working days.` },
	{ icon: "lucide-wallet", title: "Payment & Fees", text: "All payments go through a secure payment gateway. A receipt will be emailed to your registered email address after payment." },
	{ icon: "lucide-download", title: "Downloading Transcripts", text: "Once generated, your transcript appears in the history above with a Download button. Digital copies are in PDF format." },
]);

// ── New request ───────────────────────────────────────────────────────────────
const formRef = ref(null);
const creating = ref(false);
async function submit(form, showError) {
	creating.value = true;
	try {
		const res = await transcriptApi.create(form);
		if (!res) return;
		formRef.value?.reset();
		if (res.payment_required && data.value.payment_enabled) {
			page.reload();
			openPay({ name: res.name, fee_amount: res.fee_amount, type_label: data.value.types.find((t) => t.value === res.transcript_type)?.label || res.transcript_type });
		} else {
			notify.success(`Request submitted! ID: ${res.name}`);
			page.reload();
		}
	} catch (err) {
		showError(errorMessage(err, "Submission failed. Please try again."));
	} finally {
		creating.value = false;
	}
}

// ── Paying a request: order summary → gateway → outcome ──────────────────────────
const payState = ref("");
const payReq = ref({});
const payResult = ref({});
function openPay(r) {
	if (checkout.state.busy) return;
	payReq.value = r;
	payResult.value = {};
	payState.value = "summary";
}
function closePay() {
	payState.value = "";
}

function proceed() {
	const name = payReq.value.name;
	let paid = false;
	payState.value = "";
	checkout.open({
		key: name,
		create: async () => {
			const o = await transcriptApi.initiate(name);
			// Razorpay order from this endpoint: its own field names
			return o?.razorpay_order_id ? { ...o, key_id: o.razorpay_key, order_id: o.razorpay_order_id, payer_email: o.prefill?.email } : o;
		},
		description: (o) => o.description || "Transcript Fee",
		confirm: async (o, resp) => {
			try {
				const res = await transcriptApi.confirm(name, resp);
				paid = true;
				payResult.value = { status: res?.status || "Submitted", paymentId: resp.razorpay_payment_id };
				return res;
			} catch (err) {
				payResult.value = { message: `Payment received but confirmation failed. Contact support with payment ID: ${resp.razorpay_payment_id}` };
				payState.value = "failed";
				throw err;
			}
		},
		// Closed without paying: back to the order summary, as before
		cancel: () => {
			payState.value = "summary";
			return transcriptApi.cancelAttempt(name);
		},
		fail: (o, err) => {
			payResult.value = { message: err.description || "Payment failed. Please try again." };
			payState.value = "failed";
			return transcriptApi.fail(name, err);
		},
		successMessage: () => "Payment successful.",
		onSettled: () => {
			if (paid) payState.value = "success";
			page.reload();
		},
	});
}

function cancelRequest(r) {
	dialog.confirm({
		title: "Cancel this transcript request?",
		message: `${r.type_label} (${r.name}) will be cancelled.`,
		confirmLabel: "Cancel request",
		onConfirm: async () => {
			try {
				await transcriptApi.cancel(r.name);
				notify.success("Request cancelled.");
				page.reload();
			} catch (err) {
				throw new Error(errorMessage(err, "Could not cancel request."));
			}
		},
	});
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
