<template>
	<div class="fp-stack">
		<PageHeader title="Settings" description="Your account, security and how the portal looks for you." />

		<SectionCard title="Account & security" icon="lucide-lock">
			<div class="mb-5 flex flex-wrap items-center gap-2 rounded-4 bg-fp-accent-soft px-3 py-2.5 text-sm text-ink-gray-8">
				<span class="lucide-circle-user size-4 text-fp-accent" aria-hidden="true" />
				Signed in as <strong class="font-semibold">{{ session.user.email }}</strong>
			</div>
			<div class="mb-3 flex flex-wrap items-center justify-between gap-2">
				<h3 class="flex items-center gap-2 text-base-semibold text-ink-gray-9"><span class="lucide-key-round size-4" aria-hidden="true" />Change password</h3>
				<Button variant="ghost" size="sm" label="Forgot password?" :disabled="session.isPreview" @click="forgot" />
			</div>
			<PasswordForm show-clear />
		</SectionCard>

		<PreferencesCard v-if="anyGate" />
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button, dialog, toast } from "frappe-ui";
import PageHeader from "../components/common/PageHeader.vue";
import SectionCard from "../components/common/SectionCard.vue";
import PasswordForm from "../components/profile/PasswordForm.vue";
import PreferencesCard from "../components/profile/PreferencesCard.vue";
import { facultyPortalApi } from "../services/facultyPortal";
import { session } from "../stores/session";
import { errorMessage } from "../utils/notify";

const anyGate = computed(() => Object.values(session.prefs.gates || {}).some(Boolean));

// Frappe's own reset: a link is emailed to the account's address (the old button handed the
// browser a reset link straight away, which let anyone at a signed-in computer take the account)
function forgot() {
	dialog.confirm({
		title: "Reset your password by email?",
		message: `We'll email a password reset link to ${session.user.email}. The link is valid for a limited time.`,
		confirmLabel: "Send link",
		icon: "lucide-mail",
		onConfirm: async () => {
			try {
				await facultyPortalApi.requestPasswordReset(session.user.email);
				toast.success("Reset link sent. Check your email.");
			} catch (err) {
				throw new Error(errorMessage(err, "Couldn't send the reset link. Please try again later."));
			}
		},
	});
}
</script>
