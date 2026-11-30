<template>
	<!-- Signed in, but this account is not a parent/guardian on any student record -->
	<main class="flex min-h-screen items-center justify-center bg-pp-bg p-4">
		<div class="pp-card w-full max-w-[420px] px-7 py-12 text-center">
			<div class="mx-auto mb-4 flex size-[72px] items-center justify-center rounded-full bg-surface-gray-2 text-ink-gray-5">
				<span class="lucide-users size-9" aria-hidden="true" />
			</div>
			<h1 class="text-xl-bold text-ink-gray-9">Not a parent account</h1>
			<p class="mb-6 mt-2.5 text-p-sm text-ink-gray-6">
				Your account ({{ session.user.email }}) is not linked to any student record as a parent or guardian. Please
				contact the Registrar's Office for assistance.
			</p>
			<Button variant="solid" class="pp-btn-brand" icon-left="lucide-log-out" label="Sign out and sign in again" @click="confirmSignOut" />
		</div>
	</main>
</template>

<script setup>
import { Button } from "frappe-ui";
import { session } from "../../stores/session";
import { confirmSignOut } from "../../composables/useSignOut";
</script>
