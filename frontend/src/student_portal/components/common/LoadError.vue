<template>
	<!-- "Unable to load … [Retry]": a failure never looks like "no data". A signed-out session
	     offers sign-in instead of a retry that would fail again. -->
	<div class="flex items-start gap-3" :class="compact ? 'p-4' : 'sp-card p-5'" role="alert">
		<span class="lucide-circle-alert mt-0.5 size-5 shrink-0 text-sp-danger" aria-hidden="true" />
		<div class="min-w-0">
			<p class="text-base-medium text-ink-gray-8">Unable to load {{ what }}.</p>
			<p class="mt-1 text-p-sm text-ink-gray-5">{{ detail }}</p>
			<div class="mt-3">
				<Button v-if="signedOut" variant="solid" class="sp-btn-brand" icon-left="lucide-log-in" label="Sign in again" @click="signIn" />
				<Button v-else icon-left="lucide-refresh-cw" label="Retry" :loading="loading" @click="$emit('retry')" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import { errorMessage, isSignedOut } from "../../utils/notify";

const props = defineProps({
	// "the dashboard", "fee information", …
	what: { type: String, default: "this page" },
	error: { type: [Object, String, Error], default: null },
	loading: { type: Boolean, default: false },
	// Inside a card (no card of its own)
	compact: { type: Boolean, default: false },
	// Extra line when no server message applies
	hint: { type: String, default: "Check your connection and try again." },
});
defineEmits(["retry"]);

const signedOut = computed(() => isSignedOut(props.error));
const detail = computed(() => {
	if (signedOut.value) return "Your session has ended. Please sign in again.";
	const msg = errorMessage(props.error, "");
	return msg && msg !== "Request failed" ? msg : props.hint;
});

function signIn() {
	const back = window.location.pathname + window.location.search;
	window.location.href = "/student/login?redirect-to=" + encodeURIComponent(back);
}
</script>
