<template>
	<!-- View as Student / Parent: always on top, so the desk user never mistakes this portal for their own -->
	<div class="slcm-viewas fixed inset-x-0 top-0 z-50 flex items-center gap-3 px-3 sm:px-5" role="region" :aria-label="label">
		<span class="lucide-eye size-4 shrink-0" aria-hidden="true" />
		<p class="min-w-0 flex-1 truncate text-sm">
			<span class="font-semibold">Viewing as {{ name }}</span>
			<span v-if="detail" class="slcm-viewas-muted"> &middot; {{ detail }}</span>
			<span class="slcm-viewas-muted hidden lg:inline"> &middot; Signed in as {{ viewer }}. Actions here are done on their behalf.</span>
		</p>
		<button type="button" class="slcm-viewas-exit flex shrink-0 items-center gap-1.5 rounded-4 px-3 text-sm font-medium" :disabled="busy" @click="exit">
			<span class="lucide-log-out size-4" aria-hidden="true" />
			{{ busy ? "Exiting…" : "Exit view" }}
		</button>
	</div>
</template>

<script setup>
import { ref } from "vue";

const props = defineProps({
	// "Student view" / "Parent view", for screen readers
	label: { type: String, required: true },
	name: { type: String, required: true },
	detail: { type: String, default: "" },
	viewer: { type: String, required: true },
	// Ends the view and leaves the page
	onExit: { type: Function, required: true },
});

const busy = ref(false);

function exit() {
	busy.value = true;
	props.onExit();
}
</script>
