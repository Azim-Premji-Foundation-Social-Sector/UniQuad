<template>
	<!-- Pay at the counter: information only (no server call), as before -->
	<Dialog :open="open" title="Pay at Counter" message="Cash · Bursar's Office" icon="lucide-store" size="sm" @update:open="(v) => !v && $emit('close')">
		<div class="flex items-center gap-3 rounded-5 bg-surface-gray-1 px-4 py-3">
			<span class="lucide-banknote size-5 shrink-0 text-ink-gray-7" aria-hidden="true" />
			<div>
				<div class="text-2xs font-bold uppercase tracking-[0.06em] text-ink-gray-5">Amount Due</div>
				<div class="text-xl-bold text-ink-gray-9">{{ amount }}</div>
			</div>
		</div>
		<p class="mt-3 text-p-sm text-ink-gray-7">Visit the <strong>Bursar's Office</strong> with the exact cash amount and your student ID.</p>
		<p class="mt-2 flex items-start gap-1.5 text-xs text-ink-gray-6">
			<span class="lucide-info mt-0.5 size-3.5 shrink-0 text-sp-accent" aria-hidden="true" />Payment will be recorded after cash is received and verified.
		</p>
		<template #actions>
			<div class="flex justify-end"><Button label="Close" @click="$emit('close')" /></div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog } from "frappe-ui";

defineProps({
	open: { type: Boolean, default: false },
	amount: { type: String, default: "" },
});
defineEmits(["close"]);
</script>
