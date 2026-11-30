<template>
	<!-- Signed in, but no Faculty record is linked to this account (or, for an administrator,
	     there are no Faculty records at all yet). -->
	<div class="flex min-h-screen items-center justify-center bg-fp-bg px-4">
		<div class="fp-card w-full max-w-md p-8 text-center">
			<div class="mx-auto mb-5 flex size-16 items-center justify-center rounded-6 bg-surface-gray-2 text-ink-gray-5">
				<span :class="[session.noFacultyRecords ? 'lucide-shield-user' : 'lucide-user-x', 'size-8']" aria-hidden="true" />
			</div>
			<template v-if="session.noFacultyRecords">
				<h1 class="text-xl-bold text-ink-gray-9">No Faculty Records Found</h1>
				<p class="mt-2 text-p-sm text-ink-gray-6">
					You are signed in as an administrator, but there are no Faculty records yet. Create at least one Faculty record to
					preview the portal.
				</p>
				<div class="mt-6 flex flex-wrap justify-center gap-2">
					<Button variant="solid" class="fp-btn-brand" icon-left="lucide-user-plus" label="Create Faculty Record" href="/app/faculty/new" />
					<Button icon-left="lucide-users" label="View All Faculty" href="/app/faculty" />
				</div>
			</template>
			<template v-else>
				<h1 class="text-xl-bold text-ink-gray-9">Not a Faculty Account</h1>
				<p class="mt-2 text-p-sm text-ink-gray-6">
					No faculty record is linked to your account ({{ session.user.email }}). Please contact the administrator to get access.
				</p>
				<div class="mt-6">
					<Button variant="solid" class="fp-btn-brand" icon-left="lucide-log-out" label="Sign out & sign in again" :loading="busy" @click="signOut" />
				</div>
			</template>
		</div>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { Button } from "frappe-ui";
import { facultyPortalApi } from "../../services/facultyPortal";
import { session } from "../../stores/session";

const busy = ref(false);
async function signOut() {
	busy.value = true;
	try {
		await facultyPortalApi.logout();
	} finally {
		window.location.href = "/faculty";
	}
}
</script>
