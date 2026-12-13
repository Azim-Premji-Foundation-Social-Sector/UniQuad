<template>
	<SectionCard title="Digital ID Card" icon="lucide-id-card">
		<template v-if="card" #actions><StatusBadge :status="card.status" :tone="TONE[card.status] || 'warning'" :icon="false" /></template>
		<EmptyState v-if="!card" compact icon="lucide-id-card" title="Your digital ID card has not been generated yet." />
		<div v-else class="flex flex-col gap-4 sm:flex-row">
			<div class="flex aspect-[1.6] w-full shrink-0 items-center justify-center overflow-hidden rounded-5 border border-sp-border bg-surface-gray-1 sm:w-64">
				<img v-if="preview && !imgFailed" :src="preview" :alt="previewAlt" class="size-full object-contain" @error="imgFailed = true" />
				<span v-else :class="[ICON[card.status] || 'lucide-id-card', 'size-10 text-ink-gray-4']" aria-hidden="true" />
			</div>
			<div class="min-w-0 flex-1 space-y-3">
				<!-- Cancelled -->
				<template v-if="card.status === 'Cancelled'">
					<p class="flex items-center gap-2 text-base-semibold text-sp-danger"><span class="lucide-circle-x size-5" aria-hidden="true" />ID Card Cancelled</p>
					<div class="rounded-4 bg-surface-gray-1 p-3">
						<p class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">Reason for Cancellation</p>
						<p class="mt-1 whitespace-pre-line break-words text-sm text-ink-gray-8">{{ card.cancellation_reason || "No reason provided. Please contact the Registrar's Office for details." }}</p>
					</div>
					<p class="text-p-sm text-ink-gray-6">Your ID card has been cancelled. If you believe this is an error or need a replacement, please visit the Registrar's Office or raise a support request.</p>
					<Button v-if="supportOn" icon-left="lucide-headset" label="Contact Support" :route="{ name: 'support' }" />
				</template>
				<template v-else>
					<div>
						<p class="break-words text-base-semibold text-ink-gray-9">{{ studentName }}</p>
						<p class="text-sm text-ink-gray-5">{{ studentId || card.name }}</p>
					</div>
					<p v-if="card.status === 'Expired'" class="flex items-start gap-2 rounded-4 bg-sp-warning-soft px-3 py-2 text-p-sm text-sp-warning">
						<span class="lucide-clock mt-0.5 size-4 shrink-0" aria-hidden="true" />
						<span>This ID card expired on <strong>{{ card.expiry_date || "an unknown date" }}</strong>. Please contact the Registrar's Office to renew.</span>
					</p>
					<dl class="grid grid-cols-2 gap-3">
						<div><dt class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">Issued</dt><dd class="text-sm text-ink-gray-9">{{ card.issue_date || "—" }}</dd></div>
						<div>
							<dt class="text-xs font-bold uppercase tracking-wide text-ink-gray-5">{{ card.status === "Expired" ? "Expired On" : "Valid Until" }}</dt>
							<dd class="text-sm text-ink-gray-9">{{ card.expiry_date || "—" }}</dd>
						</div>
					</dl>
					<div class="flex flex-wrap gap-2">
						<template v-if="card.status === 'Expired'">
							<Button v-if="supportOn" icon-left="lucide-refresh-cw" label="Request Renewal" :route="{ name: 'support' }" />
						</template>
						<template v-else>
							<Button v-if="card.front_image" variant="solid" class="sp-btn-brand" icon-left="lucide-download" label="Front" :href="card.front_image" />
							<Button v-if="card.back_image" icon-left="lucide-download" label="Back" :href="card.back_image" />
							<Button variant="outline" icon-left="lucide-file-text" label="Download PDF" :href="pdfUrl" />
						</template>
					</div>
				</template>
			</div>
		</div>
	</SectionCard>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import StatusBadge from "../common/StatusBadge.vue";
import EmptyState from "../common/EmptyState.vue";

const props = defineProps({
	// { name, status, issue_date, expiry_date, front_image, back_image, cancellation_reason } or null
	card: { type: Object, default: null },
	photo: { type: String, default: "" },
	studentName: { type: String, default: "" },
	studentId: { type: String, default: "" },
	pdfUrl: { type: String, default: "" },
	supportOn: { type: Boolean, default: false },
});

const TONE = { Generated: "success", Printed: "success", Cancelled: "danger", Expired: "warning" };
const ICON = { Cancelled: "lucide-ban", Expired: "lucide-clock" };
const imgFailed = ref(false);
// Active cards fall back to the student's photo (as before)
const preview = computed(() => props.card?.front_image || (["Cancelled", "Expired"].includes(props.card?.status) ? "" : props.photo));
const previewAlt = computed(() => (props.card?.front_image ? `${props.card.status} ID card` : props.studentName));
</script>
