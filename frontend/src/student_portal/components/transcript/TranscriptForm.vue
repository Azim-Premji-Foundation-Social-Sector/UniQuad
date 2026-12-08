<template>
	<!-- New request: type, delivery, purpose; the fee (or "No Payment Required") and the submit button -->
	<div class="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
		<SectionCard title="New Transcript Request" description="Fill in the details below" icon="lucide-circle-plus">
			<form class="grid gap-4 sm:grid-cols-2" @submit.prevent="submit">
				<div class="sm:col-span-2">
					<Select v-model="form.type" :options="types" label="Transcript Type" required />
				</div>
				<Select v-model="form.delivery" :options="deliveryModes.map((d) => ({ label: d, value: d }))" label="Delivery Mode" />
				<FormControl v-model="form.purpose" type="text" label="Purpose" required placeholder="e.g. Visa application, job offer…" :maxlength="300" autocomplete="off" />
				<p v-if="message" class="rounded-4 bg-sp-danger-soft px-3 py-2 text-sm text-sp-danger sm:col-span-2" role="alert">{{ message }}</p>
			</form>
		</SectionCard>

		<SectionCard v-if="paymentEnabled" title="Fee Summary" description="Estimated charges" icon="lucide-receipt">
			<dl class="space-y-2 text-sm">
				<div class="flex justify-between"><dt class="text-ink-gray-6">Transcript Fee</dt><dd class="tabular-nums text-ink-gray-9">{{ fee }}</dd></div>
				<div class="flex justify-between border-t border-sp-border pt-2 text-base-semibold">
					<dt class="text-ink-gray-8">Total Amount</dt><dd class="tabular-nums text-sp-accent">{{ fee }}</dd>
				</div>
			</dl>
			<p class="mt-3 flex items-center gap-1.5 text-xs text-ink-gray-5"><span class="lucide-lock size-3.5" aria-hidden="true" />Secure online payment</p>
			<p class="mt-1 flex items-center gap-1.5 text-xs text-ink-gray-5"><span class="lucide-receipt size-3.5" aria-hidden="true" />Receipt emailed after payment</p>
			<Button class="sp-btn-brand mt-4 w-full" variant="solid" size="lg" icon-left="lucide-credit-card" label="Review & Pay Securely" :loading="busy" :disabled="!canSubmit" :class="{ 'opacity-50': !canSubmit }" @click="submit" />
		</SectionCard>
		<div v-else class="sp-card sp-card-pad">
			<p class="flex items-start gap-2 text-sm">
				<span class="lucide-info mt-0.5 size-4 shrink-0 text-sp-info" aria-hidden="true" />
				<span><strong class="block text-ink-gray-9">No Payment Required</strong><span class="text-ink-gray-6">Transcript requests are processed free of charge and reviewed by the academic office.</span></span>
			</p>
			<Button class="sp-btn-brand mt-4 w-full" variant="solid" size="lg" icon-left="lucide-send" label="Submit Request" :loading="busy" :disabled="!canSubmit" :class="{ 'opacity-50': !canSubmit }" @click="submit" />
		</div>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, FormControl, Select } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import { inr } from "../../utils/fees";

const props = defineProps({
	// [{ value, label, fee }]
	types: { type: Array, default: () => [] },
	deliveryModes: { type: Array, default: () => [] },
	paymentEnabled: { type: Boolean, default: false },
	// no published results: requests cannot be made yet
	disabled: { type: Boolean, default: false },
	busy: { type: Boolean, default: false },
});
const emit = defineEmits(["submit"]);

const form = reactive({ type: "", delivery: "Soft Copy (PDF)", purpose: "" });
watch(() => props.types, (t) => {
	if (!t.some((x) => x.value === form.type)) form.type = t[0]?.value || "";
}, { immediate: true });

const fee = computed(() => inr(props.types.find((t) => t.value === form.type)?.fee || 0));
const canSubmit = computed(() => !props.disabled && !props.busy && !!form.type);

const message = ref("");
let timer;
function submit() {
	if (!canSubmit.value) return;
	if (!form.purpose.trim()) {
		message.value = "Please provide a purpose.";
		clearTimeout(timer);
		timer = setTimeout(() => (message.value = ""), 5000);
		return;
	}
	message.value = "";
	emit("submit", { type: form.type, delivery: form.delivery, purpose: form.purpose.trim() }, (err) => (message.value = err));
}

defineExpose({ reset: () => (form.purpose = "") });
</script>
