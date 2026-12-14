<template>
	<!-- FrappeUIProvider once: it renders toasts and dialog.* -->
	<FrappeUIProvider>
		<div class="flex min-h-screen flex-col text-ink-gray-8">
			<TopBar />
			<main class="mx-auto w-full max-w-6xl flex-1 px-3 py-5 sm:px-5 sm:py-8">
				<!-- login page: the login card, and the public documents beside it (below on a phone) -->
				<div v-if="!portal.token" class="flex flex-col items-center gap-5 lg:flex-row lg:items-start lg:justify-center">
					<AuthCard class="w-full lg:mx-0" />
					<PublicDocuments card class="w-full max-w-md lg:max-w-lg" />
				</div>
				<div v-else-if="!portal.state" class="mx-auto max-w-md">
					<SectionCard v-if="portal.loadError" title="We could not open your admission record">
						<ErrorMessage :message="portal.loadError" />
						<div class="mt-4 flex gap-2">
							<Button variant="solid" label="Try again" icon-left="lucide-refresh-cw" :loading="portal.loading" @click="open" />
							<Button label="Log out" @click="logout" />
						</div>
					</SectionCard>
					<div v-else class="space-y-3 py-6">
						<LoadingText text="Loading your admission record..." />
						<Skeleton class="h-24 w-full" />
						<Skeleton class="h-40 w-full" />
					</div>
				</div>
				<PortalLayout v-else>
					<RouterView />
				</PortalLayout>
			</main>
			<footer class="border-t border-outline-gray-1 py-4 text-center text-sm text-ink-gray-5">
				© {{ boot.short_name || "NLSIU" }} Admissions Office
			</footer>
		</div>
	</FrappeUIProvider>
</template>

<script setup>
import { Button, ErrorMessage, FrappeUIProvider, LoadingText, Skeleton } from "frappe-ui";
import { onMounted, watch } from "vue";
import AuthCard from "./components/auth/AuthCard.vue";
import PublicDocuments from "./components/common/PublicDocuments.vue";
import SectionCard from "./components/common/SectionCard.vue";
import TopBar from "./components/layout/TopBar.vue";
import PortalLayout from "./layouts/PortalLayout.vue";
import { ensureAllowedRoute, router } from "./router";
import { boot, load, logout, portal } from "./stores/portal";
import { notify } from "../shared/clat/notify";

async function open() {
	const restored = await load();
	if (restored) {
		router.push({ name: "form" });
		notify.info("We put back what you had typed. Click Save draft to keep it.");
	}
}

// Logging in (AuthCard) loads the record; every new record re-checks the open step.
watch(() => portal.state, (s) => s && ensureAllowedRoute());
onMounted(() => portal.token && open());
</script>
