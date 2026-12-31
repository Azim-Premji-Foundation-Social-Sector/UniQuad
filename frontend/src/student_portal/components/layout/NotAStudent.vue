<template>
	<!-- Signed in, but no Student Master is linked to this account (or it has no Student Portal role) -->
	<div class="flex min-h-dvh items-center justify-center bg-sp-bg px-4">
		<div class="sp-card w-full max-w-md p-8 text-center">
			<div class="mx-auto mb-5 flex size-16 items-center justify-center rounded-6 bg-surface-gray-2 text-ink-gray-5">
				<span class="lucide-user-x size-8" aria-hidden="true" />
			</div>
			<h1 class="text-xl-bold text-ink-gray-9">Not a Student Account</h1>
			<p class="mt-2 text-p-sm text-ink-gray-6">
				No student record is linked to your account ({{ session.user.email }}). Please contact the administrator to get access.
			</p>
			<div class="mt-6">
				<Button variant="solid" class="sp-btn-brand" icon-left="lucide-log-out" label="Sign out & sign in again" :loading="busy" @click="signOut" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { Button } from "frappe-ui";
import { studentPortalApi } from "../../services/studentPortal";
import { session } from "../../stores/session";

const busy = ref(false);
async function signOut() {
	busy.value = true;
	try {
		await studentPortalApi.logout();
	} finally {
		window.location.href = "/student/login";
	}
}
</script>
