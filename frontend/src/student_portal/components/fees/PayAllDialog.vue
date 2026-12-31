<template>
	<!-- Payment summary before "Pay All": the charges and the total, then the gateway -->
	<Dialog :open="open" title="Payment Summary" icon="lucide-receipt" size="md" @update:open="(v) => !v && $emit('close')">
		<p class="mb-3 text-p-sm text-ink-gray-6">Review the charges below before proceeding to payment.</p>
		<ol v-if="items.length" class="max-h-[50vh] divide-y divide-sp-border overflow-y-auto overscroll-contain rounded-5 border border-sp-border">
			<li v-for="(it, i) in items" :key="i" class="flex items-center gap-3 px-3 py-2.5 text-sm">
				<span class="flex size-5 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-2xs font-bold text-ink-gray-6">{{ i + 1 }}</span>
				<span class="min-w-0 flex-1 break-words text-ink-gray-8">{{ it.label }}</span>
				<span class="font-semibold tabular-nums text-ink-gray-9">{{ it.amount }}</span>
			</li>
		</ol>
		<p v-else class="py-3 text-sm text-ink-gray-5">No payable charges found.</p>
		<div class="mt-3 flex items-center justify-between rounded-5 bg-sp-accent-soft px-3 py-2.5 text-base-semibold">
			<span class="text-ink-gray-8">Total Payable</span><span class="text-sp-accent">{{ totalFmt }}</span>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="$emit('close')" />
				<Button variant="solid" class="sp-btn-brand" icon-left="lucide-lock" label="Proceed to Pay" :disabled="!items.length" @click="$emit('confirm')" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog } from "frappe-ui";

defineProps({
	open: { type: Boolean, default: false },
	// [{ label, amount }]
	items: { type: Array, default: () => [] },
	totalFmt: { type: String, default: "" },
});
defineEmits(["close", "confirm"]);
</script>
