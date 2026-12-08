<template>
	<!-- One failed course: grade, fee, registration window, and what the student can do now -->
	<article class="sp-card flex min-w-0 flex-col">
		<div class="flex items-start justify-between gap-3 border-b border-sp-border px-4 py-3.5">
			<div class="min-w-0">
				<div v-if="fc.term" class="text-2xs font-bold uppercase tracking-[0.06em] text-ink-gray-5">{{ fc.term }}</div>
				<h3 class="text-base-semibold text-ink-gray-9">{{ fc.course_name }}</h3>
				<div class="text-sm text-ink-gray-6">{{ fc.exam_name }}</div>
			</div>
			<span class="flex size-10 shrink-0 items-center justify-center rounded-full bg-sp-danger-soft text-sp-danger">
				<span class="lucide-triangle-alert size-5" aria-hidden="true" />
			</span>
		</div>

		<dl class="space-y-2.5 px-4 py-3 text-sm">
			<div class="flex items-center gap-2">
				<dt class="w-28 shrink-0 sm:w-36 text-ink-gray-6">Grade received</dt>
				<dd><GradeChip :grade="fc.grade" is-fail empty-text="—" /></dd>
			</div>
			<div v-if="fc.total_marks != null" class="flex items-center gap-2">
				<dt class="w-28 shrink-0 sm:w-36 text-ink-gray-6">Total marks</dt>
				<dd class="font-semibold text-ink-gray-8">{{ fc.total_marks }}</dd>
			</div>
			<div class="flex items-center gap-2">
				<dt class="w-28 shrink-0 sm:w-36 text-ink-gray-6">Re-exam fee</dt>
				<dd v-if="fc.re_exam_fee" class="font-bold text-ink-gray-9">{{ fee }}</dd>
				<dd v-else-if="fc.has_setting" class="text-ink-gray-6">No fee required</dd>
				<dd v-else class="italic text-ink-gray-5">Not announced</dd>
			</div>
			<div class="flex items-start gap-2">
				<dt class="w-28 shrink-0 sm:w-36 text-ink-gray-6">Registration deadline</dt>
				<dd class="min-w-0 space-y-1.5">
					<template v-if="fc.deadline_to">
						<div class="text-ink-gray-8">{{ fc.deadline_from ? `${fc.deadline_from} – ${fc.deadline_to}` : `Due: ${fc.deadline_to}` }}</div>
						<div class="flex flex-wrap gap-1.5">
							<StatusBadge v-if="countdown" :status="countdown" tone="danger" />
							<StatusBadge v-bind="windowBadge" />
						</div>
					</template>
					<span v-else class="italic text-ink-gray-5">Not announced</span>
				</dd>
			</div>
		</dl>

		<div class="mt-auto flex flex-wrap items-center gap-2 border-t border-sp-border px-4 py-3">
			<template v-if="fc.is_paid">
				<StatusBadge status="Paid" label="Registered & paid" class="mr-auto" />
				<Button icon-left="lucide-file-down" label="Download receipt" :href="receiptUrl" />
			</template>

			<template v-else-if="fc.is_registered">
				<template v-if="fc.payment_status === 'Payment Initiated'">
					<StatusBadge status="Payment Initiated" label="Payment processing…" class="mr-auto" />
					<Button icon-left="lucide-refresh-cw" label="Refresh" @click="$emit('refresh')" />
				</template>
				<template v-else-if="['Payment Cancelled', 'Payment Failed'].includes(fc.payment_status)">
					<StatusBadge :status="fc.payment_status" class="mr-auto" />
					<PayButton v-if="fc.re_exam_fee && canPay" :label="`Retry – pay ${fee}`" />
				</template>
				<template v-else-if="fc.payment_status === 'Pending'">
					<div class="mr-auto">
						<StatusBadge status="Pending" label="Pay at counter" />
						<p v-if="fc.re_exam_fee" class="mt-1 text-xs text-ink-gray-6">Visit the Accounts Office with {{ fee }} cash</p>
					</div>
					<PayButton v-if="fc.re_exam_fee && canPay" :label="`Pay online ${fee}`" subtle />
				</template>
				<template v-else>
					<StatusBadge :status="fc.payment_status || 'Registered'" tone="info" class="mr-auto" />
					<PayButton v-if="fc.re_exam_fee && canPay" :label="`Pay ${fee}`" />
				</template>
			</template>

			<p v-else-if="!fc.is_allowed" class="flex items-start gap-2 text-sm text-sp-danger">
				<span class="lucide-ban mt-0.5 size-4 shrink-0" aria-hidden="true" />You are not allowed to rewrite this exam. Please contact the faculty.
			</p>
			<span v-else-if="!fc.has_setting" class="text-sm italic text-ink-gray-5">Registration not open yet</span>
			<Button v-else-if="fc.deadline_passed" class="w-full" icon-left="lucide-ban" label="Deadline passed" disabled />
			<Button v-else-if="fc.not_open_yet" class="w-full" icon-left="lucide-clock" :label="`Opens on ${fc.deadline_from}`" disabled />
			<div v-else-if="fc.re_exam_fee" class="flex w-full flex-col gap-2">
				<PayButton :label="`Pay online ${fee}`" />
				<Button v-if="counterEnabled" icon-left="lucide-store" label="Pay at counter (cash)" :disabled="busy" @click="$emit('counter', fc)" />
			</div>
			<Button v-else class="w-full" variant="solid" theme="gray" icon-left="lucide-user-check" label="Register (free)" :loading="busy" @click="$emit('register', fc)" />
		</div>
	</article>
</template>

<script setup>
import { computed, h } from "vue";
import { Button } from "frappe-ui";
import GradeChip from "../common/GradeChip.vue";
import StatusBadge from "../common/StatusBadge.vue";
import { rupees } from "../../utils/exams";

const props = defineProps({
	// slcm/student_portal/re_exam.py build() → courses[]
	fc: { type: Object, required: true },
	counterEnabled: { type: Boolean, default: true },
	// this card's payment / registration is running
	busy: { type: Boolean, default: false },
	receiptUrl: { type: String, default: "" },
});
const emit = defineEmits(["pay", "counter", "register", "refresh"]);

const fee = computed(() => rupees(props.fc.re_exam_fee, { decimals: 0 }));
// Paying again needs an open window (the server refuses after the closing date)
const canPay = computed(() => !props.fc.deadline_passed && props.fc.is_allowed);

const countdown = computed(() => {
	const d = props.fc.days_remaining;
	if (d == null || !props.fc.deadline_from) return "";
	return d === 0 ? "Closing today!" : d === 1 ? "Closes tomorrow" : `${d} days left`;
});
const windowBadge = computed(() => {
	if (props.fc.deadline_passed) return { status: "Deadline passed", tone: "danger" };
	if (!props.fc.deadline_from) return { status: "Open", tone: "success" };
	if (props.fc.deadline_active) return { status: "Registration open", tone: "success" };
	return { status: "Upcoming", tone: "neutral" };
});

const PayButton = (p) =>
	h(Button, {
		class: ["w-full sm:w-auto", p.subtle ? "" : "sp-btn-brand"],
		variant: p.subtle ? "subtle" : "solid",
		theme: "gray",
		iconLeft: "lucide-credit-card",
		label: p.label,
		loading: props.busy,
		onClick: () => emit("pay", props.fc),
	});
PayButton.props = ["label", "subtle"];
</script>
