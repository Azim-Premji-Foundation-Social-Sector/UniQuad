<template>
	<!-- Improvement exam for one course: register (and pay online or at the counter), retry a failed
	     payment, or see the confirmed registration and its receipt -->
	<Dialog :open="!!row" size="lg" @update:open="(v) => !v && $emit('close')">
		<template #title>
			<div v-if="row" class="min-w-0">
				<div class="text-xl-semibold text-ink-gray-9">Improvement exam</div>
				<div class="mt-0.5 text-sm text-ink-gray-6">{{ c.course_name }}</div>
			</div>
		</template>

		<div v-if="row" class="space-y-4">
			<div v-if="state === 'paid'" class="flex items-start gap-3 rounded-5 bg-sp-success-soft p-4">
				<span class="lucide-badge-check mt-0.5 size-5 shrink-0 text-sp-success" aria-hidden="true" />
				<div>
					<p class="text-base-semibold text-ink-gray-9">Registration confirmed and paid</p>
					<p class="mt-1 text-p-sm text-ink-gray-7">Your improvement exam payment has been received. You are registered for this course.</p>
				</div>
			</div>

			<div v-else-if="state === 'registered' || state === 'counter'" class="flex items-start gap-3 rounded-5 bg-sp-info-soft p-4">
				<span class="lucide-user-check mt-0.5 size-5 shrink-0 text-sp-info" aria-hidden="true" />
				<div>
					<p class="text-base-semibold text-ink-gray-9">Already registered</p>
					<p class="mt-1 text-p-sm text-ink-gray-7">
						Your improvement exam registration is confirmed for this course.
						<template v-if="state === 'counter' && fee > 0">Please pay the fee of <strong>{{ rupees(fee) }}</strong> at the fees counter<template v-if="!closed">, or pay online below</template>.</template>
					</p>
				</div>
			</div>

			<div v-else-if="state === 'retry'" class="flex items-start gap-3 rounded-5 bg-sp-warning-soft p-4">
				<span class="lucide-credit-card mt-0.5 size-5 shrink-0 text-sp-warning" aria-hidden="true" />
				<div>
					<p class="text-base-semibold text-ink-gray-9">Payment not completed</p>
					<p class="mt-1 text-p-sm text-ink-gray-7">Your previous payment was cancelled or failed. Your registration slot is reserved — complete your payment to confirm it.</p>
				</div>
			</div>

			<dl v-if="state !== 'paid' && state !== 'registered'" class="grid grid-cols-2 gap-3">
				<div class="rounded-5 bg-surface-gray-1 p-3">
					<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Fee amount</dt>
					<dd class="mt-1 text-xl-bold" :class="fee > 0 ? 'text-ink-gray-9' : 'text-sp-success'">{{ rupees(fee, { free: true }) }}</dd>
				</div>
				<div class="rounded-5 bg-surface-gray-1 p-3">
					<dt class="text-2xs font-semibold uppercase tracking-[0.05em] text-ink-gray-5">Last date</dt>
					<dd class="mt-1 text-lg-semibold text-ink-gray-9">{{ c.improvement_deadline_to ? formatDate(c.improvement_deadline_to) : "—" }}</dd>
				</div>
			</dl>

			<p v-if="state === 'open'" class="flex items-start gap-2 rounded-5 bg-surface-gray-1 px-3 py-2.5 text-p-sm text-ink-gray-7">
				<span class="lucide-info mt-0.5 size-4 shrink-0" aria-hidden="true" />
				<span>If your improvement exam mark is <strong>higher</strong> than your current mark, it will replace your original score as your final mark.</span>
			</p>
			<p v-if="closed && canAct" class="flex items-start gap-2 rounded-5 bg-sp-danger-soft px-3 py-2.5 text-p-sm text-sp-danger">
				<span class="lucide-calendar-x mt-0.5 size-4 shrink-0" aria-hidden="true" />Registration closed on {{ formatDate(c.improvement_deadline_to) }}.
			</p>
		</div>

		<template #actions>
			<div v-if="row" class="flex flex-wrap justify-end gap-2">
				<Button :label="canAct && !closed ? 'Cancel' : 'Close'" @click="$emit('close')" />
				<Button v-if="state === 'paid' && receiptUrl" icon-left="lucide-file-down" label="Download receipt" :href="receiptUrl" />
				<template v-if="canAct && !closed">
					<Button v-if="showCounter" icon-left="lucide-store" label="Pay at counter" :loading="busy === 'counter'" :disabled="!!busy" @click="$emit('counter', row)" />
					<Button
						v-if="fee > 0"
						variant="solid"
						class="sp-btn-brand"
						:icon-left="state === 'retry' ? 'lucide-refresh-cw' : 'lucide-credit-card'"
						:label="state === 'retry' ? 'Retry payment' : state === 'counter' ? 'Pay online' : 'Register & pay'"
						:loading="busy === 'pay'"
						:disabled="!!busy"
						@click="$emit('pay', row)"
					/>
					<Button v-else variant="solid" class="sp-btn-brand" icon-left="lucide-user-check" label="Register now" :loading="busy === 'register'" :disabled="!!busy" @click="$emit('register', row)" />
				</template>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed } from "vue";
import { Button, Dialog } from "frappe-ui";
import { formatDate } from "../../utils/format";
import { rupees } from "../../utils/exams";

const props = defineProps({
	// { r (assessment), c (course) } or null when closed
	row: { type: Object, default: null },
	// Student Portal Settings > Enable Counter Payment (Improvement Exam)
	counterEnabled: { type: Boolean, default: true },
	// "pay" | "counter" | "register" while a request runs
	busy: { type: String, default: "" },
	// download_improvement_exam_receipt URL of the paid registration
	receiptUrl: { type: String, default: "" },
});
defineEmits(["close", "pay", "counter", "register"]);

const c = computed(() => props.row?.c || {});
const state = computed(() => c.value.improvement_state || "open");
const fee = computed(() => Number(c.value.improvement_fee) || 0);
const closed = computed(() => !!c.value.improvement_closed);
// States with something to do: register, pay, retry
const canAct = computed(() => ["open", "retry", "counter"].includes(state.value));
const showCounter = computed(() => props.counterEnabled && state.value === "open" && fee.value > 0);
</script>
