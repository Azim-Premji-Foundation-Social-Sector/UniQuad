<template>
	<article class="rounded-5 border border-sp-border">
		<header class="flex flex-wrap items-center justify-between gap-2 border-b border-sp-border px-4 py-3">
			<div class="flex min-w-0 flex-wrap items-center gap-2">
				<span class="inline-flex items-center gap-1 rounded-full bg-sp-accent-soft px-2.5 py-0.5 text-xs font-semibold text-sp-accent">
					<span class="lucide-file-text size-3.5" aria-hidden="true" />{{ r.type_label }}
				</span>
				<span class="font-mono text-xs text-ink-gray-5">{{ r.name }}</span>
			</div>
			<div class="flex flex-wrap items-center gap-1.5">
				<StatusBadge :status="r.status" :tone="requestTone(r.status)" />
				<a
					v-if="r.can_download"
					:href="downloadUrl"
					target="_blank"
					rel="noopener noreferrer"
					class="inline-flex min-h-[32px] items-center gap-1 rounded-4 px-2 text-sm font-medium text-sp-accent hover:bg-sp-accent-soft"
				><span class="lucide-download size-4" aria-hidden="true" />Download</a>
				<Button v-if="r.can_pay" size="lg" variant="solid" class="sp-btn-brand" icon-left="lucide-wallet" :label="`Pay ${inr(r.fee_amount)}`" :disabled="busy" @click="$emit('pay', r)" />
				<Button v-if="r.can_cancel" size="lg" theme="red" label="Cancel" :disabled="busy" @click="$emit('cancel', r)" />
			</div>
		</header>
		<div class="space-y-3 px-4 py-3">
			<ol v-if="!['Rejected', 'Cancelled'].includes(r.status)" class="sp-scroll-x flex gap-1 pb-1" aria-label="Progress">
				<li v-for="(s, i) in timeline.steps" :key="s" class="flex min-w-[64px] flex-1 flex-col items-center gap-1 text-center">
					<span
						class="flex size-7 items-center justify-center rounded-full text-xs font-bold"
						:class="i < timeline.current ? 'bg-sp-success text-sp-on-accent' : i === timeline.current ? 'bg-sp-accent text-sp-on-accent' : 'bg-surface-gray-2 text-ink-gray-5'"
						:aria-current="i === timeline.current ? 'step' : undefined"
					>
						<span v-if="i < timeline.current" class="lucide-check size-3.5" aria-hidden="true" /><template v-else>{{ i + 1 }}</template>
					</span>
					<span class="text-2xs leading-tight" :class="i <= timeline.current ? 'text-ink-gray-8' : 'text-ink-gray-5'">{{ s }}</span>
				</li>
			</ol>
			<p v-else class="text-sm"><StatusBadge :status="r.status" :tone="requestTone(r.status)" :label="`Request ${r.status}`" /></p>

			<dl class="flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-ink-gray-6">
				<div class="flex gap-1"><dt>Date:</dt><dd class="font-semibold text-ink-gray-8">{{ formatDate(r.requested_on) }}</dd></div>
				<div class="flex gap-1"><dt>Delivery:</dt><dd class="font-semibold text-ink-gray-8">{{ r.delivery_mode || "—" }}</dd></div>
				<template v-if="r.payment_required">
					<div class="flex items-center gap-1">
						<dt>Fee:</dt>
						<dd class="flex items-center gap-1.5"><span class="font-semibold text-ink-gray-8">{{ inr(r.fee_amount) }}</span><StatusBadge :status="r.payment_status || 'Pending'" :tone="paymentTone(r.payment_status)" :icon="false" /></dd>
					</div>
					<div v-if="r.gateway_status" class="flex items-center gap-1">
						<dt>Gateway:</dt><dd><StatusBadge :status="r.gateway_status" :tone="gatewayTone(r.gateway_status)" :icon="false" /></dd>
					</div>
					<div v-if="r.payment_reference" class="flex min-w-0 gap-1"><dt>Txn:</dt><dd class="break-all font-mono text-xs font-semibold text-ink-gray-8">{{ r.payment_reference }}</dd></div>
				</template>
				<div v-if="r.purpose" class="flex min-w-0 gap-1"><dt>Purpose:</dt><dd class="break-words font-semibold text-ink-gray-8">{{ r.purpose }}</dd></div>
			</dl>
			<p v-if="r.rejection_reason" class="flex items-start gap-2 rounded-4 bg-sp-danger-soft px-3 py-2 text-sm text-sp-danger">
				<span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true" /><span><strong>Rejection Reason:</strong> {{ r.rejection_reason }}</span>
			</p>
		</div>
	</article>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import StatusBadge from "../common/StatusBadge.vue";
import { transcriptApi } from "../../services/fees";
import { formatDate } from "../../utils/format";
import { gatewayTone, inr, paymentTone, requestSteps, requestTone } from "../../utils/fees";

const props = defineProps({
	// one request from get_transcript_requests
	r: { type: Object, required: true },
	busy: { type: Boolean, default: false },
});
defineEmits(["pay", "cancel"]);

const timeline = computed(() => requestSteps(props.r));
const downloadUrl = computed(() => transcriptApi.downloadUrl(props.r.name));
</script>
