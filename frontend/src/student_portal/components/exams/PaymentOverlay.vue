<template>
	<!-- Blocks the page while a payment is prepared or confirmed ("Preparing payment…") -->
	<div v-if="message" class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="alertdialog" aria-live="assertive" :aria-label="message">
		<div class="sp-card flex items-center gap-3 px-6 py-5 text-base-medium text-ink-gray-8">
			<LoadingIndicator class="size-5 text-sp-accent" />{{ message }}
		</div>
	</div>
</template>

<script setup>
import { LoadingIndicator } from "frappe-ui";

defineProps({
	// useCheckout().state.overlay
	message: { type: String, default: "" },
});
</script>
